import { Play } from "lucide-react";
import { useMemo, type ReactNode } from "react";

import { BidiText, textDir } from "@/components/bidi-text";
import { nextStep, shopStep, timeline, took, type Group, type Step } from "@/components/manager/timeline";
import { clock } from "@/components/manager/words";
import type { BrainTurn, ShopCall, Trace } from "@/lib/api";
import { cn } from "@/lib/utils";

const middle = (values: number[]) => values.sort((a, b) => a - b)[Math.floor(values.length / 2)];

/** What Sara did in the call, in order, one block per caller message. The raw data is folded at the end. */
export function TechnicalDetails({ trace, onPlay }: { trace: Trace; onPlay?: (from: number) => void }) {
  const groups = useMemo(() => timeline(trace), [trace]);
  const waits = trace.turns.flatMap((t) => t.wait ?? []);
  const lookups = trace.brain_turns.map((b) => b.ms);
  const warnings = groups.flatMap((g) => g.steps).filter((s) => s.tone === "warn" || s.tone === "bad").length;
  return (
    <details className="p-4">
      <summary className="cursor-pointer font-medium">
        Technical details <span className="font-normal text-muted-foreground">· what Sara did, step by step</span>
      </summary>
      <div className="mt-4 space-y-5">
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Fact name="Sara starts to speak" value={waits.length ? `${middle(waits).toFixed(1)} s` : "–"} note={waits.length ? "usual wait after the caller stops" : "no spoken message to measure"} />
          <Fact name="Lookups" value={String(lookups.length)} note={lookups.length ? `longest ${took(Math.max(...lookups))}` : "nothing to look up"} />
          <Fact name="Warnings" value={String(warnings)} note={warnings ? "marked in the steps below" : "no technical problem seen"} />
          <Fact name="AI cost" value={trace.totals.cost_usd ? `$${trace.totals.cost_usd.toFixed(4)}` : "–"} note={trace.totals.cost_usd ? "for the lookups" : "not recorded"} />
        </dl>
        <ol className="space-y-6" aria-label="Steps of the call">
          {groups.map((g) => (
            <Block key={g.turn} group={g} onPlay={onPlay} />
          ))}
        </ol>
        <Developers trace={trace} />
      </div>
    </details>
  );
}

function Fact({ name, value, note }: { name: string; value: string; note: string }) {
  return (
    <div className="rounded-lg bg-muted/50 p-3">
      <dt className="text-xs text-muted-foreground">{name}</dt>
      <dd>
        <span className="block text-lg font-semibold">{value}</span>
        <span className="block text-xs text-muted-foreground">{note}</span>
      </dd>
    </div>
  );
}

function Block({ group: { caller, steps, notes }, onPlay }: { group: Group; onPlay?: (from: number) => void }) {
  return (
    <li>
      <div className={cn("rounded-lg px-3 py-2", caller ? "bg-chart-2/10" : "bg-muted/50")}>
        <div className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
          {caller ? (
            <>
              <Time at={caller.start} onPlay={onPlay} />
              <b className="font-medium text-foreground">Caller</b>
              {caller.wait !== null && <span className="ml-auto">Sara spoke after {caller.wait.toFixed(1)} s</span>}
            </>
          ) : (
            <b className="font-medium text-foreground">Start of the call</b>
          )}
        </div>
        {caller && <Words text={caller.text || "…"} />}
      </div>
      <ol className="mt-3 ml-4 space-y-3 border-l pl-6">
        {steps.map((step, i) => (
          <StepRow key={i} step={step} onPlay={onPlay} />
        ))}
        {steps.length === 0 && <li className="text-muted-foreground">Sara did nothing before the next message.</li>}
      </ol>
      {notes.length > 0 && <p className="mt-3 ml-10 text-xs text-muted-foreground">Small remarks: {notes.join(", ")}</p>}
    </li>
  );
}

function StepRow({ step, onPlay }: { step: Step; onPlay?: (from: number) => void }) {
  const Icon = step.icon;
  return (
    <li className="relative">
      <span
        className={cn(
          "absolute top-0 -left-9 grid size-6 place-items-center rounded-full bg-muted text-muted-foreground ring-4 ring-card",
          step.said && "bg-chart-1 text-white",
          step.tone === "good" && "bg-emerald-600 text-white",
          step.tone === "warn" && "bg-saffron text-saffron-foreground",
          step.tone === "bad" && "bg-destructive text-white dark:text-background",
        )}
        aria-hidden
      >
        <Icon className="size-3.5" />
      </span>
      <div className="flex flex-wrap items-baseline gap-x-2">
        <Time at={step.at} onPlay={step.said ? onPlay : undefined} />
        <span className="font-medium">{step.title}</span>
        {step.afterEnd && <span className="text-xs text-muted-foreground">after the call ended</span>}
        {step.ms !== undefined && <span className="ml-auto text-xs text-muted-foreground tabular-nums">{took(step.ms)}</span>}
      </div>
      {step.detail && <Words text={step.detail} muted={!step.said} />}
      {step.lookup && <Lookup lookup={step.lookup} at={step.at} />}
    </li>
  );
}

