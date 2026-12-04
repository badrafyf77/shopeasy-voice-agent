# 0003: Identity check and write access for v1

- Status: **accepted** (your choice, 2026-12-04, Phase 2)
- Context: ARCHITECTURE §1 asked for "phone number + name confirmation to read orders" and "order number as a second factor for write actions". When the code layer was built, two weaknesses showed up:
  1. With the planned flow (`verify_customer(phone)`, then Sara reads back the first name, then the caller says yes), anyone who knows a phone number learns the owner's first name and passes by saying yes. It is effectively a phone-only check.
  2. An order number only proves something if the caller says it. But Live sees order numbers in the brain's answers, so it could copy them into the check.

## Decision
1. **Identity as designed.** `verify_customer(phone)` makes code look up the phone (system-only MCP tool `find_customer_by_phone`). Sara reads back the first name, and `confirm_identity(confirmed)` sets the caller to verified. An unknown phone or a "no" counts as a failure; the 3rd failure creates an `identity_failed` ticket. A malformed number (likely a transcription slip) does not count. A verified caller cannot switch identity mid-call. Code: `core/identity.py` (pure state machine), `core/live_tools.py`.
2. **No second factor in v1.** An action runs after the verified caller's explicit yes in `confirm_action(proposal_id, confirmed)`. The MCP-side containment stays the same:
   - `confirm_action` only accepts proposals that code saw in this call;
   - it mints a **one-off write token for that proposal's order** (`core/gateway.py`);
   - specialists only ever hold read tokens, so they can propose but never execute;
   - the server still checks the same call and customer, the confirmation, and the business rules at execution time.

## Accepted risk
For this demo with fake data, accepted:
- someone who knows a customer's phone number can pass as that customer and cancel or return orders;
- every refund still needs human approval.

Revisit before any real deployment: name said by the caller and checked in code, or an order number or OTP as a second factor.
