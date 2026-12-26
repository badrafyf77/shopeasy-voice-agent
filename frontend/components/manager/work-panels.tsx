import { Check, Clock, Headphones, X } from "lucide-react";

import { day, method, reason, waiting, when } from "@/components/manager/words";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { Refund, Ticket } from "@/lib/api";

function Intro({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-sm text-muted-foreground">{children}</p>
    </div>
  );
}

const Nothing = ({ text }: { text: string }) => <p className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">{text}</p>;

export function RefundsPanel({ refunds, busy, onDecide }: { refunds: Refund[]; busy: boolean; onDecide: (refund: Refund, approve: boolean) => void }) {
  return (
    <div className="space-y-4">
      <Intro title="Refunds to decide">Approve pays the customer (fake payment). Both answers are sent to the customer.</Intro>
      {refunds.length === 0 && <Nothing text="Nothing waiting." />}
      {refunds.map((r) => {
        const approved = r.status === "approved";
        return (
          <Card key={r.refund_id}>
            <CardContent className="flex flex-wrap items-center gap-x-6 gap-y-4">
              <p className="w-32 text-2xl font-semibold">
                {r.amount_dh.toLocaleString("en")} <span className="text-base font-normal text-muted-foreground">DH</span>
              </p>
              <div className="min-w-60 flex-1 space-y-1">
                <p className="text-base font-medium first-letter:uppercase">{r.reason}</p>
                <p className="text-muted-foreground">
                  Order {r.order_id} · Customer {r.customer_id} · Asked on {day(r.created_on)}
                </p>
                <p className="text-muted-foreground">
                  Paid back by {method(r.method).toLowerCase()}
                  {r.account && <span className="font-mono text-xs"> {r.account}</span>} · <span className="font-mono text-xs">{r.refund_id}</span>
                </p>
                {approved && <Badge variant="destructive">approved, not paid yet</Badge>}
              </div>
              <div className="flex gap-2">
                {!approved && (
                  <Button size="lg" variant="outline" disabled={busy} onClick={() => onDecide(r, false)}>
                    <X /> Reject
                  </Button>
                )}
                <Button size="lg" disabled={busy} onClick={() => onDecide(r, true)}>
                  <Check /> {approved ? "Pay now" : "Approve"}
                </Button>
              </div>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}

const NOTE_LANGUAGE: Record<string, string> = { EN: "English", FR: "Français" };

/** The staff note comes as "EN: … FR: …": one block per language. */
function notes(summary: string) {
  return summary
    .split(/(?:^|\n)(?=(?:EN|FR): )/)
    .filter((part) => part.trim())
    .map((part) => {
      const [, code, text] = part.match(/^(EN|FR): ([\s\S]*)$/) ?? [];
      return { language: NOTE_LANGUAGE[code] ?? "Note", text: (text ?? part).trim() };
    });
}

export function CallbacksPanel({ tickets, busy, onDone, onCall }: { tickets: Ticket[]; busy: boolean; onDone: (id: string) => void; onCall: (id: string) => void }) {
  return (
    <div className="space-y-4">
      <Intro title="Customers to call back">Sara promised a call back within 24 hours, on business days from 9:00 to 18:00.</Intro>
      {tickets.length === 0 && <Nothing text="Nobody to call back." />}
      {tickets.map((t) => (
        <Card key={t.ticket_id}>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap items-start gap-3">
              <div className="flex-1 space-y-1">
                <p className="text-base font-medium">{reason(t.reason_code)}</p>
                <p className="text-muted-foreground">
                  {t.customer_id ? `Customer ${t.customer_id}` : "Customer not verified"} · {when(t.created_at)} · <span className="font-mono text-xs">{t.ticket_id}</span>
                </p>
              </div>
              <Badge variant="outline">
                <Clock /> Waiting {waiting(t.created_at)}
              </Badge>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              {notes(t.summary).map((note) => (
                <div key={note.language} className="rounded-lg bg-muted/60 p-3">
                  <p className="mb-1 text-xs font-medium text-muted-foreground">{note.language}</p>
                  <p className="leading-relaxed whitespace-pre-line">{note.text}</p>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              {t.call_id && (
                <Button size="lg" variant="outline" onClick={() => onCall(t.call_id!)}>
                  <Headphones /> Open the call
                </Button>
              )}
              <Button size="lg" disabled={busy} onClick={() => onDone(t.ticket_id)}>
                <Check /> Called back
              </Button>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
