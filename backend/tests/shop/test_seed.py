from datetime import date

from shopeasy.shop.db import connect
from shopeasy.shop.seed import DEFAULT_TODAY, REQUIRED_SITUATIONS, scenario_manifest, seed

TABLES = [
    "meta", "customers", "products", "product_variants", "orders", "order_items", "deliveries",
    "tracking_events", "returns", "refunds", "faq", "policies",
]  # fmt: skip


def dump(path):
    conn = connect(path)
    return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY 1")] for t in TABLES}


def test_same_seed_gives_identical_data(tmp_path):
    seed(tmp_path / "a.db")
    seed(tmp_path / "b.db")
    assert dump(tmp_path / "a.db") == dump(tmp_path / "b.db")


def test_sizes_and_integrity(shop_db):
    conn = connect(shop_db)
    count = lambda t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]  # noqa: E731
    assert count("customers") == 30
    assert 95 <= count("products") <= 105
    assert 6 == conn.execute("SELECT COUNT(DISTINCT category) FROM products").fetchone()[0]
    assert 120 <= count("orders") <= 180
    assert count("faq") == 28
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    phones = [r[0] for r in conn.execute("SELECT phone FROM customers")]
    assert len(set(phones)) == 30 and all(p[:2] in ("06", "07") and len(p) == 10 for p in phones)

    bad_totals = conn.execute(
        "SELECT o.id FROM orders o JOIN order_items i ON i.order_id = o.id "
        "GROUP BY o.id HAVING SUM(i.qty * i.unit_price_dh) != o.total_dh"
    ).fetchall()
    assert bad_totals == []
    cod_digital = conn.execute(
        "SELECT o.id FROM orders o JOIN order_items i ON i.order_id = o.id JOIN products p ON p.id = i.product_id "
        "WHERE p.category = 'digital' AND o.payment_method = 'cod'"
    ).fetchall()
    assert cod_digital == []  # digital codes are card-only (docs/shop-docs/02-payments.md)
    today = DEFAULT_TODAY.isoformat()
    assert (
        conn.execute("SELECT COUNT(*) FROM tracking_events WHERE happened_on > ?", (today,)).fetchone()[0]
        == 0
    )
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM orders WHERE (status = 'delivered') != (delivered_on IS NOT NULL)"
        ).fetchone()[0]
        == 0
    )
    assert (
        conn.execute(  # cash on delivery is only paid once delivered
            "SELECT COUNT(*) FROM orders WHERE payment_method = 'cod' AND (payment_status = 'paid') != (status = 'delivered')"
        ).fetchone()[0]
        == 0
    )


def test_demo_customers_cover_every_required_situation(shop_db):
    manifest = scenario_manifest(connect(shop_db))
    covered = set().union(*(set(m["situations"]) for m in manifest))
    assert REQUIRED_SITUATIONS - covered == set()
    by_id = {m["customer_id"]: m for m in manifest}
    assert "no_orders" in by_id["C010"]["situations"]
    assert {"return_outside_window", "defective_within_30_days"} <= set(by_id["C004"]["situations"])


def test_shop_clock_is_frozen_at_seed_date(shop_db):
    from shopeasy.shop.db import shop_today

    assert shop_today(connect(shop_db)) == date(2026, 12, 1)
