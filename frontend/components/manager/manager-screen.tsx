"use client";

import { LogOut, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { CallsPanel, type Only } from "@/components/manager/calls-panel";
import { OverviewPanel } from "@/components/manager/overview-panel";
import { CallbacksPanel, RefundsPanel } from "@/components/manager/work-panels";
import { day } from "@/components/manager/words";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { adminToken, api, ApiError, type Refund, type Ticket } from "@/lib/api";

type Version = { id: string; number: number; latest: boolean; since: string | null; calls: number };
type Data = { refunds: Refund[]; tickets: Ticket[]; versions: Version[] };

async function fetchAll(): Promise<Data> {
  const [r, t, v] = await Promise.all([
    api<{ refunds: Refund[] }>("/api/manager/refunds", { admin: true }),
    api<{ tickets: Ticket[] }>("/api/manager/tickets", { admin: true }),
    api<{ versions: Version[] }>("/api/manager/versions", { admin: true }),
  ]);
  return { refunds: r.refunds, tickets: t.tickets, versions: v.versions };
}

export function ManagerScreen() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [data, setData] = useState<Data | null>(null);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState("overview");
  const [callId, setCallId] = useState<string | null>(null);
  const [only, setOnly] = useState<Only | null>(null); // the calls behind one problem of the overview
  const [version, setVersion] = useState("latest"); // one choice for the overview and the calls

  const load = useCallback(
    () =>
      fetchAll().then(
        (d) => {
          if (!adminToken.get()) return; // logged out while this was loading
          setData(d);
          setAuthed(true);
        },
        (err: Error) => {
          if (err instanceof ApiError && err.status === 401) {
            if (adminToken.get()) toast.error("Wrong password. Please try again.");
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
    setBusy(true);
    try {
      const { refund: done } = await api<{ refund: Refund }>(`/api/manager/refunds/${refund.refund_id}/decision`, {
        admin: true,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approve }),
      });
      toast.success(`${refund.refund_id}: ${done.status.replaceAll("_", " ")}`);
    } catch (err) {
      toast.error(`${refund.refund_id}: ${(err as Error).message}`);
    } finally {
      await load();
      setBusy(false);
    }
  };

  const closeTicket = async (id: string) => {
    setBusy(true);
    try {
      await api(`/api/manager/tickets/${id}/close`, { admin: true, method: "POST" });
      toast.success(`${id}: closed`);
      await load();
    } catch (err) {
      toast.error(`${id}: ${(err as Error).message}`);
    } finally {
      setBusy(false);
    }
  };

  const openCall = (id: string) => {
    setOnly(null);
    setCallId(id);
    setTab("calls");
  };

  const openProblem = (mode: string, ids: string[]) => {
    setOnly({ mode, ids });
    setCallId(null);
    setTab("calls");
  };

  if (authed === null) return <p className="text-muted-foreground">Loading…</p>;
  if (!authed) return <Login onLogin={load} />;
  if (!data) return null;

  return (
    <Tabs
      value={tab}
      onValueChange={(next) => {
        setOnly(null);
        setTab(next);
      }}
      className="gap-6"
    >
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <h1 className="text-xl font-semibold">Manager desk</h1>
        <TabsList className="order-last w-full justify-start overflow-x-auto group-data-horizontal/tabs:h-10 sm:order-none sm:w-fit">
          {(
            [
              ["overview", "Overview", 0],
              ["refunds", "Refunds", data.refunds.length],
              ["callbacks", "Callbacks", data.tickets.length],
              ["calls", "Calls", 0],
            ] as const
          ).map(([value, name, count]) => (
            <TabsTrigger key={value} value={value} className="px-2 sm:px-3">
              {name} {count > 0 && <Badge>{count}</Badge>}
            </TabsTrigger>
          ))}
        </TabsList>
        {(tab === "overview" || tab === "calls") && (
          <VersionFilter
            versions={data.versions}
            value={version}
            onChange={(v) => {
              setVersion(v);
              setOnly(null);
              setCallId(null);
            }}
          />
        )}
        <div className="ml-auto flex">
          {tab !== "calls" && (
            <Button variant="ghost" size="sm" onClick={load}>
              <RefreshCw /> Refresh
            </Button>
          )}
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
      </div>

      <TabsContent value="overview">
        <OverviewPanel refunds={data.refunds.length} tickets={data.tickets.length} version={version} onTab={setTab} onCall={openCall} onProblem={openProblem} />
      </TabsContent>
      <TabsContent value="refunds">
        <RefundsPanel refunds={data.refunds} busy={busy} onDecide={decide} />
      </TabsContent>
      <TabsContent value="callbacks">
        <CallbacksPanel tickets={data.tickets} busy={busy} onDone={closeTicket} onCall={openCall} />
      </TabsContent>
      <TabsContent value="calls">
        <CallsPanel version={version} only={only} onAll={() => setOnly(null)} selected={callId} onSelect={setCallId} />
      </TabsContent>
    </Tabs>
  );
}

function VersionFilter({ versions, value, onChange }: { versions: Version[]; value: string; onChange: (value: string) => void }) {
  const latest = versions.find((v) => v.latest);
  return (
    <label className="order-last flex w-full items-center gap-2 text-sm text-muted-foreground sm:order-none sm:w-auto">
      Sara
      <select aria-label="Sara's version" className="h-8 min-w-0 flex-1 rounded-lg border bg-card px-2 text-foreground" value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="latest">Latest{latest && ` (version ${latest.number})`}</option>
        <option value="">All versions</option>
        {versions.map(
          (v) =>
            !v.latest && (
              <option key={v.id} value={v.id}>
                Version {v.number} · {v.since && day(v.since)} · {v.calls} {v.calls === 1 ? "call" : "calls"}
              </option>
            ),
        )}
      </select>
    </label>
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
