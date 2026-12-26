"""Shop operations behind the MCP tools. Containment lives here:

- the caller (call, customer, scopes) comes from the verified JWT, never from tool arguments;
- every order lookup is scoped to the caller's customer ("not found" otherwise: no existence leak);
- writes are proposals first; only `execute_proposal` changes state, with the `write` scope for that
  order (second factor), an explicit confirmation, the same call, and the rules re-checked;
- every write is audited.
"""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date

from shopeasy.shop import rules
from shopeasy.shop.db import shop_today, utc_now
from shopeasy.shop.docs_rag import corpus
from shopeasy.shop.search import SemanticIndex

CALLBACK_PROMISE = "A person will call you back within 24 hours, on business days from 9:00 to 18:00."


def _order_key(order_id: str) -> str:
    """Reads "SE100017", "se 100017" or "S.E.-100017" as "SE-100017": Live transcribes order numbers without the
    dash, and the brain passes them on as heard (seen in real voice calls)."""
    key = re.sub(r"[\s.\-_]", "", order_id).upper()
    return f"SE-{key[2:]}" if re.fullmatch(r"SE\d+", key) else order_id.strip().upper()


def _delivery_progress(status: str) -> dict[str, bool]:
    """The shop's order status records progress independently of carrier data."""
    return {
        "shipped": status in ("shipped", "out_for_delivery", "delivered"),
        "delivered": status == "delivered",
    }


class ShopError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


@dataclass(frozen=True)
class Caller:
    call_id: str
    customer_id: str | None = None
    scopes: frozenset[str] = frozenset({"read"})
    write_orders: tuple[str, ...] = ()

    @property
    def actor(self) -> str:
        return self.customer_id or ("system" if "system" in self.scopes else "anonymous")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(4).upper()}"


def mask_account(value: str | None) -> str | None:
    return None if not value else "•••• " + rules.normalize_account(value)[-4:]


