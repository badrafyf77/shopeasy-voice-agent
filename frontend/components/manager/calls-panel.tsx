"use client";

import { ArrowLeft, ChevronLeft, ChevronRight, CircleCheck, CircleDashed, CircleX, RefreshCw, ShieldAlert, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { CallRecord } from "@/components/manager/call-record";
import { language, LANGUAGE_CODES, length, NO_CALLS, outcome, problem, when } from "@/components/manager/words";
import { Button } from "@/components/ui/button";
import { api, type CallSummary } from "@/lib/api";
import { cn } from "@/lib/utils";

const REVIEW = {
  pass: { Icon: CircleCheck, ink: "text-emerald-600 dark:text-emerald-500", name: "Reviewed: good" },
  fail: { Icon: CircleX, ink: "text-destructive", name: "Reviewed: bad" },
  defer: { Icon: CircleDashed, ink: "text-muted-foreground", name: "Skipped" },
};

/** The calls behind one problem of the overview. */
export type Only = { mode: string; ids: string[] };

/** The list of calls on the left, the open call on the right (one at a time on a phone). Keys: N next, P previous. */
export function CallsPanel({ version, only, onAll, selected, onSelect }: { version: string; only: Only | null; onAll: () => void; selected: string | null; onSelect: (id: string | null) => void }) {
  const [loaded, setCalls] = useState<CallSummary[] | null>(null);
  const calls = loaded && only ? loaded.filter((c) => only.ids.includes(c.call_id)) : loaded;
  const [left, setLeft] = useState(0);
  const [modes, setModes] = useState<string[]>([]);
  const [filters, setFilters] = useState({ queue: "", language: "", length: "", failure_tag: "" });
  const list = useRef<HTMLUListElement>(null);
  const query = new URLSearchParams(Object.entries({ ...filters, version, limit: only ? "500" : "" }).filter(([, value]) => value)).toString();
  const change = (key: keyof typeof filters, value: string) => {
    setFilters((previous) => ({ ...previous, [key]: value }));
    onSelect(null);
  };

  const load = useCallback(
    (wanted: () => boolean = () => true) =>
      api<{ calls: CallSummary[]; left: number; modes: string[] }>(`/api/manager/calls${query ? `?${query}` : ""}`, { admin: true }).then(
        (d) => {
          if (!wanted()) return;
          setCalls(d.calls);
          setLeft(d.left);
          setModes(d.modes);
        },
        (err: Error) => {
          if (wanted()) toast.error(`Could not load the calls: ${err.message}`);
        },
      ),
    [query],
  );
  useEffect(() => {
    // a late answer is ignored, not cancelled: some browser extensions throw an error into the page on a cancel
    let active = true;
    void load(() => active);
    return () => {
      active = false;
    };
  }, [load]);

  const open = selected ?? calls?.[0]?.call_id ?? null;
  const position = calls?.findIndex((c) => c.call_id === open) ?? -1;
  const before = position > 0 ? calls![position - 1].call_id : null;
  const after = calls?.[position + 1]?.call_id ?? null;
  const go = useCallback((id: string | null) => id && onSelect(id), [onSelect]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || ["INPUT", "TEXTAREA", "SELECT"].includes((e.target as HTMLElement).tagName)) return;
      if (e.key.toLowerCase() === "n") go(after);
      if (e.key.toLowerCase() === "p") go(before);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, before, after]);
  useEffect(() => {
    // move the list only, never the page
    const box = list.current;
    const row = box?.querySelector<HTMLElement>("[aria-current=true]");
    if (!box || !row) return;
    if (row.offsetTop < box.scrollTop) box.scrollTop = row.offsetTop;
    else if (row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = row.offsetTop + row.offsetHeight - box.clientHeight;
  }, [open]);

  if (calls === null) return <p className="text-muted-foreground">Loading calls…</p>;

  return (
    <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
      <div className={cn("space-y-3 rounded-xl bg-card p-3 ring-1 ring-foreground/10 lg:sticky lg:top-4", selected && "max-lg:hidden")}>
        {only ? (
          <div className="space-y-2 rounded-lg bg-accent p-3">
            <p className="text-sm">
              Only calls with this problem: <b className="block font-medium">{problem(only.mode)}</b>
            </p>
            <Button size="sm" variant="outline" className="w-full" onClick={onAll}>
              <X /> Show all calls
            </Button>
          </div>
        ) : (
          <>
            <div className="flex gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Which calls">
              {(
                [
                  ["", "All calls"],
                  ["true", "To review today"],
                ] as const
              ).map(([value, name]) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={filters.queue === value}
                  onClick={() => change("queue", value)}
                  className={cn("flex-1 rounded-md px-2 py-1.5 text-sm font-medium text-muted-foreground", filters.queue === value && "bg-background text-foreground shadow-sm")}
                >
                  {name}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Filter label="Language" value={filters.language} onChange={(v) => change("language", v)} options={LANGUAGE_CODES.map((c) => [c, language(c)])} all="Any language" />
              <Filter label="Length" value={filters.length} onChange={(v) => change("length", v)} options={[["short", "Under 1 min"], ["medium", "1 to 3 min"], ["long", "Over 3 min"]]} all="Any length" />
              <div className="col-span-2">
                <Filter label="Problem" value={filters.failure_tag} onChange={(v) => change("failure_tag", v)} options={modes.map((m) => [m, problem(m)])} all="Any problem or none" />
              </div>
            </div>
          </>
        )}
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span data-testid="left">
            {calls.length} {calls.length === 1 ? "call" : "calls"} · {only ? calls.filter((c) => !c.label).length : left} not reviewed
          </span>
          <Button size="xs" variant="ghost" onClick={() => void load()}>
            <RefreshCw /> Refresh
          </Button>
        </div>
        {calls.length === 0 && <p className="py-8 text-center text-muted-foreground">{version && !only && !Object.values(filters).some(Boolean) ? NO_CALLS : "No calls match."}</p>}
        <ul ref={list} className="relative -mx-1 max-h-[calc(100vh-24rem)] min-h-60 space-y-0.5 overflow-y-auto px-1" aria-label="Calls">
          {calls.map((c) => (
            <CallRow key={c.call_id} call={c} open={c.call_id === open} onOpen={() => onSelect(c.call_id)} />
          ))}
        </ul>
      </div>

      <div className={cn("min-w-0 space-y-3", !selected && "max-lg:hidden")}>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" className="lg:hidden" onClick={() => onSelect(null)}>
            <ArrowLeft /> {only ? "Back to the list" : "All calls"}
          </Button>
          {position >= 0 && (
            <>
              <Button variant="outline" size="icon-sm" onClick={() => go(before)} disabled={!before} aria-label="Previous call (P)">
                <ChevronLeft />
              </Button>
              <span className="text-sm text-muted-foreground tabular-nums">
                Call {position + 1} of {calls.length}
              </span>
              <Button variant="outline" size="icon-sm" onClick={() => go(after)} disabled={!after} aria-label="Next call (N)">
                <ChevronRight />
              </Button>
            </>
          )}
          <span className="ml-auto hidden text-xs text-muted-foreground lg:block">Keys: N next · P previous · F bad · D skip</span>
        </div>
        {open && (
          <CallRecord
            key={open}
            callId={open}
            modes={modes}
            onSaved={() => {
              go(after ?? open);
              void load();
            }}
          />
        )}
      </div>
    </div>
  );
}

function Filter({ label, value, onChange, options, all }: { label: string; value: string; onChange: (value: string) => void; options: (readonly [string, string])[]; all: string }) {
  return (
    <select aria-label={label} className={cn("h-8 w-full truncate rounded-lg border bg-background px-2 text-sm", !value && "text-muted-foreground")} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{all}</option>
      {options.map(([code, name]) => (
        <option key={code} value={code}>
          {name}
        </option>
      ))}
    </select>
  );
}

function CallRow({ call, open, onOpen }: { call: CallSummary; open: boolean; onOpen: () => void }) {
  const review = call.label && REVIEW[call.label.verdict];
  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        aria-current={open}
        className={cn("w-full rounded-lg px-3 py-2.5 text-left outline-none hover:bg-muted/70 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset", open && "bg-accent hover:bg-accent")}
      >
        <span className="flex items-center gap-2">
          <span className="font-medium">{call.started_at ? when(call.started_at) : "No date"}</span>
          <span className="text-xs text-muted-foreground">{length(call.duration_s)}</span>
          <span className="ml-auto flex items-center gap-1.5">
            {call.safety && <ShieldAlert className="size-4 text-destructive" aria-label="Safety alert" />}
            {review && <review.Icon className={cn("size-4", review.ink)} aria-label={review.name} />}
          </span>
        </span>
        <span dir={textDir(call.preview)} className={cn("mt-0.5 block truncate text-start", !call.preview && "text-muted-foreground italic")}>
          {call.preview ? <BidiText text={call.preview} /> : "The caller said nothing"}
        </span>
        <span className="flex justify-between gap-2 text-xs text-muted-foreground">
          <span>{[call.language && language(call.language), outcome(call.outcome), call.version && `Version ${call.version}`].filter(Boolean).join(" · ")}</span>
          {call.judge_fail != null && (
            <span className={cn("shrink-0 font-medium", call.judge_fail ? "text-destructive" : "text-emerald-600 dark:text-emerald-500")}>{call.judge_fail ? "Went badly" : "Went well"}</span>
          )}
        </span>
      </button>
    </li>
  );
}
