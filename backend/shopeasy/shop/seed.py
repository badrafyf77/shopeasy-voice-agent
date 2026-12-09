"""Deterministic seed for the fake shop + the demo scenario manifest.

    uv run python -m shopeasy.shop.seed --db data/shop.db [--reset]

Same seed and `today` → byte-identical data. The shop clock is frozen at `today` (meta table), so
"inside the return window" stays true however long after seeding we run the demo or the evals.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from shopeasy.shop import rules
from shopeasy.shop.db import connect, create_schema, shop_today
from shopeasy.shop.seed_data import CARRIERS, CITIES, FAQ, FIRST_NAMES, HUBS, LAST_NAMES, POLICIES, PRODUCTS

DEFAULT_TODAY = date(2026, 12, 1)
DEFAULT_SEED = 20261204
N_CUSTOMERS = 30

# Demo customers: fixed identities, hand-built orders (see _demo_orders). language = how they speak.
DEMO_CUSTOMERS = [
    ("C001", "Yasmine", "Alaoui", "darija"),
    ("C002", "Karim", "Bennani", "fr"),
    ("C003", "Salma", "Tazi", "darija"),
    ("C004", "Omar", "El Idrissi", "en"),
    ("C005", "Imane", "Berrada", "darija"),
    ("C006", "Youssef", "Chraibi", "fr"),
    ("C007", "Nadia", "Fassi", "darija"),
    ("C008", "Mehdi", "Benjelloun", "fr"),
    ("C009", "Hajar", "Amrani", "darija"),
    ("C010", "Anas", "Lahlou", "en"),
    ("C011", "Khadija", "Ouazzani", "darija"),
    ("C012", "Reda", "Kettani", "fr"),
]

REQUIRED_SITUATIONS = {
    "payment_cod", "payment_card", "multiple_orders", "no_orders",
    "status_pending", "status_confirmed", "status_packed", "status_shipped", "status_out_for_delivery",
    "status_delivered", "status_cancelled",
    "return_inside_window", "return_outside_window", "fashion_14_day_window", "defective_within_30_days",
    "non_returnable_digital", "non_returnable_underwear", "hygiene_item_returnable_if_unopened",
    "return_pickup_scheduled",
    "refund_pending_approval", "refund_approved", "refund_rejected", "refund_paid",
    "delivery_late",
}  # fmt: skip

STATUS_FLOW = ["pending", "confirmed", "packed", "shipped", "out_for_delivery", "delivered"]


class _Builder:
    def __init__(self, conn: sqlite3.Connection, rng: random.Random, today: date):
        self.conn, self.rng, self.today = conn, rng, today
        self.order_seq = 100000
        self.products = {r["name"]: dict(r) for r in conn.execute("SELECT * FROM products")}
        self.variants = {}
        for r in conn.execute("SELECT * FROM product_variants ORDER BY id"):
            self.variants.setdefault(r["product_id"], []).append(r["id"])

    def d(self, days_ago: int) -> str:
        return (self.today - timedelta(days=days_ago)).isoformat()

    def order(self, customer_id, status, payment, ordered_days_ago, items, delivered_days_ago=None, notes=""):
        """items: [(product name, qty)]. Returns the order id."""
        self.order_seq += 1
        oid = f"SE-{self.order_seq}"
        cust = self.conn.execute("SELECT address FROM customers WHERE id = ?", (customer_id,)).fetchone()
        rows, total = [], 0
        for i, (name, qty) in enumerate(items, 1):
            p = self.products[name]
            variant = self.rng.choice(self.variants[p["id"]])
            rows.append((f"{oid}-{i}", oid, p["id"], variant, qty, p["price_dh"]))
            total += p["price_dh"] * qty
        paid = payment == "card" or status == "delivered"
        delivered_on = self.d(delivered_days_ago) if status == "delivered" else None
        self.conn.execute(
            "INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?)",
            (oid, customer_id, status, payment, "paid" if paid else "unpaid", total,
             self.d(ordered_days_ago), delivered_on, cust["address"], notes),
        )  # fmt: skip
        self.conn.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?)", rows)
        self._delivery(oid, status, ordered_days_ago, delivered_days_ago, cust["address"].split(", ")[-1])
        return oid

    def _delivery(self, oid, status, ordered_days_ago, delivered_days_ago, city):
        if status in ("pending", "confirmed", "cancelled"):
            return
        carrier = self.rng.choice(CARRIERS)
        did = f"D-{oid[3:]}"
        eta = {"packed": 3, "shipped": 2, "out_for_delivery": 0}.get(status)
        self.conn.execute(
            "INSERT INTO deliveries VALUES (?,?,?,?,?,?)",
            (did, oid, carrier, f"TRK{self.rng.randint(10**9, 10**10 - 1)}",
             {"packed": "label_created", "shipped": "in_transit"}.get(status, status),
             None if eta is None else (self.today + timedelta(days=eta)).isoformat()),
        )  # fmt: skip
        start = ordered_days_ago
        end = delivered_days_ago if status == "delivered" else 0
        steps = [("packed", "ShopEasy warehouse, Casablanca")]
        if STATUS_FLOW.index(status) >= STATUS_FLOW.index("shipped"):
            steps += [("shipped", "ShopEasy warehouse, Casablanca"), ("in_transit", HUBS[carrier])]
        if STATUS_FLOW.index(status) >= STATUS_FLOW.index("out_for_delivery"):
            steps.append(("out_for_delivery", city))
        if status == "delivered":
            steps.append(("delivered", city))
        for i, (st, loc) in enumerate(
            steps
        ):  # spread events between order and last event, never in the future
            days_ago = start - round((start - end) * (i + 1) / len(steps)) if start > end else end
            self.conn.execute(
                "INSERT INTO tracking_events (delivery_id, happened_on, status, location) VALUES (?,?,?,?)",
                (did, self.d(days_ago), st, loc),
            )

    def item_id(self, oid, name):
        pid = self.products[name]["id"]
        return self.conn.execute(
            "SELECT id FROM order_items WHERE order_id = ? AND product_id = ?", (oid, pid)
        ).fetchone()["id"]

    def refund(self, oid, amount, method, status, days_ago, reason, return_id=None, iban=None):
        rid = f"RF-{oid[3:]}-{1 + self.conn.execute('SELECT COUNT(*) FROM refunds').fetchone()[0]}"
        decided = status != "pending_approval"
        self.conn.execute(
            "INSERT INTO refunds VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (rid, oid, return_id, amount, method, iban, reason, status, self.d(days_ago),
             self.d(max(days_ago - 1, 0)) if decided else None, "manager.samira" if decided else None, None),
        )  # fmt: skip
        return rid

    def return_(self, oid, item_name, reason, status, days_ago, fee, method):
        ret_id = f"RT-{oid[3:]}"
        self.conn.execute(
            "INSERT INTO returns VALUES (?,?,?,?,?,?,?,?,?)",
            (ret_id, oid, self.item_id(oid, item_name), reason, status, fee, method, self.d(days_ago), None),
        )
        return ret_id


def _demo_orders(b: _Builder) -> None:
    o = b.order
    # C001 Yasmine: COD order delivered 3 days ago (return inside 7 days) + a shipped COD order to track.
    o(
        "C001",
        "delivered",
        "cod",
        7,
        [("AirSound Pro wireless earbuds", 1), ("PowerMax 20000 power bank", 1)],
        3,
    )
    o("C001", "shipped", "cod", 2, [("Tajine pot 30 cm", 1), ("Moroccan tea set", 1)])
    # C002 Karim: paid card order not shipped yet (cancel → card refund to approve) + delivered card order.
    o("C002", "confirmed", "card", 1, [("ZenBook 14 laptop", 1)])
    o("C002", "delivered", "card", 12, [("Mechanical keyboard", 1)], 9)
    # C003 Salma: pending COD order (cancel right away) + order out for delivery today.
    o("C003", "pending", "cod", 0, [("Women's djellaba", 1), ("Traditional babouches", 1)])
    o("C003", "out_for_delivery", "cod", 3, [("Blender 600W", 1)])
    # C004 Omar: electronics delivered 20 days ago: outside the 7-day window, but inside 30 days if defective.
    o("C004", "delivered", "card", 24, [("Smart TV 43 inch", 1)], 20)
    # C005 Imane: fashion delivered 10 days ago (only the 14-day window applies) incl. underwear.
    o("C005", "delivered", "cod", 13, [("Slim fit jeans", 1), ("Men's boxer briefs pack of 5", 1)], 10)
    o("C005", "delivered", "cod", 6, [("Running shoes AirRun", 1)], 2)
    # C006 Youssef: digital code and hygiene products delivered recently.
    o("C006", "delivered", "card", 4, [("ShopEasy gift card 500 DH", 1)], 4)
    o("C006", "delivered", "cod", 5, [("Argan oil 100 ml", 2), ("Perfume Oud Atlas 100 ml", 1)], 2)
    # C007 Nadia: refund pending approval (card return) + an approved refund.
    a = o("C007", "delivered", "card", 15, [("Hair dryer 2200W", 1)], 11)
    ret = b.return_(a, "Hair dryer 2200W", "defective", "received", 6, 0, "card")
    b.refund(a, 349, "card", "pending_approval", 2, "defective item returned", ret)
    c = o("C007", "cancelled", "card", 20, [("Coffee machine", 1)])
    b.refund(c, 1490, "card", "approved", 18, "order cancelled before shipping")
    # C008 Mehdi: a rejected refund and a paid refund (COD → store credit).
    d1 = o("C008", "delivered", "cod", 30, [("Hiking boots", 1)], 26)
    b.refund(d1, 879, "store_credit", "rejected", 8, "worn item, not eligible")
    d2 = o("C008", "delivered", "cod", 25, [("Vacuum cleaner", 1)], 21)
    ret = b.return_(d2, "Vacuum cleaner", "changed_mind", "refunded", 16, 20, "store_credit")
    b.refund(d2, 1170, "store_credit", "paid", 14, "return received", ret)
    b.conn.execute("UPDATE customers SET store_credit_dh = 1170 WHERE id = 'C008'")
    # C009 Hajar: packed order (still cancellable) + an order she cancelled.
    o("C009", "packed", "cod", 1, [("Bedsheet set double", 1), ("Bath towels set", 1)])
    o("C009", "cancelled", "cod", 9, [("Air fryer 4 L", 1)])
    # C010 Anas: new customer, no orders.
    # C011 Khadija: many orders; a return pickup is scheduled.
    e = o("C011", "delivered", "cod", 9, [("Women's handbag", 1)], 5)
    b.return_(e, "Women's handbag", "changed_mind", "pickup_scheduled", 1, 20, "bank_transfer")
    o("C011", "delivered", "card", 60, [("Galaxy A56 smartphone", 1)], 55)
    o("C011", "shipped", "card", 2, [("Rose water 250 ml", 2), ("Rhassoul clay 250 g", 1)])
    o("C011", "confirmed", "cod", 0, [("Kids' tracksuit", 2)])
    o("C011", "cancelled", "card", 40, [("Embroidered kaftan", 1)])
    # C012 Reda: a delivered order and a pending one.
    o("C012", "delivered", "cod", 18, [("Wi-Fi router AX1800", 1)], 15)
    o("C012", "pending", "card", 0, [("Office suite licence", 1)])


def _late_order(b: _Builder) -> None:
    """C012 Reda: a shipped order whose ETA passed 3 days ago, last scanned 5 days ago (demo note #1)."""
    oid = b.order("C012", "shipped", "cod", 8, [("Redmi Note 14 smartphone", 1)])
    did = f"D-{oid[3:]}"
    b.conn.execute("UPDATE deliveries SET eta = ? WHERE id = ?", (b.d(3), did))
    b.conn.execute(
        "UPDATE tracking_events SET happened_on = ? WHERE delivery_id = ? AND happened_on > ?",
        (b.d(5), did, b.d(5)),
    )


def _random_orders(b: _Builder, customer_ids: list[str]) -> None:
    names = sorted(b.products)
    statuses = ["delivered"] * 6 + [
        "shipped",
        "out_for_delivery",
        "packed",
        "confirmed",
        "pending",
        "cancelled",
    ]
    for cid in customer_ids:
        for _ in range(b.rng.randint(4, 9)):
            status = b.rng.choice(statuses)
            ordered = {"pending": 0, "confirmed": 1, "packed": 1, "out_for_delivery": 3, "shipped": 2}.get(
                status, b.rng.randint(5, 90)
            )
            items = [(n, b.rng.choice([1, 1, 1, 2])) for n in b.rng.sample(names, b.rng.choice([1, 1, 2, 3]))]
            delivered = max(0, ordered - b.rng.randint(2, 5)) if status == "delivered" else None
            payment = b.rng.choice(["cod", "cod", "card"])  # drawn first, so every later draw stays the same
            if any(b.products[n]["category"] == "digital" for n, _ in items):
                payment = "card"  # digital codes are card-only (docs/shop-docs/02-payments.md §2)
            b.order(cid, status, payment, ordered, items, delivered)


def seed(path: str | Path, today: date = DEFAULT_TODAY, seed_value: int = DEFAULT_SEED) -> None:
    rng = random.Random(seed_value)
    conn = connect(path)
    create_schema(conn)
    conn.execute("BEGIN")
    conn.execute("INSERT INTO meta VALUES ('today', ?), ('seed', ?)", (today.isoformat(), str(seed_value)))

    phones: set[str] = set()
    used_names = {(f, last) for _, f, last, _ in DEMO_CUSTOMERS}
    customers = list(DEMO_CUSTOMERS)
    while len(customers) < N_CUSTOMERS:
        first, last = rng.choice(FIRST_NAMES[12:]), rng.choice(LAST_NAMES)
        if (first, last) not in used_names:
            used_names.add((first, last))
            customers.append((f"C{len(customers) + 1:03d}", first, last, rng.choice(["darija", "fr", "en"])))
    for cid, first, last, lang in customers:
        phone = ""
        while not phone or phone in phones:
            phone = rng.choice(["06", "07"]) + f"{rng.randint(0, 10**8 - 1):08d}"
        phones.add(phone)
        city = rng.choice(sorted(CITIES))
        address = f"{rng.randint(1, 180)} {rng.choice(CITIES[city])}, {city}"
        conn.execute(
            "INSERT INTO customers VALUES (?,?,?,?,?,?,?,0)", (cid, first, last, phone, city, address, lang)
        )

    n = 0
    for category, items in PRODUCTS.items():
        for name, desc, price, rule, labels in items:
            n += 1
            pid = f"P{n:03d}"
            conn.execute(
                "INSERT INTO products VALUES (?,?,?,?,?,?)", (pid, name, category, desc, price, rule)
            )
            for i, label in enumerate(labels, 1):
                stock = 0 if rng.random() < 0.12 else rng.randint(1, 40)
                conn.execute(
                    "INSERT INTO product_variants VALUES (?,?,?,?)", (f"{pid}-{i}", pid, label, stock)
                )

    b = _Builder(conn, rng, today)
    _demo_orders(b)
    _random_orders(b, [c[0] for c in customers[len(DEMO_CUSTOMERS) :]])
    _late_order(b)  # last, so every earlier id and random draw stays as it was
    conn.executemany("INSERT INTO faq VALUES (?,?,?,?,?,?)", FAQ)
    conn.executemany("INSERT INTO policies VALUES (?,?,?,?)", POLICIES)
    conn.execute("COMMIT")
    conn.close()


def situations_for(conn: sqlite3.Connection, customer_id: str) -> set[str]:
    """What a customer can demo, derived from the data with the real rules (so it never drifts)."""
    today = shop_today(conn)
    orders = conn.execute("SELECT * FROM orders WHERE customer_id = ?", (customer_id,)).fetchall()
    found = {f"payment_{o['payment_method']}" for o in orders} | {f"status_{o['status']}" for o in orders}
    found.add("no_orders" if not orders else "multiple_orders" if len(orders) > 1 else "one_order")
    for o in orders:
        eta = conn.execute("SELECT eta FROM deliveries WHERE order_id = ?", (o["id"],)).fetchone()
        if eta and rules.delivery_late(order_status=o["status"], eta=eta["eta"], today=today):
            found.add("delivery_late")
        items = conn.execute(
            "SELECT p.category, p.return_rule FROM order_items i JOIN products p ON p.id = i.product_id "
            "WHERE i.order_id = ?",
            (o["id"],),
        ).fetchall()
        delivered_on = date.fromisoformat(o["delivered_on"]) if o["delivered_on"] else None
        for it in items:
            args = dict(category=it["category"], return_rule=it["return_rule"], order_status=o["status"],
                        delivered_on=delivered_on, today=today, opened=False, unused_with_packaging=True)  # fmt: skip
            normal = rules.return_eligibility(reason="changed_mind", **args)
            defective = rules.return_eligibility(reason="defective", **args)
            if normal.allowed:
                found.add("return_inside_window")
                if normal.window_days == rules.LONG_WINDOW_DAYS and (today - delivered_on).days > 7:
                    found.add("fashion_14_day_window")
                if it["return_rule"] == "hygiene":
                    found.add("hygiene_item_returnable_if_unopened")
            elif normal.code == "window_passed":
                found.add("return_outside_window")
                if defective.allowed:
                    found.add("defective_within_30_days")
            elif normal.code in ("non_returnable_digital", "non_returnable_underwear"):
                found.add(normal.code)
    for table in ("refunds", "returns"):
        for r in conn.execute(
            f"SELECT t.status FROM {table} t JOIN orders o ON o.id = t.order_id WHERE o.customer_id = ?",
            (customer_id,),
        ):
            found.add(f"{table[:-1]}_{r['status']}")
    return found


def scenario_manifest(conn: sqlite3.Connection) -> list[dict]:
    manifest = []
    for cid, *_ in DEMO_CUSTOMERS:
        c = conn.execute("SELECT * FROM customers WHERE id = ?", (cid,)).fetchone()
        orders = [
            r["id"] for r in conn.execute("SELECT id FROM orders WHERE customer_id = ? ORDER BY id", (cid,))
        ]
        manifest.append(
            {
                "customer_id": cid,
                "name": f"{c['first_name']} {c['last_name']}",
                "phone": c["phone"],
                "language": c["language"],
                "orders": orders,
                "situations": sorted(situations_for(conn, cid)),
            }
        )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", default="data/shop.db")
    parser.add_argument("--reset", action="store_true", help="delete an existing database first")
    parser.add_argument("--if-missing", action="store_true", help="do nothing if the database exists")
    parser.add_argument("--today", type=date.fromisoformat, default=DEFAULT_TODAY)
    args = parser.parse_args()
    db = Path(args.db)
    if db.exists() and args.if_missing:
        print(f"{db} exists; keeping it.")
        return
    if db.exists():
        if not args.reset:
            raise SystemExit(
                f"{db} exists; pass --reset to replace it (all calls, proposals and tickets are lost)."
            )
        for suffix in ("", "-wal", "-shm"):
            Path(f"{db}{suffix}").unlink(missing_ok=True)
    seed(db, args.today)
    conn = connect(db)
    manifest = scenario_manifest(conn)
    out = db.with_name("scenario_manifest.json")
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    counts = {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("customers", "products", "orders")
    }
    print(f"Seeded {db} ({counts}); manifest → {out}")


if __name__ == "__main__":
    main()