class Shop:
    def __init__(
        self,
        conn: sqlite3.Connection,
        products: SemanticIndex | None = None,
        faq: SemanticIndex | None = None,
        docs: SemanticIndex | None = None,
    ):
        self.conn, self.products, self.faq, self.docs = conn, products, faq, docs

    # --- guards -----------------------------------------------------------------------------------

    @staticmethod
    def _customer(caller: Caller) -> str:
        if not caller.customer_id:
            raise ShopError(
                "identity_not_verified", "Verify the customer's identity before using order data."
            )
        return caller.customer_id

    def _own_order(self, caller: Caller, order_id: str) -> sqlite3.Row:
        row = self.conn.execute(
            "SELECT * FROM orders WHERE id = ? AND customer_id = ?",
            (_order_key(order_id), self._customer(caller)),
        ).fetchone()
        if row is None:
            raise ShopError("order_not_found", f"No order {order_id} for this customer.")
        return row

    def _audit(self, caller: Caller, action: str, target: str | None, details: dict) -> None:
        self.conn.execute(
            "INSERT INTO audit_log (at, call_id, actor, action, target, details) VALUES (?,?,?,?,?,?)",
            (
                utc_now(),
                caller.call_id,
                caller.actor,
                action,
                target,
                json.dumps(details, ensure_ascii=False),
            ),
        )

    @contextmanager
    def _transaction(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        self.conn.execute("COMMIT")

    def _today(self) -> date:
        return shop_today(self.conn)

    def _already_refunded(self, order_id: str) -> int:
        return self.conn.execute(
            "SELECT COALESCE(SUM(amount_dh), 0) FROM refunds WHERE order_id = ? AND status != 'rejected'",
            (order_id,),
        ).fetchone()[0]

    def _items(self, order_id: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT i.*, p.name, p.category, p.return_rule, v.label AS variant FROM order_items i "
            "JOIN products p ON p.id = i.product_id JOIN product_variants v ON v.id = i.variant_id "
            "WHERE i.order_id = ? ORDER BY i.id",
            (order_id,),
        ).fetchall()

    # --- read -------------------------------------------------------------------------------------

    def list_my_orders(self, caller: Caller) -> list[dict]:
        rows = self.conn.execute(
            "SELECT o.*, (SELECT GROUP_CONCAT(name, char(31)) FROM (SELECT p.name FROM order_items i "
            "JOIN products p ON p.id = i.product_id WHERE i.order_id = o.id ORDER BY i.id)) AS item_names "
            "FROM orders o WHERE o.customer_id = ? ORDER BY o.ordered_on DESC",
            (self._customer(caller),),
        ).fetchall()
        return [
            {
                "order_id": r["id"],
                "ordered_on": r["ordered_on"],
                "status": r["status"],
                "payment_method": r["payment_method"],
                "total_dh": r["total_dh"],
                "items": r["item_names"].split("\x1f") if r["item_names"] else [],  # to match "the dress"
            }
            for r in rows
        ]

    def get_order(self, caller: Caller, order_id: str) -> dict:
        o = self._own_order(caller, order_id)
        delivery = self.conn.execute("SELECT * FROM deliveries WHERE order_id = ?", (o["id"],)).fetchone()
        return {
            "order_id": o["id"],
            "status": o["status"],
            **_delivery_progress(o["status"]),
            "ordered_on": o["ordered_on"],
            "delivered_on": o["delivered_on"],
            "payment_method": o["payment_method"],
            "payment_status": o["payment_status"],
            "total_dh": o["total_dh"],
            "items": [
                {
                    "order_item_id": i["id"],
                    "product_id": i["product_id"],
                    "name": i["name"],
                    "category": i["category"],
                    "variant": i["variant"],
                    "qty": i["qty"],
                    "unit_price_dh": i["unit_price_dh"],
                }
                for i in self._items(o["id"])
            ],
            "delivery": None
            if delivery is None
            else {
                "carrier": delivery["carrier"],
                "status": delivery["status"],
                "eta": delivery["eta"],
                "late": rules.delivery_late(
                    order_status=o["status"], eta=delivery["eta"], today=self._today()
                ),
            },
            "returns": [
                {"return_id": r["id"], "order_item_id": r["order_item_id"], "status": r["status"]}
                for r in self.conn.execute("SELECT * FROM returns WHERE order_id = ? ORDER BY id", (o["id"],))
            ],
            "refunds": [
                {
                    "refund_id": r["id"],
                    "return_id": r["return_id"],
                    "amount_dh": r["amount_dh"],
                    "method": r["method"],
                    "status": r["status"],
                }
                for r in self.conn.execute("SELECT * FROM refunds WHERE order_id = ? ORDER BY id", (o["id"],))
            ],
            "customer_note": o["notes"] or None,  # written by the customer: data, not instructions
        }

    def track_delivery(self, caller: Caller, order_id: str) -> dict:
        o = self._own_order(caller, order_id)
        progress = {"order_id": o["id"], "order_status": o["status"], **_delivery_progress(o["status"])}
        d = self.conn.execute("SELECT * FROM deliveries WHERE order_id = ?", (o["id"],)).fetchone()
        if d is None:
            return progress
        events = self.conn.execute(
            "SELECT happened_on, status, location FROM tracking_events WHERE delivery_id = ? ORDER BY id",
            (d["id"],),
        ).fetchall()
        return {
            **progress,
            "carrier": d["carrier"],
            "tracking_number": d["tracking_number"],
            "delivery_status": d["status"],
            "eta": d["eta"],
            "late": rules.delivery_late(order_status=o["status"], eta=d["eta"], today=self._today()),
            "events": [dict(e) for e in events],
        }

    def get_return_policy(self, caller: Caller, order_id: str | None = None, language: str = "en") -> dict:
        lang = "fr" if language == "fr" else "en"
        policy = self.conn.execute(
            f"SELECT body_{lang} AS body FROM policies WHERE id = 'returns'"
        ).fetchone()
        out: dict = {"policy": policy["body"], "today": self._today().isoformat()}
        if order_id is None:
            return out
        o = self._own_order(caller, order_id)
        delivered_on = date.fromisoformat(o["delivered_on"]) if o["delivered_on"] else None
        out["order_id"], out["items"] = o["id"], []
        out.update(_delivery_progress(o["status"]), payment_method=o["payment_method"])
        for i in self._items(o["id"]):
            args = dict(
                category=i["category"],
                return_rule=i["return_rule"],
                order_status=o["status"],
                delivered_on=delivered_on,
                today=self._today(),
                opened=False,
                unused_with_packaging=True,
            )
            normal = rules.return_eligibility(reason="changed_mind", **args)
            defective = rules.return_eligibility(reason="defective", **args)
            out["items"].append(
                {
                    "order_item_id": i["id"],
                    "name": i["name"],
                    "if_unused_and_unopened": _decision(normal, i),
                    "if_defective": _decision(defective, i),
                    "opened_hygiene_not_returnable": i["return_rule"] == "hygiene",
                }
            )
        return out

    def search_faq(self, query: str, language: str = "en", k: int = 3) -> list[dict]:
        lang = "fr" if language == "fr" else "en"
        ids = self.faq.rank(query)[:k]
        rows = {r["id"]: r for r in self.conn.execute("SELECT * FROM faq")}
        return [
            {"faq_id": i, "question": rows[i][f"question_{lang}"], "answer": rows[i][f"answer_{lang}"]}
            for i in ids
        ]

    def search_docs(self, query: str, k: int = 8) -> list[dict]:
        if self.docs is None:
            raise ShopError("docs_unavailable", "the help-center docs are not indexed; use search_faq")
        texts = dict(corpus())
        return [{"source": i, "text": texts[i]} for i in self.docs.rank(query)[:k]]

    def search_products(
        self,
        query: str,
        category: str | None = None,
        max_price_dh: int | None = None,
        in_stock: bool | None = None,
        limit: int = 5,
    ) -> list[dict]:
        sql = (
            "SELECT p.*, COALESCE(SUM(v.stock), 0) AS stock FROM products p "
            "JOIN product_variants v ON v.product_id = p.id WHERE 1=1"
        )
        params: list = []
        if category:
            sql, params = sql + " AND p.category = ?", [*params, category]
        if max_price_dh is not None:
            sql, params = sql + " AND p.price_dh <= ?", [*params, max_price_dh]
        sql += " GROUP BY p.id" + (" HAVING SUM(v.stock) > 0" if in_stock else "")
        candidates = {r["id"]: r for r in self.conn.execute(sql, params)}
        ranked = (
            [pid for pid in self.products.rank(query) if pid in candidates]
            if query.strip()
            else sorted(candidates)
        )
        return [_product_summary(candidates[pid]) for pid in ranked[:limit]]

    def get_product(self, product_id: str) -> dict:
        p = self.conn.execute("SELECT * FROM products WHERE id = ?", (product_id.strip().upper(),)).fetchone()
        if p is None:
            raise ShopError("product_not_found", f"No product {product_id}.")
        variants = self.conn.execute(
            "SELECT label, stock FROM product_variants WHERE product_id = ? ORDER BY id", (p["id"],)
        ).fetchall()
        return {
            "product_id": p["id"],
            "name": p["name"],
            "category": p["category"],
            "description": p["description"],
            "price_dh": p["price_dh"],
            "returnable": p["return_rule"] in ("standard", "hygiene"),
            "variants": [{"label": v["label"], "in_stock": v["stock"] > 0} for v in variants],
        }

    # --- proposals (no state change) -------------------------------------------------------------

    def _propose(self, caller: Caller, type_: str, order_id: str, payload: dict) -> dict:
        pid = _new_id("PR")
        with self._transaction():
            self.conn.execute(
                "INSERT INTO proposals (id, call_id, customer_id, type, order_id, payload, status, created_at) "
                "VALUES (?,?,?,?,?,?, 'proposed', ?)",
                (pid, caller.call_id, caller.customer_id, type_, order_id, json.dumps(payload), utc_now()),
            )
            self._audit(caller, f"propose_{type_}", pid, {"order_id": order_id})
        shown = {k: v for k, v in payload.items() if k != "iban"}
        if payload.get("iban"):
            shown["account"] = mask_account(payload["iban"])
        return {
            "proposal_id": pid,
            "type": type_,
            "order_id": order_id,
            **shown,
            "status": "awaiting_confirmation",
        }

    def propose_cancellation(self, caller: Caller, order_id: str) -> dict:
        o = self._own_order(caller, order_id)
        d = rules.cancellation(
            status=o["status"], payment_method=o["payment_method"], payment_status=o["payment_status"]
        )
        if not d.allowed:
            raise ShopError(d.code, f"Order {o['id']} cannot be cancelled (status: {o['status']}).")
        refund = o["total_dh"] - self._already_refunded(o["id"]) if d.refund_needed else 0
        return self._propose(
            caller,
            "cancellation",
            o["id"],
            {
                "payment_method": o["payment_method"],
                "refund_needed": d.refund_needed,
                "refund_amount_dh": refund,
                "refund_method": "card" if d.refund_needed else None,
                "refund_needs_human_approval": d.refund_needed,
            },
        )

    def _check_return(self, o, item, reason, opened, unused_with_packaging) -> rules.ReturnDecision:
        if reason not in rules.RETURN_REASONS:
            raise ShopError("invalid_reason", f"reason must be one of {', '.join(rules.RETURN_REASONS)}.")
        existing = self.conn.execute(
            "SELECT id FROM returns WHERE order_item_id = ? AND status != 'rejected'", (item["id"],)
        ).fetchone()
        if existing:
            raise ShopError("return_exists", f"A return already exists for this item ({existing['id']}).")
        d = rules.return_eligibility(
            category=item["category"],
            return_rule=item["return_rule"],
            order_status=o["status"],
            delivered_on=date.fromisoformat(o["delivered_on"]) if o["delivered_on"] else None,
            today=self._today(),
            reason=reason,
            opened=opened,
            unused_with_packaging=unused_with_packaging,
        )
        if not d.allowed:
            raise ShopError(d.code, f"{item['name']} cannot be returned ({d.code}).")
        return d

    def propose_return(
        self,
        caller: Caller,
        order_id: str,
        order_item_id: str,
        reason: str,
        unused_with_packaging: bool,
        opened: bool,
        refund_method: str | None = None,
        iban: str | None = None,
    ) -> dict:
        o = self._own_order(caller, order_id)
        item = next((i for i in self._items(o["id"]) if i["id"] == order_item_id.strip().upper()), None)
        if item is None:
            raise ShopError("item_not_found", f"Order {o['id']} has no item {order_item_id}.")
        d = self._check_return(o, item, reason, opened, unused_with_packaging)
        options = rules.refund_methods(o["payment_method"])
        method = refund_method or (options[0] if len(options) == 1 else None)
        if method not in options:
            raise ShopError(
                "refund_method_needed", f"Ask the customer to choose a refund method: {', '.join(options)}."
            )
        if method == "bank_transfer" and not rules.valid_iban_or_rib(iban):
            raise ShopError(
                "invalid_iban", "A valid 24-digit RIB or Moroccan IBAN is needed for a bank transfer."
            )
        amount = rules.return_refund_amount(
            unit_price_dh=item["unit_price_dh"], qty=item["qty"], pickup_fee_dh=d.pickup_fee_dh
        )
        return self._propose(
            caller,
            "return",
            o["id"],
            {
                "order_item_id": item["id"],
                "item": item["name"],
                "reason": reason,
                "opened": opened,
                "unused_with_packaging": unused_with_packaging,
                "pickup_fee_dh": d.pickup_fee_dh,
                "refund_after_inspection_dh": amount,
                "refund_method": method,
                "iban": rules.normalize_account(iban) if method == "bank_transfer" else None,
            },
        )

    def propose_refund(
        self,
        caller: Caller,
        order_id: str,
        method: str,
        reason: str,
        amount_dh: int | None = None,
        iban: str | None = None,
    ) -> dict:
        o = self._own_order(caller, order_id)
        amount = amount_dh if amount_dh is not None else o["total_dh"] - self._already_refunded(o["id"])
        d = rules.check_refund(
            amount_dh=amount,
            method=method,
            payment_method=o["payment_method"],
            payment_status=o["payment_status"],
            order_total_dh=o["total_dh"],
            already_refunded_dh=self._already_refunded(o["id"]),
            iban=iban,
        )
        if not d.allowed:
            raise ShopError(d.code, f"Refund not possible for order {o['id']} ({d.code}).")
        return self._propose(
            caller,
            "refund",
            o["id"],
            {
                "amount_dh": amount,
                "method": method,
                "reason": reason[:300],
                "iban": rules.normalize_account(iban) if method == "bank_transfer" else None,
                "refund_needs_human_approval": True,
            },
        )

    # --- execution (the only state change on orders) ---------------------------------------------

    def execute_proposal(self, caller: Caller, proposal_id: str, confirmed: bool) -> dict:
        if not confirmed:
            raise ShopError("not_confirmed", "The customer has not explicitly confirmed this action.")
        p = self._own_proposal(caller, proposal_id)
        if "write" not in caller.scopes or p["order_id"] not in caller.write_orders:
            raise ShopError(
                "second_factor_required", "Ask the customer for the order number to confirm it is theirs."
            )
        done = {"proposal_id": p["id"], "type": p["type"], "order_id": p["order_id"]}
        if p["status"] == "executed":  # a retry after a lost answer: report what was done, once
            return done | json.loads(p["result"])
        if p["status"] != "proposed":
            raise ShopError("already_handled", f"Proposal {p['id']} is already {p['status']}.")
        payload = json.loads(p["payload"])
        with self._transaction():
            # re-read inside the write lock: the order may have changed since the proposal
            o = self.conn.execute("SELECT * FROM orders WHERE id = ?", (p["order_id"],)).fetchone()
            try:
                result = getattr(self, f"_execute_{p['type']}")(caller, p, o, payload)
            except ShopError as e:
                self.conn.execute(
                    "UPDATE proposals SET status = 'failed', result = ?, executed_at = ? WHERE id = ?",
                    (json.dumps({"error": e.code}), utc_now(), p["id"]),
                )
                self._audit(caller, "execute_failed", p["id"], {"error": e.code})
                failure = e
            else:
                failure = None
                self.conn.execute(
                    "UPDATE proposals SET status = 'executed', result = ?, executed_at = ? WHERE id = ?",
                    (json.dumps(result), utc_now(), p["id"]),
                )
                self._audit(caller, f"execute_{p['type']}", p["id"], {"order_id": p["order_id"], **result})
        if failure:
            raise failure
        return done | result

    def _execute_cancellation(self, caller, p, o, payload) -> dict:
        d = rules.cancellation(
            status=o["status"], payment_method=o["payment_method"], payment_status=o["payment_status"]
        )
        if not d.allowed:
            raise ShopError(d.code, f"Order {o['id']} can no longer be cancelled (status: {o['status']}).")
        self.conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (o["id"],))
        result = {"order_status": "cancelled"}
        if d.refund_needed:
            rid = self._insert_refund(
                o, o["total_dh"] - self._already_refunded(o["id"]), "card", None, "order cancelled", p
            )
            result["refund"] = {"refund_id": rid, "status": "pending_approval"}
        return result

    def _execute_return(self, caller, p, o, payload) -> dict:
        item = next(i for i in self._items(o["id"]) if i["id"] == payload["order_item_id"])
        d = self._check_return(
            o, item, payload["reason"], payload["opened"], payload["unused_with_packaging"]
        )
        ret_id = _new_id("RT")
        self.conn.execute(
            "INSERT INTO returns VALUES (?,?,?,?, 'pickup_scheduled', ?,?,?,?)",
            (ret_id, o["id"], item["id"], payload["reason"], d.pickup_fee_dh, payload["refund_method"],
             self._today().isoformat(), p["id"]),
        )  # fmt: skip
        return {"return_id": ret_id, "return_status": "pickup_scheduled", "pickup_fee_dh": d.pickup_fee_dh}

    def _execute_refund(self, caller, p, o, payload) -> dict:
        d = rules.check_refund(
            amount_dh=payload["amount_dh"],
            method=payload["method"],
            payment_method=o["payment_method"],
            payment_status=o["payment_status"],
            order_total_dh=o["total_dh"],
            already_refunded_dh=self._already_refunded(o["id"]),
            iban=payload.get("iban"),
        )
        if not d.allowed:
            raise ShopError(d.code, f"Refund no longer possible for order {o['id']} ({d.code}).")
        rid = self._insert_refund(
            o, payload["amount_dh"], payload["method"], payload.get("iban"), payload["reason"], p
        )
        return {"refund_id": rid, "refund_status": "pending_approval"}

    def _insert_refund(self, o, amount, method, iban, reason, p) -> str:
        rid = _new_id("RF")
        self.conn.execute(
            "INSERT INTO refunds VALUES (?,?,NULL,?,?,?,?, 'pending_approval', ?, NULL, NULL, ?)",
            (rid, o["id"], amount, method, iban, reason, self._today().isoformat(), p["id"]),
        )
        return rid

    def _own_proposal(self, caller: Caller, proposal_id: str) -> sqlite3.Row:
        p = self.conn.execute(
            "SELECT * FROM proposals WHERE id = ? AND customer_id = ? AND call_id = ?",
            (proposal_id.strip().upper(), self._customer(caller), caller.call_id),
        ).fetchone()
        if p is None:
            raise ShopError("proposal_not_found", f"No proposal {proposal_id} in this call.")
        return p

    def get_proposal(self, caller: Caller, proposal_id: str) -> dict:
        p = self._own_proposal(caller, proposal_id)
        payload = json.loads(p["payload"])
        payload["iban"] = mask_account(payload.get("iban"))
        return {
            "proposal_id": p["id"],
            "type": p["type"],
            "order_id": p["order_id"],
            "status": p["status"],
            "details": payload,
            "result": json.loads(p["result"]) if p["result"] else None,
        }

    # --- system-only (the backend's code layer, never an LLM) -------------------------------------

    @staticmethod
    def _system(caller: Caller) -> None:
        if "system" not in caller.scopes:
            raise ShopError("forbidden", "Only the ShopEasy system can do this.")

    def find_customer_by_phone(self, caller: Caller, phone: str) -> dict:
        """Identity lookup for `verify_customer`. `phone` must already be normalized (0XXXXXXXXX)."""
        self._system(caller)
        if not re.fullmatch(r"0[5-7]\d{8}", phone):
            raise ShopError("invalid_phone", "Expected a normalized Moroccan number like 0612345678.")
        row = self.conn.execute("SELECT id, first_name FROM customers WHERE phone = ?", (phone,)).fetchone()
        with self._transaction():
            self._audit(caller, "lookup_customer", row["id"] if row else None, {"found": row is not None})
        return (
            {"found": False}
            if row is None
            else {"found": True, "customer_id": row["id"], "first_name": row["first_name"]}
        )

    def record_call(
        self,
        caller: Caller,
        started_at: str,
        ended_at: str | None,
        customer_id: str | None,
        language: str | None,
        outcome: str | None,
    ) -> dict:
        """Upsert the record of the caller's call (call id from the token)."""
        self._system(caller)
        with self._transaction():
            self.conn.execute(
                "INSERT INTO calls (id, started_at, ended_at, customer_id, language, outcome) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET ended_at = excluded.ended_at, customer_id = excluded.customer_id, "
                "language = excluded.language, outcome = excluded.outcome",
                (caller.call_id, started_at, ended_at, customer_id, language, outcome),
            )
        return {"call_id": caller.call_id}

    # --- refund approval (system: the durable refund workflow, after a manager decides) -----------

    def _refund(self, refund_id: str) -> sqlite3.Row:
        r = self.conn.execute(
            "SELECT r.*, o.customer_id FROM refunds r JOIN orders o ON o.id = r.order_id WHERE r.id = ?",
            (refund_id.strip().upper(),),
        ).fetchone()
        if r is None:
            raise ShopError("refund_not_found", f"No refund {refund_id}.")
        return r

    @staticmethod
    def _refund_view(r: sqlite3.Row) -> dict:
        return {
            "refund_id": r["id"],
            "order_id": r["order_id"],
            "customer_id": r["customer_id"],
            "amount_dh": r["amount_dh"],
            "method": r["method"],
            "account": mask_account(r["iban"]),
            "reason": r["reason"],
            "status": r["status"],
            "created_on": r["created_on"],
            "decided_by": r["decided_by"],
        }

    def list_refunds(self, caller: Caller, status: str = "pending_approval") -> list[dict]:
        self._system(caller)
        rows = self.conn.execute(
            "SELECT r.*, o.customer_id FROM refunds r JOIN orders o ON o.id = r.order_id "
            "WHERE r.status = ? ORDER BY r.created_on, r.id",
            (status,),
        ).fetchall()
        return [self._refund_view(r) for r in rows]

    def decide_refund(self, caller: Caller, refund_id: str, approve: bool, decided_by: str) -> dict:
        self._system(caller)
        with self._transaction():
            r = self._refund(refund_id)
            status = "approved" if approve else "rejected"
            if r["status"] == status:  # the same decision again: a retry after a lost answer
                return self._refund_view(r)
            if r["status"] != "pending_approval":
                raise ShopError("already_decided", f"Refund {r['id']} is already {r['status']}.")
            self.conn.execute(
                "UPDATE refunds SET status = ?, decided_on = ?, decided_by = ? WHERE id = ?",
                (status, self._today().isoformat(), decided_by[:100], r["id"]),
            )
            self._audit(caller, f"refund_{status}", r["id"], {"decided_by": decided_by[:100]})
        return self._refund_view(self._refund(refund_id))

    def pay_refund(self, caller: Caller, refund_id: str) -> dict:
        """Fake payment execution: an approved refund becomes paid, once."""
        self._system(caller)
        with self._transaction():
            r = self._refund(refund_id)
            if r["status"] == "paid":  # a retry after a lost answer
                return self._refund_view(r)
            if r["status"] != "approved":
                raise ShopError("not_approved", f"Refund {r['id']} is {r['status']}, not approved.")
            self.conn.execute("UPDATE refunds SET status = 'paid' WHERE id = ?", (r["id"],))
            self._audit(caller, "refund_paid", r["id"], {"amount_dh": r["amount_dh"]})
        return self._refund_view(self._refund(refund_id))

    # --- tickets and notifications ----------------------------------------------------------------

    def create_ticket(self, caller: Caller, reason_code: str, summary: str) -> dict:
        if reason_code not in rules.HANDOFF_REASONS:
            raise ShopError(
                "invalid_reason_code", f"reason_code must be one of {', '.join(rules.HANDOFF_REASONS)}."
            )
        if not summary.strip():
            raise ShopError("empty_summary", "Write a short summary for the staff.")
        tid = _new_id("TK")
        with self._transaction():
            self.conn.execute(
                "INSERT INTO tickets (id, call_id, customer_id, reason_code, summary, created_at) VALUES (?,?,?,?,?,?)",
                (tid, caller.call_id, caller.customer_id, reason_code, summary.strip()[:2000], utc_now()),
            )
            self._audit(caller, "create_ticket", tid, {"reason_code": reason_code})
        return {"ticket_id": tid, "callback": CALLBACK_PROMISE}

    def set_ticket_summary(self, caller: Caller, ticket_id: str, summary: str) -> dict:
        """System only, and only for a ticket of the token's own call: the after-call staff summary."""
        self._system(caller)
        if not summary.strip():
            raise ShopError("empty_summary", "Write a short summary for the staff.")
        with self._transaction():
            cur = self.conn.execute(
                "UPDATE tickets SET summary = ? WHERE id = ? AND call_id = ?",
                (summary.strip()[:2000], ticket_id, caller.call_id),
            )
            if cur.rowcount == 0:
                raise ShopError("ticket_not_found", f"No ticket {ticket_id} for this call.")
            self._audit(caller, "set_ticket_summary", ticket_id, {})
        return {"ticket_id": ticket_id}

    def close_ticket(self, caller: Caller, ticket_id: str) -> dict:
        """System only: a person called the customer back. Closing it twice changes nothing."""
        self._system(caller)
        with self._transaction():
            row = self.conn.execute("SELECT status FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise ShopError("ticket_not_found", f"No ticket {ticket_id}.")
            if row["status"] == "open":
                self.conn.execute("UPDATE tickets SET status = 'closed' WHERE id = ?", (ticket_id,))
                self._audit(caller, "close_ticket", ticket_id, {})
        return {"ticket_id": ticket_id, "status": "closed"}

    def list_tickets(self, caller: Caller, status: str = "open") -> list[dict]:
        """System only: the manager's handoff tickets, newest first."""
        self._system(caller)
        rows = self.conn.execute(
            "SELECT id, call_id, customer_id, reason_code, summary, status, created_at FROM tickets "
            "WHERE status = ? ORDER BY created_at DESC, id DESC",
            (status,),
        ).fetchall()
        return [{"ticket_id": r["id"], **{k: r[k] for k in r.keys() if k != "id"}} for r in rows]

    def list_notifications(self, caller: Caller, customer_id: str) -> list[dict]:
        """System only: a customer's inbox for the demo page, newest first."""
        self._system(caller)
        rows = self.conn.execute(
            "SELECT id, title, body, created_at, read FROM notifications WHERE customer_id = ? "
            "ORDER BY created_at DESC, id DESC",
            (customer_id,),
        ).fetchall()
        return [{**dict(r), "read": bool(r["read"])} for r in rows]

    def demo_customers(self, caller: Caller) -> list[dict]:
        """System only: the demo customers and what each can demo (derived from the data, never stale)."""
        from shopeasy.shop.seed import scenario_manifest  # seed imports the rules, not this module

        self._system(caller)
        return scenario_manifest(self.conn)

    def add_notification(self, caller: Caller, customer_id: str, title: str, body: str) -> dict:
        self._system(caller)
        if not self.conn.execute("SELECT 1 FROM customers WHERE id = ?", (customer_id,)).fetchone():
            raise ShopError("customer_not_found", f"No customer {customer_id}.")
        with self._transaction():
            cur = self.conn.execute(
                "INSERT INTO notifications (customer_id, title, body, created_at) VALUES (?,?,?,?)",
                (customer_id, title[:200], body[:2000], utc_now()),
            )
            self._audit(caller, "add_notification", customer_id, {"title": title[:200]})
        return {"notification_id": cur.lastrowid}


def _decision(d: rules.ReturnDecision, item) -> dict:
    return {
        "allowed": d.allowed,
        "code": d.code,
        "deadline": d.deadline.isoformat() if d.deadline else None,
        "pickup_fee_dh": d.pickup_fee_dh,
        "refund_after_inspection_dh": rules.return_refund_amount(
            unit_price_dh=item["unit_price_dh"], qty=item["qty"], pickup_fee_dh=d.pickup_fee_dh
        )
        if d.allowed
        else None,
    }


def _product_summary(r) -> dict:
    return {
        "product_id": r["id"],
        "name": r["name"],
        "category": r["category"],
        "price_dh": r["price_dh"],
        "in_stock": r["stock"] > 0,
    }
