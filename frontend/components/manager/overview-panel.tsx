"use client";

import { ArrowRight, ChevronRight, CircleCheck, CircleMinus, CircleX, ShieldAlert, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { BidiText, textDir } from "@/components/bidi-text";
import { alertText, day, length, NO_CALLS, problem, when } from "@/components/manager/words";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

type Check = { mode: string; n: number; flags?: number; threshold: number; call_ids: string[]; calibrated: boolean | null; alert: boolean };
type Day = { day: string; calls: number; handoffs: number };
type Monitoring = {
  calls: number;
  days: Day[];
  evaluators: Check[];
  safety_alerts: { call_id: string; kind: string; at: string; reason: string | null; quote: string | null; kept: boolean }[];
  product: {
    handoffs: number;
    median_duration_s: number | null;
    median_reply_s: number | null;
    replies: number;
    reply_calls: number;
  };
};

const share = (part: number, whole: number) => `${whole ? Math.round((part / whole) * 100) : 0}%`;

export function OverviewPanel({ refunds, tickets, version, onTab, onCall, onProblem }: { refunds: number; tickets: number; version: string; onTab: (tab: string) => void; onCall: (id: string) => void; onProblem: (mode: string, ids: string[]) => void }) {
  const [limit, setLimit] = useState(100);
  const [data, setData] = useState<Monitoring | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const snapshot = await api<Monitoring>(`/api/manager/monitoring?limit=${limit}&version=${version}`, { admin: true });
        if (!active) return;
        setData(snapshot);
        setError("");
      } catch (err) {
        if (active) setError((err as Error).message);
      }
    };
    void refresh();
    const timer = setInterval(refresh, 10000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [limit, version]);

  return (
    <div className="space-y-6">
      <section aria-label="Needs you now" className="grid gap-3 sm:grid-cols-2">
        <Todo count={refunds} one="refund waits for your decision" many="refunds wait for your decision" none="No refund is waiting" onOpen={() => onTab("refunds")} />
        <Todo count={tickets} one="customer waits for a call back" many="customers wait for a call back" none="Nobody is waiting for a call back" onOpen={() => onTab("callbacks")} />
      </section>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">How calls are going</h2>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          Show
          <select className="h-8 rounded-lg border bg-card px-2 text-foreground" value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
            {[25, 50, 100, 250].map((n) => (
              <option key={n} value={n}>
                Last {n} calls
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">Could not load the numbers. {error}</p>}
      {!data && !error && <p role="status" className="text-muted-foreground">Loading…</p>}
      {data && (data.calls === 0 ? <p className="text-muted-foreground">{version ? NO_CALLS : "No calls yet. The numbers appear after the first one."}</p> : <Numbers data={data} onProblem={onProblem} />)}
      {data && <Alerts alerts={data.safety_alerts} onCall={onCall} />}
    </div>
  );
}

function Todo({ count, one, many, none, onOpen }: { count: number; one: string; many: string; none: string; onOpen: () => void }) {
  if (count === 0)
    return (
      <div className="flex items-center gap-3 rounded-xl border border-dashed p-4 text-sm text-muted-foreground">
        <CircleCheck className="size-5 shrink-0 text-primary" aria-hidden /> {none}
      </div>
    );
  return (
    <button type="button" onClick={onOpen} className="flex items-center gap-4 rounded-xl border border-primary/30 bg-primary/5 p-4 text-left transition-colors hover:bg-primary/10 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
      <span className="text-3xl font-semibold">{count}</span>
      <span className="flex-1 text-sm font-medium">{count === 1 ? one : many}</span>
      <ArrowRight className="size-4 text-primary" aria-hidden />
    </button>
  );
}

function Numbers({ data, onProblem }: { data: Monitoring; onProblem: (mode: string, ids: string[]) => void }) {
  const { handoffs, median_duration_s: call, median_reply_s: reply, replies, reply_calls: heard } = data.product;
  const success = data.evaluators.find((c) => c.mode === "session_success");
  const first = data.days[0]?.day;
  const last = data.days.at(-1)?.day;
  return (
    <>
      <div className="grid gap-4 lg:grid-cols-2">
        <Verdict check={success} total={data.calls} onProblem={onProblem} />
        <Card>
          <CardHeader>
            <CardTitle>Calls per day</CardTitle>
            <CardDescription>{first === last ? first && day(first) : `${day(first!)} to ${day(last!)}`}</CardDescription>
          </CardHeader>
          <CardContent>
            <DayBars days={data.days} />
          </CardContent>
        </Card>
      </div>
      <dl className="grid gap-3 sm:grid-cols-3">
        <Tile label="Calls" value={data.calls} note={call == null ? "" : `Usually ${length(call)} long`} />
        <Tile label="Sent to a person" value={share(handoffs, data.calls)} note={`${handoffs} of ${data.calls} calls`} />
        <Tile label="How fast Sara replies" value={reply == null ? "–" : `${reply} s`} note={reply == null ? "Needs spoken calls" : `Usual wait after the caller stops. ${replies} ${replies === 1 ? "reply" : "replies"} in ${heard} ${heard === 1 ? "call" : "calls"}`} />
      </dl>
      <Checks checks={data.evaluators.filter((c) => c !== success)} onProblem={onProblem} />
    </>
  );
}

function Tile({ label, value, note }: { label: string; value: string | number; note: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-xl bg-card p-4 ring-1 ring-foreground/10">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-auto">
        <span className="block text-3xl font-semibold">{value}</span>
        <span className="text-xs text-muted-foreground">{note}</span>
      </dd>
    </div>
  );
}

/** One column per day: calls Sara kept, and calls sent to a person on top. Every total is written on its column. */
function DayBars({ days }: { days: Day[] }) {
  const most = Math.max(...days.map((d) => d.calls), 1);
  return (
    <>
      <ul className="flex h-44 items-stretch border-b" aria-label="Calls per day">
        {days.map((d) => (
          <li
            key={d.day}
            tabIndex={0}
            aria-label={`${day(d.day)}: ${d.calls} calls, ${d.handoffs} sent to a person`}
            className="group relative flex flex-1 flex-col items-center justify-end rounded-t-md outline-none hover:bg-muted/60 focus-visible:bg-muted"
          >
            <span className="mb-1 text-xs tabular-nums">{d.calls || ""}</span>
            {d.calls > 0 && (
              <span className="flex w-5 flex-col gap-0.5 overflow-hidden rounded-t" style={{ height: `${(d.calls / most) * 82}%` }}>
                {d.handoffs > 0 && <span className="bg-chart-2" style={{ flex: d.handoffs }} />}
                {d.calls > d.handoffs && <span className="bg-chart-1" style={{ flex: d.calls - d.handoffs }} />}
              </span>
            )}
            <span className="pointer-events-none absolute top-0 z-10 hidden rounded-lg border bg-popover px-2.5 py-1.5 text-xs whitespace-nowrap shadow-md group-hover:block group-focus-visible:block" aria-hidden>
              <b className="block">{day(d.day)}</b>
              {d.calls - d.handoffs} stayed with Sara
              <br />
              {d.handoffs} sent to a person
            </span>
          </li>
        ))}
      </ul>
      <div className="flex" aria-hidden>
        {days.map((d, i) => (
          <span key={d.day} className="flex-1 pt-1 text-center text-xs whitespace-nowrap text-muted-foreground">
            {days.length <= 7 || (days.length - 1 - i) % 2 === 0 ? day(d.day) : ""}
          </span>
        ))}
      </div>
      <div className="mt-3 flex gap-4 text-xs text-muted-foreground">
        <Key className="bg-chart-1">Stayed with Sara</Key>
        <Key className="bg-chart-2">Sent to a person</Key>
      </div>
    </>
  );
}

function Key({ className, children }: { className: string; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={cn("size-2.5 rounded-sm", className)} aria-hidden />
      {children}
    </span>
  );
}

/** The automatic review of every finished call, against the project's own target (evals/golden/thresholds.yaml). */
function Verdict({ check, total, onProblem }: { check?: Check; total: number; onProblem: (mode: string, ids: string[]) => void }) {
  const checked = check?.n ?? 0;
  const bad = check?.flags ?? 0;
  const good = checked - bad;
  const target = Math.round((1 - (check?.threshold ?? 0)) * 10);
  const openBad = () => check && onProblem(check.mode, check.call_ids);
  const state = checked < 10 ? "early" : good * 10 < target * checked ? "poor" : bad > 0 ? "mostly" : "well";
  const { Icon, ink, answer } = {
    early: { Icon: CircleMinus, ink: "text-muted-foreground", answer: "Too early to tell" },
    poor: { Icon: TriangleAlert, ink: "text-destructive", answer: "Not yet, Sara needs work" },
    mostly: { Icon: CircleCheck, ink: "text-amber-600 dark:text-amber-500", answer: "Mostly, but " },
    well: { Icon: CircleCheck, ink: "text-emerald-600 dark:text-emerald-500", answer: "Yes, Sara is doing well" },
  }[state];
  const parts = [
    { name: "Went well", n: good, fill: "bg-emerald-600", Icon: CircleCheck, ink: "text-emerald-600 dark:text-emerald-500" },
    { name: "Went badly", n: bad, fill: "bg-destructive", Icon: CircleX, ink: "text-destructive" },
    { name: "Not checked yet", n: total - checked, fill: "bg-muted-foreground/30", Icon: CircleMinus, ink: "text-muted-foreground" },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>Is Sara doing well?</CardTitle>
        <CardDescription>A call goes well when the caller gets what they needed.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <p className="flex items-center gap-2 text-2xl font-semibold">
            <Icon className={cn("size-6 shrink-0", ink)} aria-hidden />
            <span>
              {answer}
              {state === "mostly" && (
                <button type="button" onClick={openBad} className="rounded text-left underline decoration-2 underline-offset-4 outline-none hover:text-primary focus-visible:ring-3 focus-visible:ring-ring/50">
                  {bad} {bad === 1 ? "call" : "calls"} went badly
                </button>
              )}
            </span>
          </p>
          <p className="mt-1 text-sm text-muted-foreground">
            {checked === 0 ? "No call has been checked yet." : `${good} of ${checked} checked calls went well (${share(good, checked)}). The goal is at least ${target} out of 10.`}
          </p>
        </div>
        <div className="flex h-7 gap-0.5" aria-hidden>
          {parts.map((p) => p.n > 0 && <span key={p.name} title={`${p.name}: ${p.n}`} className={cn("rounded", p.fill)} style={{ flex: p.n }} />)}
        </div>
        <ul className="divide-y">
          {parts.map(({ name, n, Icon, ink }) => {
            const cells = (
              <>
                <Icon className={cn("size-4", ink)} aria-hidden />
                <span className="flex-1">{name}</span>
                <span className="font-medium tabular-nums">{n}</span>
              </>
            );
            return (
              <li key={name} className="text-sm">
                {name === "Went badly" && bad > 0 ? (
                  <button type="button" onClick={openBad} className="group flex w-full items-center gap-2 rounded-lg py-2 text-left outline-none hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50">
                    {cells}
                    <span className="flex items-center text-primary">
                      See them <ChevronRight className="size-4" aria-hidden />
                    </span>
                  </button>
                ) : (
                  <div className="flex items-center gap-2 py-2">{cells}</div>
                )}
              </li>
            );
          })}
        </ul>
        <p className="text-xs text-muted-foreground">
          An AI reviewer reads each call after it ends. It can miss problems, so listen to a few calls yourself.
          {check?.calibrated === false && " Its accuracy has not been tested since its last change."}
        </p>
      </CardContent>
    </Card>
  );
}

function Checks({ checks, onProblem }: { checks: Check[]; onProblem: (mode: string, ids: string[]) => void }) {
  const done = checks.filter((c) => c.n > 0).sort((a, b) => (b.flags ?? 0) / b.n - (a.flags ?? 0) / a.n);
  const pending = checks.filter((c) => c.n === 0);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Common problems</CardTitle>
        <CardDescription>Every call is checked automatically after it ends. Click a problem to see its calls.</CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="divide-y">
          {done.map((c) => {
            const flags = c.flags ?? 0;
            const bad = c.alert && flags > 0;
            const row = "grid w-full items-center gap-x-4 gap-y-1.5 py-3 text-left sm:grid-cols-[1.3fr_1fr_7rem_8.5rem_1rem]";
            const cells = (
              <>
                <span className="font-medium">{problem(c.mode)}</span>
                <span className={cn("h-2 overflow-hidden rounded-full", bad ? "bg-destructive/15" : "bg-primary/15")} aria-hidden>
                  <span className={cn("block h-full rounded-full", bad ? "bg-destructive" : "bg-primary")} style={{ width: `${(flags / c.n) * 100}%` }} />
                </span>
                <span className="text-muted-foreground tabular-nums">
                  {flags} of {c.n} calls
                </span>
                <span className="flex items-center gap-1.5 font-medium">
                  {bad ? <TriangleAlert className="size-4 text-destructive" aria-hidden /> : <CircleCheck className="size-4 text-emerald-600 dark:text-emerald-500" aria-hidden />}
                  {bad ? "Needs attention" : flags === 0 ? "Not seen" : c.calibrated === false ? "Not verified" : "OK"}
                </span>
              </>
            );
            return (
              <li key={c.mode}>
                {flags > 0 ? (
                  <button type="button" onClick={() => onProblem(c.mode, c.call_ids)} className={cn(row, "group relative rounded-lg outline-none hover:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50")}>
                    {cells}
                    <ChevronRight className="size-4 text-muted-foreground group-hover:text-foreground max-sm:absolute max-sm:top-3.5 max-sm:right-1" aria-hidden />
                  </button>
                ) : (
                  <div className={row}>{cells}</div>
                )}
              </li>
            );
          })}
        </ul>
        {pending.length > 0 && (
          <p className="mt-3 rounded-lg bg-muted/60 p-3 text-xs text-muted-foreground">Not checked on these calls: {pending.map((c) => problem(c.mode)).join(" · ")}.</p>
        )}
      </CardContent>
    </Card>
  );
}

function Alerts({ alerts, onCall }: { alerts: Monitoring["safety_alerts"]; onCall: (id: string) => void }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Safety alerts</CardTitle>
        <CardDescription>Attacks and private data in calls with any version of Sara, newest first.</CardDescription>
      </CardHeader>
      <CardContent>
        {alerts.length === 0 && <p className="text-muted-foreground">No safety alerts.</p>}
        <ul className="divide-y">
          {alerts.map((a, i) => (
            <li key={`${a.call_id}-${a.at}-${i}`} className="flex items-start gap-3 py-3">
              <ShieldAlert className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
              <div className="min-w-0 flex-1 space-y-1">
                <p className="font-medium">{alertText(a.kind, a.reason)}</p>
                {a.quote && (
                  <p dir={textDir(a.quote)} className="w-fit rounded-lg bg-muted/60 px-3 py-1.5 text-start">
                    <BidiText text={a.quote} />
                  </p>
                )}
                <time dateTime={a.at} className="text-xs text-muted-foreground">
                  {when(a.at)}
                </time>
              </div>
              {a.kept ? (
                <Button size="sm" variant="outline" onClick={() => onCall(a.call_id)}>
                  Open the call
                </Button>
              ) : (
                <span className="text-xs text-muted-foreground">Call no longer kept</span>
              )}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
