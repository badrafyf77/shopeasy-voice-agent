"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { adminToken, api, STATES, type CallSummary, type ReviewLabel, type Trace, type Verdict } from "@/lib/api";
import { BACKEND_URL } from "@/lib/config";
import { cn } from "@/lib/utils";

/** The minimal review page (plan 12.6, EVALS-DESIGN §9): one call at a time, Pass / Fail / Defer first,
 * failure details only after Fail. Hotkeys: N next, P previous, F fail, D defer. */
export function ReviewPanel() {
  const [calls, setCalls] = useState<CallSummary[] | null>(null);
  const [left, setLeft] = useState(0);
  const [modes, setModes] = useState<string[]>([]);
  const [index, setIndex] = useState(0);
  const current = calls?.[index];

  const loadList = useCallback(
    () =>
      api<{ calls: CallSummary[]; left: number; modes: string[] }>("/api/manager/calls", { admin: true }).then(
        (d) => {
          setCalls(d.calls);
          setLeft(d.left);
          setModes(d.modes);
        },
        (err: Error) => toast.error(`Could not load the calls: ${err.message}`),
      ),
    [],
  );
  useEffect(() => void loadList(), [loadList]);

  const move = useCallback((step: number) => setIndex((i) => Math.min(Math.max(i + step, 0), (calls?.length ?? 1) - 1)), [calls]);

  if (calls === null) return <p className="text-muted-foreground">Loading calls…</p>;
  if (calls.length === 0) return <p className="text-muted-foreground">No calls yet. Make a call on /call, then come back.</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" onClick={() => move(-1)} disabled={index === 0} aria-label="Previous call (P)">
          <ChevronLeft />
        </Button>
        <span className="text-sm tabular-nums">
          Call {index + 1} of {calls.length}
        </span>
        <Button variant="outline" size="sm" onClick={() => move(1)} disabled={index === calls.length - 1} aria-label="Next call (N)">
          <ChevronRight />
        </Button>
        <Badge variant="secondary" data-testid="left">
          {left} left
        </Badge>
        <span className="ml-auto text-xs text-muted-foreground">Keys: N next · P previous · F fail · D defer</span>
      </div>
      {current && (
        <CallReview
          key={current.call_id}
          call={current}
          modes={modes}
          onMove={move}
          onSaved={async () => {
            await loadList();
            move(1);
          }}
        />
      )}
    </div>
  );
}

