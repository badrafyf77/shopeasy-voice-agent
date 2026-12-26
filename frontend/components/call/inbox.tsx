"use client";

import { useEffect, useState } from "react";

import { when } from "@/components/manager/words";
import { api, type Notification } from "@/lib/api";

/** Messages the shop sent to a customer (refund decisions, tickets). Polls while open. */
export function Inbox({ customerId, refreshKey }: { customerId: string; refreshKey: number }) {
  const [items, setItems] = useState<Notification[]>([]);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api<{ notifications: Notification[] }>(`/api/demo/customers/${customerId}/inbox`)
        .then((r) => alive && setItems(r.notifications))
        .catch(() => {});
    void load();
    const timer = setInterval(load, 5000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [customerId, refreshKey]);

  if (items.length === 0) return <p className="text-muted-foreground">No messages yet. Refund decisions show here.</p>;
  return (
    <ul className="space-y-2" aria-label="Messages from ShopEasy">
      {items.slice(0, 8).map((n) => (
        <li key={n.id} className="rounded-lg border bg-card p-3">
          <div className="flex justify-between gap-2">
            <span className="font-medium">{n.title}</span>
            <time className="shrink-0 text-xs text-muted-foreground">{when(n.created_at)}</time>
          </div>
          <p className="mt-1 text-muted-foreground">{n.body}</p>
        </li>
      ))}
    </ul>
  );
}
