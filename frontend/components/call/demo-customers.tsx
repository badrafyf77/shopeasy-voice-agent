"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Inbox } from "@/components/call/inbox";
import { situations } from "@/components/call/situations";
import { language } from "@/components/manager/words";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type DemoCustomer } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Who to call as: the seeded demo customers and what each one lets you try. The picked one opens. */
export function DemoCustomers({
  selected,
  onSelect,
  refreshKey,
}: {
  selected: DemoCustomer | null;
  onSelect: (customer: DemoCustomer | null) => void;
  refreshKey: number;
}) {
  const [customers, setCustomers] = useState<DemoCustomer[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<{ customers: DemoCustomer[] }>("/api/demo/customers")
      .then((r) => setCustomers(r.customers))
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <Card className="min-h-0">
      <CardHeader>
        <CardTitle>Who is calling?</CardTitle>
        <CardDescription>Pick a demo customer. Sara asks for their phone number.</CardDescription>
      </CardHeader>
      <CardContent className="min-h-0 flex-1 px-2 lg:overflow-y-auto">
        {error && <p className="px-2 text-destructive">Could not load the customers: {error}</p>}
        {!customers && !error && <p className="px-2 text-muted-foreground">Loading…</p>}
        <ul className="space-y-1" aria-label="Demo customers">
          {customers?.map((c) => {
            const open = selected?.customer_id === c.customer_id;
            const tries = situations(c.situations);
            return (
              <li key={c.customer_id} className={cn("rounded-lg", open && "bg-accent")}>
                <button
                  type="button"
                  aria-expanded={open}
                  onClick={() => onSelect(open ? null : c)}
                  className="w-full rounded-lg px-3 py-2.5 text-left outline-none hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring"
                >
                  <span className="flex items-baseline justify-between gap-2">
                    <span className="font-medium">{c.name}</span>
                    <span className="text-xs text-muted-foreground">{language(c.language)}</span>
                  </span>
                  {!open && <span className="mt-0.5 block truncate text-xs text-muted-foreground">{tries.slice(0, 2).join(" · ")}</span>}
                </button>
                {open && <Details customer={c} tries={tries} refreshKey={refreshKey} />}
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}

function Details({ customer, tries, refreshKey }: { customer: DemoCustomer; tries: string[]; refreshKey: number }) {
  const [copied, setCopied] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest" });
  }, []);
  const copy = () => {
    void navigator.clipboard?.writeText(customer.phone);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <div ref={box} className="space-y-4 px-3 pt-1 pb-3">
      <div className="flex items-center gap-1">
        <span className="text-lg font-semibold tabular-nums">{customer.phone}</span>
        <Button variant="ghost" size="icon" aria-label={`Copy ${customer.name}'s phone number`} onClick={copy}>
          {copied ? <Check /> : <Copy />}
        </Button>
      </div>
      {customer.orders.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-medium text-muted-foreground">Orders</h3>
          <p className="tabular-nums">{customer.orders.join(" · ")}</p>
        </section>
      )}
      <section>
        <h3 className="mb-1 text-xs font-medium text-muted-foreground">What you can ask about</h3>
        <ul className="list-disc space-y-0.5 pl-4 marker:text-primary">
          {tries.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </section>
      <section>
        <h3 className="mb-1 text-xs font-medium text-muted-foreground">Messages from ShopEasy</h3>
        <Inbox customerId={customer.customer_id} refreshKey={refreshKey} />
      </section>
    </div>
  );
}
