"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { api, type DemoCustomer } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Who to call as: the seeded demo customers and what each one can demo (from the scenario manifest). */
export function DemoCustomers({ selected, onSelect }: { selected: string | null; onSelect: (id: string) => void }) {
  const [customers, setCustomers] = useState<DemoCustomer[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    api<{ customers: DemoCustomer[] }>("/api/demo/customers")
      .then((r) => setCustomers(r.customers))
      .catch((e: Error) => setError(e.message));
  }, []);

  const copy = (phone: string) => {
    void navigator.clipboard?.writeText(phone);
    setCopied(phone);
    setTimeout(() => setCopied(null), 1500);
  };

  return (
    <Card className="flex min-h-0 flex-col">
      <CardHeader>
        <CardTitle>Demo customers</CardTitle>
        <CardDescription>Pick who you are. Sara checks your phone number, then reads your first name back.</CardDescription>
      </CardHeader>
      <CardContent className="min-h-0 flex-1 px-2">
        {error && <p className="px-2 text-sm text-destructive">Could not load customers: {error}</p>}
        {!customers && !error && <p className="px-2 text-sm text-muted-foreground">Loading…</p>}
        <ScrollArea className="h-[calc(100vh-17rem)]">
          <ul className="space-y-1 px-2" aria-label="Demo customers">
            {customers?.map((c) => (
              <li key={c.customer_id}>
                <div
                  role="button"
                  tabIndex={0}
                  aria-pressed={selected === c.customer_id}
                  onClick={() => onSelect(c.customer_id)}
                  onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(c.customer_id)}
                  className={cn(
                    "rounded-lg border border-transparent p-3 text-sm outline-none hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring",
                    selected === c.customer_id && "border-primary/40 bg-accent",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{c.name}</span>
                    <Badge variant="outline">{c.language}</Badge>
                  </div>
                  <div className="mt-1 flex items-center gap-1 font-mono text-xs text-muted-foreground">
                    {c.phone}
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-6"
                      aria-label={`Copy ${c.name}'s phone number`}
                      onClick={(e) => {
                        e.stopPropagation();
                        copy(c.phone);
                      }}
                    >
                      {copied === c.phone ? <Check /> : <Copy />}
                    </Button>
                    <span className="ml-auto">{c.orders.join(" · ")}</span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {c.situations.map((s) => (
                      <Badge key={s} variant="secondary" className="font-normal">
                        {s.replaceAll("_", " ")}
                      </Badge>
                    ))}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}
