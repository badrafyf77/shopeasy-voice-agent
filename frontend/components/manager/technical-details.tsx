import { Badge } from "@/components/ui/badge";
import type { Trace } from "@/lib/api";
import { cn } from "@/lib/utils";

/** For debugging: what the brain did, the versions and the raw transcript. Folded, a manager never needs it. */
export function TechnicalDetails({ trace }: { trace: Trace }) {
  const t = trace.totals;
  return (
    <details className="p-4 text-xs">
      <summary className="cursor-pointer text-sm text-muted-foreground">Technical details</summary>
      <div className="mt-3 space-y-3">
        <p className="text-muted-foreground">
          <span className="font-mono">{trace.call_id}</span> · {t.lm_calls} LM calls · {t.tokens} tokens · ${t.cost_usd.toFixed(4)}
        </p>
        {trace.flags.length > 0 && (
          <div aria-label="Flags" role="group" className="flex flex-wrap gap-1">
            {trace.flags.map((f, i) => (
              <Badge key={i} variant={f.hard ? "destructive" : "secondary"}>
                turn {String(f.turn)} · {String(f.reason ?? f.kind)}
              </Badge>
            ))}
          </div>
        )}
        {trace.brain_turns.map((b, i) => (
          <details key={i} className="rounded-lg border p-2">
            <summary className="cursor-pointer">
              Turn {b.turn} · brain {(b.ms / 1000).toFixed(1)} s · {b.specialists.join(", ") || b.route.map((r) => r.name).join(", ")} · ${b.cost_usd.toFixed(4)}
            </summary>
            <div className="mt-2 space-y-2 text-xs">
              <p>
                <b>Delegate:</b> {b.request_en}
              </p>
              <p>
                <b>Route:</b> {b.route.map((r) => `${r.name}(${JSON.stringify(r.args)})`).join(" · ") || "–"}
              </p>
              {b.shop_calls.map((c, j) => (
                <details key={j} className="ml-2">
                  <summary className="cursor-pointer">
                    <b>{c.tool.startsWith("search_") ? "Retrieve" : "Exec"}:</b> {c.specialist} · {c.tool} · {c.ms ?? "?"} ms
                    {c.error && <span className="text-destructive"> · error</span>}
                    {c.retrieved.length > 0 && ` · ${c.retrieved.map((r) => `#${r.rank} ${r.id}`).join(", ")}`}
                  </summary>
                  <pre className="mt-1 whitespace-pre-wrap break-all">{JSON.stringify(c.args)}</pre>
                  <pre className="mt-1 whitespace-pre-wrap break-all text-muted-foreground">{c.error ?? c.output}</pre>
                </details>
              ))}
              <p>
                <b>Answer:</b> {b.answer.say} {b.answer.next_action !== "none" && <Badge variant="outline">{b.answer.next_action}</Badge>}
              </p>
              <p>
                <b>Gate:</b> {b.gate_flags.map((f) => f.kind).join(", ") || "clean"}
              </p>
              <p className="text-muted-foreground">
                {b.lm.map((c) => `${c.served ?? c.model} ${c.ms} ms ${c.tokens ?? "?"} tok`).join(" · ")}
              </p>
            </div>
          </details>
        ))}
    
        <details className="rounded-lg border p-2 text-xs">
          <summary className="cursor-pointer">Versions and steps</summary>
          <ul className="mt-2 space-y-0.5 font-mono">
            {Object.entries(trace.versions ?? {}).map(([k, v]) => (
              <li key={k}>
                {k}: {v ?? "–"}
              </li>
            ))}
            <li>served: {t.served_models.join(", ") || "–"}</li>
          </ul>
          <ol className="mt-2 space-y-0.5">
            {trace.steps.map((s, i) => (
              <li key={i}>
                turn {s.turn} · <b>{s.state ?? "–"}</b> · {s.kind} {s.kind === "tool_call" ? `${String(s.data.tool)} ${String(s.data.ms ?? "")} ms` : ""}
              </li>
            ))}
          </ol>
        </details>
    
        {trace.raw.length > 0 && (
          <details className="rounded-lg border p-2 text-xs">
            <summary className="cursor-pointer">Live&apos;s raw transcript messages ({trace.raw.length})</summary>
            <ol className="mt-2 space-y-0.5 font-mono">
              {trace.raw.map((r, i) => (
                <li key={i} className={cn(r.partial && "text-muted-foreground")}>
                  {r.at.slice(11, 23)} {r.dir === "in" ? "caller" : "Sara"} {r.partial ? "…" : "✓"} {r.text}
                </li>
              ))}
            </ol>
          </details>
        )}
      </div>
    </details>
  );
}
