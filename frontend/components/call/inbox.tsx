"use client";

import { Bell } from "lucide-react";
import { useEffect, useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Notification } from "@/lib/api";

/** The selected customer's inbox (messages the shop sent: refund decisions, tickets). Polls while open. */
export function Inbox({ customerId, refreshKey }: { customerId: string | null; refreshKey: number }) {
  const [items, setItems] = useState<Notification[]>([]);

  useEffect(() => {
    if (!customerId) return;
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

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Bell className="size-4" /> Customer inbox
        </CardTitle>
        <CardDescription>{customerId ? `Messages to ${customerId}` : "Pick a demo customer to see their messages."}</CardDescription>
      </CardHeader>
      <CardContent>
        {customerId && items.length === 0 && <p className="text-sm text-muted-foreground">No messages yet.</p>}
        <ul className="space-y-2" aria-label="Inbox">
          {(customerId ? items : []).slice(0, 8).map((n) => (
            <li key={n.id} className="rounded-lg border p-3 text-sm">
              <div className="flex justify-between gap-2">
                <span className="font-medium">{n.title}</span>
                <time className="shrink-0 text-xs text-muted-foreground">{n.created_at.slice(0, 16).replace("T", " ")}</time>
              </div>
              <p className="mt-1 text-muted-foreground">{n.body}</p>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