function Lookup({ lookup, at }: { lookup: BrainTurn; at: number }) {
  const next = nextStep(lookup);
  const inShop = lookup.shop_calls.reduce((sum, call) => sum + (call.ms ?? 0), 0);
  return (
    <div className="mt-1.5 space-y-2 rounded-lg border p-3">
      <p>
        <span className="text-muted-foreground">Question: </span>
        {lookup.request_en}
      </p>
      {lookup.shop_calls.length > 0 && (
        <ol className="space-y-1.5" aria-label="What was checked">
          {lookup.shop_calls.map((call, i) => (
            <Checked key={i} number={i + 1} call={call} />
          ))}
        </ol>
      )}
      {!lookup.unfinished && (
        <p>
          <span className="text-muted-foreground">Answer for Sara: </span>
          {lookup.answer.say}
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        {lookup.unfinished ? "Stopped" : "Answer ready"} at {clock(at + lookup.ms / 1000)}, after {took(lookup.ms)}
        {inShop < lookup.ms / 2 && ", mostly the AI thinking"}.
      </p>
      {next && (
        <p>
          <span className="text-muted-foreground">Next: </span>
          {next}
        </p>
      )}
    </div>
  );
}

function Checked({ number, call }: { number: number; call: ShopCall }) {
  const about = call.args.order_id ?? call.args.product_id ?? call.args.query;
  return (
    <li>
      <details>
        <summary className="flex cursor-pointer flex-wrap items-baseline gap-x-2 rounded hover:bg-muted/60">
          <span className="text-muted-foreground tabular-nums">{number}.</span>
          <span className="font-medium">{shopStep(call.tool)}</span>
          {about !== undefined && <span className="min-w-0 break-words text-muted-foreground">{String(about)}</span>}
          {call.error && <span className="font-medium text-destructive">failed</span>}
          <span className="ml-auto text-xs text-muted-foreground tabular-nums">
            {call.ms !== null && `${took(call.ms)} · `}
            <span className="underline underline-offset-2">data</span>
          </span>
        </summary>
        <Raw>{call.error ?? call.output}</Raw>
      </details>
    </li>
  );
}

function Time({ at, onPlay }: { at: number; onPlay?: (from: number) => void }) {
  if (!onPlay) return <span className="text-xs text-muted-foreground tabular-nums">{clock(at)}</span>;
  return (
    <button type="button" onClick={() => onPlay(at)} aria-label={`Play from ${clock(at)}`} className="flex items-center gap-1 rounded text-xs text-muted-foreground tabular-nums hover:text-foreground hover:underline">
      <Play className="size-3" aria-hidden /> {clock(at)}
    </button>
  );
}

function Words({ text, muted }: { text: string; muted?: boolean }) {
  return (
    <p dir={textDir(text)} className={cn("mt-0.5 w-fit max-w-full break-words text-start", muted && "text-muted-foreground")}>
      <BidiText text={text} />
    </p>
  );
}

const Raw = ({ children }: { children: ReactNode }) => (
  <pre className="mt-1.5 max-h-60 overflow-auto rounded-md bg-muted/60 p-2 text-xs break-words whitespace-pre-wrap" tabIndex={0}>
    {children}
  </pre>
);

/** Everything the timeline leaves out, for debugging. */
function Developers({ trace }: { trace: Trace }) {
  const t = trace.totals;
  const lines = {
    "Versions and models": [
      `call: ${trace.call_id}`,
      `AI calls: ${t.lm_calls} · ${t.tokens} tokens`,
      `served: ${t.served_models.join(", ") || "–"}`,
      ...Object.entries(trace.versions ?? {}).map(([k, v]) => `${k}: ${v ?? "–"}`),
    ],
    "AI calls per lookup": trace.brain_turns.flatMap((b, i) => [
      `lookup ${i + 1} · ${b.route.map((r) => `${r.name}(${JSON.stringify(r.args)})`).join(" · ") || "no route"}`,
      ...b.lm.map((c) => `    ${c.served ?? c.model} · ${c.ms} ms · ${c.tokens ?? "?"} tokens${c.error ? ` · ${c.error}` : ""}`),
    ]),
    "All events": trace.steps.map((s) => `${s.at.slice(11, 23)} · message ${s.turn} · ${s.state ?? "–"} · ${s.kind} ${["brain_turn", "transcript"].includes(s.kind) ? "" : JSON.stringify(s.data)}`),
    "Raw transcript": trace.raw.map((r) => `${r.at.slice(11, 23)} ${r.dir === "in" ? "caller" : "Sara"} ${r.partial ? "…" : "✓"} ${r.text}`),
  };
  return (
    <details className="rounded-lg border px-3 py-2">
      <summary className="cursor-pointer text-muted-foreground">For developers</summary>
      <div className="space-y-2 pt-3 pb-1">
        {Object.entries(lines).map(
          ([name, rows]) =>
            rows.length > 0 && (
              <details key={name}>
                <summary className="cursor-pointer">
                  {name} <span className="text-muted-foreground">({rows.length})</span>
                </summary>
                <Raw>{rows.join("\n")}</Raw>
              </details>
            ),
        )}
      </div>
    </details>
  );
}