/** One call: its trace, audio and labels. Keyed by call id, so the next call starts with a clean form. */
function CallReview({ call, modes, onMove, onSaved }: { call: CallSummary; modes: string[]; onMove: (step: number) => void; onSaved: () => Promise<void> }) {
  const [trace, setTrace] = useState<Trace | null>(null);
  const [labels, setLabels] = useState<ReviewLabel[]>([]);
  const [audio, setAudio] = useState<string | null>(null);
  const [failing, setFailing] = useState(false);
  const [note, setNote] = useState("");
  const [turn, setTurn] = useState<number | null>(null);
  const [state, setState] = useState<string>("");
  const [tags, setTags] = useState<string[]>([]);
  const noteBox = useRef<HTMLTextAreaElement>(null);
  const { call_id: callId, audio: hasAudio } = call;

  useEffect(() => {
    let url: string | null = null;
    api<{ trace: Trace; labels: ReviewLabel[] }>(`/api/manager/calls/${callId}`, { admin: true }).then(
      (d) => {
        setTrace(d.trace);
        setLabels(d.labels);
      },
      (err: Error) => toast.error(`Could not load ${callId}: ${err.message}`),
    );
    if (hasAudio)
      fetch(`${BACKEND_URL}/api/manager/calls/${callId}/audio`, { headers: { Authorization: `Bearer ${adminToken.get()}` } })
        .then((r) => (r.ok ? r.blob() : null))
        .then((blob) => blob && setAudio((url = URL.createObjectURL(blob))));
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [callId, hasAudio]);

  const startFail = useCallback(() => {
    setFailing(true);
    setTimeout(() => noteBox.current?.focus());
  }, []);

  const save = useCallback(
    async (verdict: Verdict) => {
      if (verdict === "fail" && !note.trim()) return startFail();
      try {
        const body = { verdict, note: note.trim(), broke_turn: verdict === "fail" ? turn : null, broke_state: verdict === "fail" && state ? state : null, modes: verdict === "defer" ? [] : tags };
        const d = await api<{ labels: ReviewLabel[] }>(`/api/manager/calls/${callId}/label`, {
          admin: true,
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        setLabels(d.labels);
        toast.success(`${callId.slice(0, 8)}: ${verdict}`);
        await onSaved();
      } catch (err) {
        toast.error(`Could not save the label: ${(err as Error).message}`);
      }
    },
    [callId, note, turn, state, tags, onSaved, startFail],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (e.metaKey || e.ctrlKey || e.altKey || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      const key = e.key.toLowerCase();
      if (key === "n") onMove(1);
      else if (key === "p") onMove(-1);
      else if (key === "d") void save("defer");
      else if (key === "f") {
        e.preventDefault(); // the "f" is not typed into the note it focuses
        startFail();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onMove, save, startFail]);

  const last = labels.at(-1);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="font-mono text-sm">{callId}</CardTitle>
        <CardDescription>
          {[call.started_at?.slice(0, 16).replace("T", " "), call.runner, call.caller_type, call.language, call.customer ?? "not verified", `${call.duration_s} s`, call.outcome]
            .filter(Boolean)
            .join(" · ")}
          {" · "}caller: {call.verdict ? (call.verdict.solved ? "solved" : "not solved") : "no answer"}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Label this call">
          <Button size="sm" onClick={() => save("pass")}>
            Pass
          </Button>
          <Button size="sm" variant="destructive" onClick={() => (failing ? save("fail") : startFail())}>
            {failing ? "Save fail" : "Fail"}
          </Button>
          <Button size="sm" variant="outline" onClick={() => save("defer")}>
            Defer
          </Button>
          {last && <Badge variant={last.verdict === "fail" ? "destructive" : "secondary"}>labelled {last.verdict}</Badge>}
        </div>
        <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Failure modes in this call">
          <span className="mr-1 text-xs text-muted-foreground">Failure modes (any instance; rubrics in evals/rubrics/):</span>
          {modes.map((m) => (
            <Button
              key={m}
              size="sm"
              variant={tags.includes(m) ? "destructive" : "outline"}
              aria-pressed={tags.includes(m)}
              className="h-6 px-2 font-mono text-xs"
              onClick={() => setTags((t) => (t.includes(m) ? t.filter((x) => x !== m) : [...t, m]))}
            >
              {m}
            </Button>
          ))}
        </div>
        {failing && (
          <div className="space-y-2 rounded-lg border p-3">
            <p className="text-xs text-muted-foreground">Click the transcript line where the call broke, and pick the first state that broke.</p>
            <div className="flex flex-wrap items-center gap-2">
              <span>Broke at turn {turn ?? "–"}</span>
              <label className="flex items-center gap-1">
                State
                <select className="rounded border bg-background px-2 py-1" value={state} onChange={(e) => setState(e.target.value)} aria-label="State that broke">
                  <option value="">–</option>
                  {STATES.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
            </div>
          </div>
        )}
        <textarea
          ref={noteBox}
          className="min-h-16 w-full rounded-md border bg-background p-2"
          placeholder={failing ? "What went wrong (required for Fail)" : "Note (optional)"}
          aria-label="Review note"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />

        {audio && (
          <figure className="space-y-1">
            <audio controls src={audio} className="w-full" aria-label="Call audio" />
            <figcaption className="text-xs text-muted-foreground">Left ear: the caller · right ear: Sara</figcaption>
          </figure>
        )}

        {!trace ? <p className="text-muted-foreground">Loading the trace…</p> : <TraceView trace={trace} selected={turn} onSelect={failing ? setTurn : undefined} />}

        {labels.length > 0 && (
          <section aria-label="Label history">
            <h3 className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">Label history</h3>
            <ul className="space-y-1 text-xs">
              {labels.map((l) => (
                <li key={l.at}>
                  {l.at.slice(0, 16).replace("T", " ")} · <b>{l.verdict}</b>
                  {l.broke_turn != null && ` · turn ${l.broke_turn}`}
                  {l.broke_state && ` · ${l.broke_state}`}
                  {l.modes?.length ? ` · ${l.modes.join(", ")}` : ""}
                  {l.note && ` · ${l.note}`}
                </li>
              ))}
            </ul>
          </section>
        )}
      </CardContent>
    </Card>
  );
}

function TraceView({ trace, selected, onSelect }: { trace: Trace; selected: number | null; onSelect?: (turn: number) => void }) {
  const t = trace.totals;
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted-foreground">
        {t.lm_calls} LM calls · {t.tokens} tokens · ${t.cost_usd.toFixed(4)} · brain {t.brain_ms.map((ms) => `${(ms / 1000).toFixed(1)} s`).join(", ") || "not asked"}
        {trace.audio && ` · audio ${trace.audio.seconds} s`}
      </p>
      <section aria-label="Transcript" className="space-y-1">
        {trace.turns.map((line, i) => (
          <button
            key={i}
            type="button"
            disabled={!onSelect}
            onClick={() => onSelect?.(line.turn)}
            className={cn(
              "block w-full rounded px-2 py-1 text-left disabled:cursor-default",
              line.role === "customer" ? "bg-primary/10" : "bg-muted/50",
              selected === line.turn && "ring-2 ring-destructive",
            )}
          >
            <span className="mr-2 font-mono text-xs text-muted-foreground">
              {line.turn} {line.role === "customer" ? "caller" : "Sara"}
            </span>
            <bdi dir={textDir(line.text ?? "")}>
              <BidiText text={line.text ?? ""} />
            </bdi>
            {line.repeated && <Badge variant="outline" className="ml-2">repeated</Badge>}
          </button>
        ))}
      </section>

      {trace.flags.length > 0 && (
        <section aria-label="Flags" className="flex flex-wrap gap-1">
          {trace.flags.map((f, i) => (
            <Badge key={i} variant={f.hard ? "destructive" : "secondary"}>
              turn {String(f.turn)} · {String(f.kind)}
            </Badge>
          ))}
        </section>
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
  );
}
