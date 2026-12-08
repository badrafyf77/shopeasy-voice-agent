# 0008: The shop runs on the real date

- Status: **accepted** (Phase 11, task 11.1, 2026-12-08, your call)
- Context: demo note #1. The shop's clock was frozen at 2026-12-01. On a real 6 December, an order due on
  3 December still looked "on its way", because for the shop it was still 1 December. Neither Sara nor the brain
  was told the date, and nothing marked a delivery as late.

## Options
1. **Fixed demo date**: keep 2026-12-01 and tell Sara and the brain. Less code, but a caller on a real date hears
   a wrong "today". That is the root of note #1, and your friends' calls in Phase 13 would hit it.
2. **Real date (chosen)**: when the MCP servers start, they move the shop's whole world so that its `today` is the
   real date (`shop.db.shift_dates`). Every "N days ago" stays the same, so the demo situations keep their meaning
   (C001's order is still delivered 3 days ago, C004's TV still 20 days ago).

## Decision
- `shift_dates(conn, date.today())` runs in `open_shop`, when each MCP server starts. It moves the day dates
  (orders, deliveries, tracking, seeded returns and refunds) and `meta.today`. Returns and refunds made during
  calls (`proposal_id` set) keep the real day they happened. Timestamps (`*_at`) are real times and never move.
- Eval and CLI scratch copies (`brain.cli.scratch_shop`) are moved back to the seed's date, 2026-12-01, because the
  datasets hold facts of that date ("delivered 2026-11-11"). The scenario generator reads the same pinned copy.
- The brain gets `today` in `call_state` on every request; Sara gets "Today is …" at the end of her instruction.
  Both come from `CallState.today`: the real date in production, the shop's pinned date in evals.
- Lateness is code, not judgment: `rules.delivery_late` (on its way and the ETA is before today) adds
  `late: true` to `get_order` and `track_delivery`. The seed has one late order: C012 Reda's Redmi Note 14,
  shipped 8 days ago, ETA passed 3 days ago, last scanned 5 days ago (situation `delivery_late`). It is created
  last, so no earlier order id changes. An existing `data/shop.db` needs `--reset` to get it.
- Task 11.2: the orders specialist says a late order is late, apologizes and offers a follow-up; when the customer
  accepts, the supervisor hands off with the new reason `delivery_problem` (a ticket for staff). Task 11.6 widened
  it to a delivery the customer says differs from the tracking (your call `555dbb6a`: "it arrived").

## Limits
- shortcut: the date moves only when a server starts; a call across midnight keeps the day before.
