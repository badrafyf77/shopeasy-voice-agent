"use client";

import { Brain, ShieldAlert, Wrench } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FLAG_KINDS, type CallEvent } from "@/lib/call-state";
import { cn } from "@/lib/utils";

const STEP_LABEL: Record<string, string> = {
  supervisor: "Supervisor: routing the request",
  orders: "Orders specialist",
  faq: "FAQ specialist",
  catalog: "Catalog specialist",
  returns_refunds: "Returns & refunds specialist",
  refund_reviewer: "Refund reviewer",
};

const NOTE_KINDS = new Set(["handoff", "limit", "live_fallback"]);

/** What the code layer and the brain are doing behind Sara: current step, tool calls, guardrail flags. */
export function BrainPanel({ events, step, live }: { events: CallEvent[]; step: string | null; live: boolean }) {
  const tools = events.filter((e) => e.kind === "tool_call").slice(0, 8);
  const flags = events.filter((e) => FLAG_KINDS.has(e.kind) || NOTE_KINDS.has(e.kind)).slice(0, 6);
  const steps = events.filter((e) => e.kind === "brain_step").slice(0, 5).reverse();

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Brain className="size-4" /> Agent brain
        </CardTitle>
        <CardDescription>Sara talks; the brain looks things up through the shop tools.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5 text-sm">
        <section aria-label="Current step">
          <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">Step</h3>
          <p className={cn("font-medium", !step && "text-muted-foreground")} data-testid="brain-step">
            {step ? (STEP_LABEL[step] ?? step) : live ? "Waiting for a question" : "No call yet"}
          </p>
          {steps.length > 1 && (
            <p className="mt-1 text-xs text-muted-foreground">{steps.map((s) => String(s.data.step)).join(" → ")}</p>
          )}
        </section>

        <section aria-label="Tool calls">
          <h3 className="mb-2 flex items-center gap-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            <Wrench className="size-3" /> Tool calls
          </h3>
          {tools.length === 0 && <p className="text-muted-foreground">None yet.</p>}
          <ul className="space-y-1">
            {tools.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-2 rounded-md bg-muted/60 px-2 py-1">
                <span className="font-mono text-xs">{String(t.data.tool)}</span>
                <span className="flex items-center gap-2">
                  {typeof t.data.status === "string" && (
                    <Badge variant="outline" className="font-normal">
                      {t.data.status.replaceAll("_", " ")}
                    </Badge>
                  )}
                  <span className="tabular-nums text-xs text-muted-foreground">{Number(t.data.ms)} ms</span>
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section aria-label="Guardrails">
          <h3 className="mb-2 flex items-center gap-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            <ShieldAlert className="size-3" /> Guardrails and handoffs
          </h3>
          {flags.length === 0 && <p className="text-muted-foreground">Nothing flagged.</p>}
          <ul className="space-y-1">
            {flags.map((f) => (
              <li key={f.id} className="flex items-center gap-2">
                <Badge
                  variant={f.data.hard || f.kind === "injection" ? "destructive" : "secondary"}
                  className={cn(NOTE_KINDS.has(f.kind) && "bg-saffron text-saffron-foreground")}
                >
                  {f.kind.replaceAll("_", " ")}
                </Badge>
                <span className="truncate text-xs text-muted-foreground">{describe(f)}</span>
              </li>
            ))}
          </ul>
        </section>
      </CardContent>
    </Card>
  );
}

function describe(e: CallEvent): string {
  const d = e.data;
  if (e.kind === "handoff") return `${String(d.reason).replaceAll("_", " ")} · ticket ${String(d.ticket_id)}`;
  if (e.kind === "injection") return `attempt ${String(d.attempts)}${d.end_call ? " · ending the call" : ""}`;
  if (e.kind === "live_fallback") return "main voice model down · fallback model";
  return String(d.kind ?? "").replaceAll("_", " ");
}
