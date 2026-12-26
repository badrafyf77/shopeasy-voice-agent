/** What a demo customer lets you try, in plain words. The order is what shows first: the rarest cases, then the
 * common ones. Codes come from the seed (backend shop/seed.py `situations_for`). */
const SITUATIONS: Record<string, string> = {
  no_orders: "No orders yet",
  delivery_late: "Late delivery",
  refund_pending_approval: "Refund waiting for a decision",
  refund_rejected: "Refund refused",
  refund_approved: "Refund approved",
  refund_paid: "Refund paid",
  return_pickup_scheduled: "Return pickup planned",
  return_received: "Returned item received",
  return_refunded: "Return refunded",
  non_returnable_digital: "Digital item, no returns",
  non_returnable_underwear: "Underwear, no returns",
  hygiene_item_returnable_if_unopened: "Hygiene item, returnable if unopened",
  fashion_14_day_window: "Clothes, 14 days to return",
  status_out_for_delivery: "Order arriving today",
  status_packed: "Order packed",
  status_pending: "Order just placed",
  status_shipped: "Order on its way",
  status_cancelled: "Cancelled order",
  status_confirmed: "Order confirmed",
  return_inside_window: "Item can be returned",
  defective_within_30_days: "Broken item can still be returned",
  return_outside_window: "Too late to change their mind",
  status_delivered: "Order delivered",
  payment_cod: "Pays on delivery",
  payment_card: "Pays by card",
};
const HIDDEN = new Set(["one_order", "multiple_orders"]); // the order numbers already say it

const ORDER = Object.keys(SITUATIONS);

export function situations(codes: string[]): string[] {
  return codes
    .filter((c) => !HIDDEN.has(c))
    .sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b))
    .map((c) => SITUATIONS[c] ?? c.replaceAll("_", " "));
}
