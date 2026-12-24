"use client";

import { Check, LogOut, RefreshCw, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { DarijaPanel } from "@/components/manager/darija-panel";
import { MonitoringPanel } from "@/components/manager/monitoring-panel";
import { ReviewPanel } from "@/components/manager/review-panel";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { adminToken, api, ApiError, type EvalRun, type Refund, type SecurityEvent, type Ticket } from "@/lib/api";

type Data = { refunds: Refund[]; tickets: Ticket[]; events: SecurityEvent[]; evals: { brain: EvalRun[]; live: EvalRun[] } };

async function fetchAll(): Promise<Data> {
  const [r, t, s, e] = await Promise.all([
    api<{ refunds: Refund[] }>("/api/manager/refunds", { admin: true }),
    api<{ tickets: Ticket[] }>("/api/manager/tickets", { admin: true }),
    api<{ events: SecurityEvent[] }>("/api/manager/security-events?limit=50", { admin: true }),
    api<Data["evals"]>("/api/manager/evals", { admin: true }),
  ]);
  return { refunds: r.refunds, tickets: t.tickets, events: s.events, evals: e };
}

export function ManagerScreen() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [data, setData] = useState<Data | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(
    () =>
      fetchAll().then(
        (d) => {
          setData(d);
          setAuthed(true);
        },
        (err: Error) => {
          if (err instanceof ApiError && err.status === 401) {
            adminToken.clear();
            setAuthed(false);
          } else toast.error(`Could not load the manager data: ${err.message}`);
        },
      ),
    [],
  );

  useEffect(() => {
    void load(); // without a token this is a 401, which shows the login
  }, [load]);

  const decide = async (refund: Refund, approve: boolean) => {
    setBusy(refund.refund_id);
    try {
      const { refund: done } = await api<{ refund: Refund }>(`/api/manager/refunds/${refund.refund_id}/decision`, {
        admin: true,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approve }),
      });
      toast.success(`${refund.refund_id}: ${done.status.replaceAll("_", " ")}`);
      await load();
    } catch (err) {
      toast.error(`${refund.refund_id}: ${(err as Error).message}`);
      await load();
    } finally {
      setBusy(null);
    }
  };

  const closeTicket = async (id: string) => {
    setBusy(id);
    try {
      await api(`/api/manager/tickets/${id}/close`, { admin: true, method: "POST" });
      toast.success(`${id}: closed`);
      await load();
    } catch (err) {
      toast.error(`${id}: ${(err as Error).message}`);
    } finally {
      setBusy(null);
    }
  };

  if (authed === null) return <p className="text-muted-foreground">Loading…</p>;
  if (!authed) return <Login onLogin={load} />;
  if (!data) return null;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <h1 className="text-xl font-semibold">Manager desk</h1>
        <Button variant="ghost" size="sm" className="ml-auto" onClick={load}>
          <RefreshCw /> Refresh
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => {
            adminToken.clear();
            setAuthed(false);
          }}
        >
          <LogOut /> Log out
        </Button>
      </div>
      <Tabs defaultValue="approvals">
        <TabsList>
          <TabsTrigger value="approvals">
            Approvals <Badge variant="secondary">{data.refunds.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="tickets">
            Tickets <Badge variant="secondary">{data.tickets.length}</Badge>
          </TabsTrigger>
          <TabsTrigger value="security">Security events</TabsTrigger>
          <TabsTrigger value="evals">Eval scores</TabsTrigger>
          <TabsTrigger value="monitoring">Call monitoring</TabsTrigger>
          <TabsTrigger value="review">Review calls</TabsTrigger>
          <TabsTrigger value="darija">Darija labels</TabsTrigger>
        </TabsList>

        <TabsContent value="review">
          <ReviewPanel />
        </TabsContent>

        <TabsContent value="monitoring">
          <MonitoringPanel />
        </TabsContent>

        <TabsContent value="darija">
          <DarijaPanel />
        </TabsContent>

        <TabsContent value="approvals">
          <Panel title="Refunds waiting for approval" description="Every refund needs a person. Approving pays it (fake payment) and tells the customer; rejecting tells them too.">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Refund</TableHead>
                  <TableHead>Order</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead>Method</TableHead>
                  <TableHead>Reason</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.refunds.length === 0 && <Empty cols={7} text="Nothing waiting." />}
                {data.refunds.map((r) => (
                  <TableRow key={r.refund_id}>
                    <TableCell className="font-mono text-xs">{r.refund_id}</TableCell>
                    <TableCell className="font-mono text-xs">{r.order_id}</TableCell>
                    <TableCell>{r.customer_id}</TableCell>
                    <TableCell className="text-right tabular-nums">{r.amount_dh} DH</TableCell>
                    <TableCell>
                      {r.method.replaceAll("_", " ")}
                      {r.account && <span className="block font-mono text-xs text-muted-foreground">{r.account}</span>}
                    </TableCell>
                    <TableCell className="max-w-64 whitespace-normal">
                      {r.reason}
                      {r.status === "approved" && <Badge variant="outline">approved, not paid yet</Badge>}
                    </TableCell>
                    <TableCell className="space-x-1 text-right whitespace-nowrap">
                      <Button size="sm" disabled={busy !== null} onClick={() => decide(r, true)}>
                        <Check /> {r.status === "approved" ? "Pay now" : "Approve"}
                      </Button>
                      {r.status !== "approved" && (
                        <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => decide(r, false)}>
                          <X /> Reject
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        </TabsContent>

        <TabsContent value="tickets">
          <Panel title="Handoff tickets" description="Callers who need a person. The promise: a call back within 24 hours, business days 9:00–18:00.">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Ticket</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Customer</TableHead>
                  <TableHead>Reason</TableHead>
                  <TableHead>Staff note</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.tickets.length === 0 && <Empty cols={6} text="No open tickets." />}
                {data.tickets.map((t) => (
                  <TableRow key={t.ticket_id}>
                    <TableCell className="font-mono text-xs">{t.ticket_id}</TableCell>
                    <TableCell className="text-xs whitespace-nowrap">{t.created_at.slice(0, 16).replace("T", " ")}</TableCell>
                    <TableCell>{t.customer_id ?? <span className="text-muted-foreground">not verified</span>}</TableCell>
                    <TableCell>
                      <Badge variant="outline">{t.reason_code.replaceAll("_", " ")}</Badge>
                    </TableCell>
                    <TableCell className="max-w-xl whitespace-pre-line">{t.summary}</TableCell>
                    <TableCell className="text-right">
                      <Button size="sm" variant="outline" disabled={busy !== null} onClick={() => closeTicket(t.ticket_id)}>
                        <Check /> Called back
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        </TabsContent>

        <TabsContent value="security">
          <Panel title="Security events" description="Every guardrail trigger, newest first (PII masked, kept 30 days).">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>When</TableHead>
                  <TableHead>Call</TableHead>
                  <TableHead>Kind</TableHead>
                  <TableHead>Details</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.events.length === 0 && <Empty cols={4} text="No events." />}
                {data.events.map((e, i) => (
                  <TableRow key={`${e.at}-${i}`}>
                    <TableCell className="text-xs whitespace-nowrap">{e.at.slice(0, 19).replace("T", " ")}</TableCell>
                    <TableCell className="font-mono text-xs">{e.call_id.slice(0, 8)}</TableCell>
                    <TableCell>
                      <Badge variant={e.kind === "injection" ? "destructive" : "secondary"}>{e.kind.replaceAll("_", " ")}</Badge>
                    </TableCell>
                    <TableCell className="max-w-xl font-mono text-xs whitespace-normal break-all">{JSON.stringify(e.data)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Panel>
        </TabsContent>

        <TabsContent value="evals" className="space-y-4">
          <EvalTable title="Brain (L1)" description="DSPy brain runs on the labelled turns." runs={data.evals.brain} />
          <EvalTable title="Sara on Gemini Live (L2)" description="Scripted calls with the shop mocked; judges score each turn." runs={data.evals.live} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function Login({ onLogin }: { onLogin: () => Promise<void> }) {
  const [token, setToken] = useState("");
  return (
    <Card className="mx-auto mt-16 max-w-md">
      <CardHeader>
        <CardTitle>Manager login</CardTitle>
        <CardDescription>Enter the admin token (SHOPEASY_ADMIN_TOKEN). It stays in this tab only.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            adminToken.set(token.trim());
            void onLogin();
          }}
        >
          <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} aria-label="Admin token" autoComplete="off" />
          <Button type="submit" disabled={!token.trim()}>
            Log in
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function Panel({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function Empty({ cols, text }: { cols: number; text: string }) {
  return (
    <TableRow>
      <TableCell colSpan={cols} className="text-center text-muted-foreground">
        {text}
      </TableCell>
    </TableRow>
  );
}

function EvalTable({ title, description, runs }: { title: string; description: string; runs: EvalRun[] }) {
  return (
    <Panel title={title} description={description}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Run</TableHead>
            <TableHead>Model</TableHead>
            <TableHead>Splits</TableHead>
            <TableHead className="text-right">Turns</TableHead>
            <TableHead className="text-right">Score</TableHead>
            <TableHead className="text-right">Hard fails</TableHead>
            <TableHead className="text-right">p50 / p95</TableHead>
            <TableHead className="text-right">Cost</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {runs.length === 0 && <Empty cols={8} text="No runs found." />}
          {runs.map((r) => (
            <TableRow key={r.run}>
              <TableCell className="font-mono text-xs">{r.run}</TableCell>
              <TableCell className="text-xs">{r.model}</TableCell>
              <TableCell className="max-w-48 truncate text-xs" title={r.splits}>
                {r.splits}
              </TableCell>
              <TableCell className="text-right tabular-nums">{r.n}</TableCell>
              <TableCell className="text-right font-medium tabular-nums">{r.score.toFixed(3)}</TableCell>
              <TableCell className="text-right tabular-nums">
                <span className={r.hard_fails ? "text-destructive" : undefined}>{r.hard_fails}</span>
              </TableCell>
              <TableCell className="text-right text-xs tabular-nums">
                {r.p50_s ?? "–"} s / {r.p95_s ?? "–"} s
              </TableCell>
              <TableCell className="text-right text-xs tabular-nums">{r.cost == null ? "–" : `$${r.cost.toFixed(3)}`}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}
