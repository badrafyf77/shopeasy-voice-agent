-- ShopEasy fake shop. Money is whole dirhams (INTEGER). Business dates are ISO 'YYYY-MM-DD'
-- relative to meta.today (the shop's frozen clock); audit/created timestamps are real UTC.

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    id              TEXT PRIMARY KEY,               -- C001
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    phone           TEXT NOT NULL UNIQUE,           -- 0612345678
    city            TEXT NOT NULL,
    address         TEXT NOT NULL,
    language        TEXT NOT NULL CHECK (language IN ('darija', 'fr', 'en')),
    store_credit_dh INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS products (
    id          TEXT PRIMARY KEY,                   -- P001
    name        TEXT NOT NULL,
    category    TEXT NOT NULL CHECK (category IN ('electronics', 'fashion', 'shoes', 'home', 'beauty', 'digital')),
    description TEXT NOT NULL,
    price_dh    INTEGER NOT NULL CHECK (price_dh > 0),
    return_rule TEXT NOT NULL CHECK (return_rule IN ('standard', 'hygiene', 'underwear', 'digital'))
);

CREATE TABLE IF NOT EXISTS product_variants (
    id         TEXT PRIMARY KEY,                    -- P001-1
    product_id TEXT NOT NULL REFERENCES products(id),
    label      TEXT NOT NULL,                       -- size / color / capacity
    stock      INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    id             TEXT PRIMARY KEY,                -- SE-100001
    customer_id    TEXT NOT NULL REFERENCES customers(id),
    status         TEXT NOT NULL CHECK (status IN ('pending', 'confirmed', 'packed', 'shipped',
                       'out_for_delivery', 'delivered', 'cancelled')),
    payment_method TEXT NOT NULL CHECK (payment_method IN ('cod', 'card')),
    payment_status TEXT NOT NULL CHECK (payment_status IN ('unpaid', 'paid')),
    total_dh       INTEGER NOT NULL CHECK (total_dh > 0),
    ordered_on     TEXT NOT NULL,
    delivered_on   TEXT,
    address        TEXT NOT NULL,
    notes          TEXT NOT NULL DEFAULT ''         -- customer-written: untrusted text
);

CREATE TABLE IF NOT EXISTS order_items (
    id            TEXT PRIMARY KEY,                 -- SE-100001-1
    order_id      TEXT NOT NULL REFERENCES orders(id),
    product_id    TEXT NOT NULL REFERENCES products(id),
    variant_id    TEXT NOT NULL REFERENCES product_variants(id),
    qty           INTEGER NOT NULL CHECK (qty > 0),
    unit_price_dh INTEGER NOT NULL CHECK (unit_price_dh > 0)
);

CREATE TABLE IF NOT EXISTS deliveries (
    id              TEXT PRIMARY KEY,
    order_id        TEXT NOT NULL UNIQUE REFERENCES orders(id),
    carrier         TEXT NOT NULL,
    tracking_number TEXT NOT NULL,
    status          TEXT NOT NULL,
    eta             TEXT                            -- NULL once delivered
);

CREATE TABLE IF NOT EXISTS tracking_events (
    id          INTEGER PRIMARY KEY,
    delivery_id TEXT NOT NULL REFERENCES deliveries(id),
    happened_on TEXT NOT NULL,
    status      TEXT NOT NULL,
    location    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proposals (
    id          TEXT PRIMARY KEY,                   -- PR-<random>: issued by code only
    call_id     TEXT NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    type        TEXT NOT NULL CHECK (type IN ('cancellation', 'return', 'refund')),
    order_id    TEXT NOT NULL REFERENCES orders(id),
    payload     TEXT NOT NULL,                      -- JSON
    status      TEXT NOT NULL CHECK (status IN ('proposed', 'executed', 'failed')),
    result      TEXT,                               -- JSON
    created_at  TEXT NOT NULL,
    executed_at TEXT
);

CREATE TABLE IF NOT EXISTS returns (
    id            TEXT PRIMARY KEY,
    order_id      TEXT NOT NULL REFERENCES orders(id),
    order_item_id TEXT NOT NULL REFERENCES order_items(id),
    reason        TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('pickup_scheduled', 'received', 'refunded', 'rejected')),
    pickup_fee_dh INTEGER NOT NULL,
    refund_method TEXT,
    created_on    TEXT NOT NULL,
    proposal_id   TEXT REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS refunds (
    id          TEXT PRIMARY KEY,
    order_id    TEXT NOT NULL REFERENCES orders(id),
    return_id   TEXT REFERENCES returns(id),
    amount_dh   INTEGER NOT NULL CHECK (amount_dh > 0),
    method      TEXT NOT NULL CHECK (method IN ('card', 'store_credit', 'bank_transfer')),
    iban        TEXT,
    reason      TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('pending_approval', 'approved', 'rejected', 'paid')),
    created_on  TEXT NOT NULL,
    decided_on  TEXT,
    decided_by  TEXT,
    proposal_id TEXT REFERENCES proposals(id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id          TEXT PRIMARY KEY,
    call_id     TEXT NOT NULL,
    customer_id TEXT REFERENCES customers(id),      -- NULL for unverified callers
    reason_code TEXT NOT NULL,
    summary     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id          INTEGER PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(id),
    title       TEXT NOT NULL,
    body        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    read        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS faq (
    id          TEXT PRIMARY KEY,                   -- FAQ01
    topic       TEXT NOT NULL,
    question_en TEXT NOT NULL,
    answer_en   TEXT NOT NULL,
    question_fr TEXT NOT NULL,
    answer_fr   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    id      TEXT PRIMARY KEY,                       -- returns, refunds, cancellation, delivery, payment
    title   TEXT NOT NULL,
    body_en TEXT NOT NULL,
    body_fr TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY,
    at      TEXT NOT NULL,
    call_id TEXT,
    actor   TEXT NOT NULL,                          -- customer id, 'anonymous' or 'system'
    action  TEXT NOT NULL,
    target  TEXT,
    details TEXT NOT NULL DEFAULT '{}'              -- JSON
);

CREATE TABLE IF NOT EXISTS calls (
    id          TEXT PRIMARY KEY,
    started_at  TEXT NOT NULL,
    ended_at    TEXT,
    customer_id TEXT REFERENCES customers(id),
    language    TEXT,
    outcome     TEXT
);

CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_refunds_order ON refunds(order_id);
CREATE INDEX IF NOT EXISTS idx_proposals_call ON proposals(call_id);
