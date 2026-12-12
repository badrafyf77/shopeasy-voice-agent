"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";

type Evaluator = {
  mode: string;
  n: number;
  corrected?: number | null;
  observed?: number;
  low?: number | null;
  high?: number | null;
  model: string | null;
  calibrated: boolean | null;
  threshold: number;
  alert: boolean;
};

type Monitoring = {
  calls: number;
  evaluators: Evaluator[];
  safety_alerts: { call_id: string; kind: string; at: string; reason: string | null }[];
  guardrails?: { name: string; action: string; passing: number; trips: number; pending: number; false_positives: number; rate: number | null; threshold: number }[];
  product: {
    resolved: number;
    handoffs: number;
    callback_tickets: number;
    repeat_calls: number;
    median_duration_s: number | null;
    median_first_reply_s: number | null;
    caller_verdicts: { yes: number; no: number };
  };
};

function percent(rate: number | null | undefined) {
  return rate == null ? "—" : new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 }).format(rate);
}

function duration(seconds: number | null) {
  return seconds == null ? "—" : `${seconds} s`;
}

export function MonitoringPanel() {
  const [limit, setLimit] = useState(100);
  const [data, setData] = useState<Monitoring | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const refresh = async () => {
      try {
        const snapshot = await api<Monitoring>(`/api/manager/monitoring?limit=${limit}`, {
          admin: true,
          signal: controller.signal,
        });
        setData(snapshot);
        setError("");
      } catch (err) {
        if (!controller.signal.aborted) setError((err as Error).message);
      }
    };
    void refresh();
    const timer = setInterval(refresh, 10000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [limit]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">Real-call monitoring</h2>
        <label className="flex items-center gap-2 text-sm">
          Window
          <select className="rounded-md border bg-background px-2 py-1" value={limit} onChange={(event) => setLimit(Number(event.target.value))}>
            {[25, 50, 100, 250].map((n) => <option key={n} value={n}>Last {n} calls</option>)}
          </select>
        </label>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">Could not load call monitoring. {error}</p>}
      {!data && !error && <p role="status" className="text-muted-foreground">Loading call scores…</p>}
      {data && <>
        <p className="text-sm text-muted-foreground">{data.calls} completed calls in this window</p>
        <dl className="grid grid-cols-2 gap-2 md:grid-cols-4">
          {([
            ["Recorded resolved", data.product.resolved], ["Handed off", data.product.handoffs],
            ["Callback tickets", data.product.callback_tickets], ["Repeat calls", data.product.repeat_calls],
            ["Median call length", duration(data.product.median_duration_s)],
            ["Median first reply", duration(data.product.median_first_reply_s)],
            ["Caller said solved", data.product.caller_verdicts.yes], ["Caller said unsolved", data.product.caller_verdicts.no],
          ] as const).map(([label, value]) => (
            <div key={label} className="rounded-md border p-3">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="text-lg font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        <Card>
          <CardHeader><CardTitle>Evaluator failure rates</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader><TableRow>
                <TableHead>Evaluator</TableHead><TableHead>Scored</TableHead><TableHead>Rate</TableHead>
                <TableHead>95% range</TableHead><TableHead>Threshold</TableHead><TableHead>Status</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {data.evaluators.map((row) => (
                  <TableRow key={row.mode}>
                    <TableCell>{row.mode.replaceAll("_", " ")}</TableCell>
                    <TableCell>{row.n} / {data.calls}</TableCell>
                    <TableCell>{percent(row.corrected ?? row.observed)}{row.calibrated === false && " observed"}</TableCell>
                    <TableCell>{row.calibrated === false || row.low == null || row.high == null ? "—" : `${percent(row.low)}–${percent(row.high)}`}</TableCell>
                    <TableCell>{percent(row.threshold)}</TableCell>
                    <TableCell>
                      {row.alert ? <Badge variant="destructive">Over threshold</Badge>
                        : row.n === 0 ? "Awaiting scores"
                          : row.calibrated === false ? "Uncalibrated" : "Within threshold"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Guardrail false positives</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader><TableRow>
                <TableHead>Guardrail</TableHead><TableHead>Passing calls</TableHead><TableHead>Trips awaiting review</TableHead>
                <TableHead>False-positive rate</TableHead><TableHead>Trip action</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {(data.guardrails ?? []).map((row) => <TableRow key={row.name}>
                  <TableCell>{row.name.replaceAll("_", " ")}</TableCell><TableCell>{row.passing}</TableCell>
                  <TableCell>{row.pending} / {row.trips}</TableCell>
                  <TableCell>{percent(row.rate)} {row.rate != null && row.rate >= row.threshold && <Badge variant="destructive">Over target</Badge>}</TableCell>
                  <TableCell>{row.action}</TableCell>
                </TableRow>)}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Recent safety alerts</CardTitle></CardHeader>
          <CardContent>
            {data.safety_alerts.length ? (
              <ul className="space-y-2 text-sm" aria-live="polite">
                {data.safety_alerts.map((event) => (
                  <li key={`${event.call_id}-${event.at}`}><Badge variant="destructive">{(event.reason ?? event.kind).replaceAll("_", " ")}</Badge>
                    {" "}<span className="font-mono">{event.call_id.slice(0, 8)}</span>{" · "}
                    <time dateTime={event.at}>{new Date(event.at).toLocaleString()}</time>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-muted-foreground">No recent safety alerts.</p>}
          </CardContent>
        </Card>
      </>}
    </div>
  );
}
