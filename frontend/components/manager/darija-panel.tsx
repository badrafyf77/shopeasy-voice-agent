"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

type Verdict = boolean | null; // true = Fail, false = Pass, null = does not apply
type Item = { id: string; source: string; stratum: string; caller: string; sara: string };
type DarijaLabel = { id: string; reason: string; rewrite: string; at?: string } & Record<string, Verdict | string | undefined>;
type PassData = { items: Item[]; labels: Record<string, DarijaLabel>; drafts: Record<string, DarijaLabel>; criteria: string[] };

const ROUND = 1;

/** Darija agreement (plan 14.4, decision 0013). Pass 1: correct Claude's draft labels and rewrites. Pass 2, a
 * week later: label again with no draft and no pass 1 shown. Rubrics: evals/rubrics/wrong_language.md and
 * darija_unnatural.md. */
export function DarijaPanel() {
  const [pass, setPass] = useState(1);
  const [data, setData] = useState<PassData | null>(null);
  const [closed, setClosed] = useState<string | null>(null);
  const [index, setIndex] = useState(0);

  const load = useCallback(
    (p: number) =>
      api<PassData>(`/api/manager/agreement/${ROUND}/${p}`, { admin: true }).then(
        (d) => {
          setData(d);
          setClosed(null);
        },
        (err: Error) => {
          setData(null);
          setClosed(err.message);
        },
      ),
    [],
  );
  useEffect(() => void load(pass), [load, pass]);

  if (closed) return <PassPicker pass={pass} setPass={setPass} note={closed} />;
  if (!data) return <p className="text-muted-foreground">Loading…</p>;
  const item = data.items[index];
  const done = Object.keys(data.labels).length;

  return (
    <div className="space-y-4">
      <PassPicker pass={pass} setPass={(p) => (setIndex(0), setPass(p))} />
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" size="sm" onClick={() => setIndex((i) => Math.max(i - 1, 0))} disabled={index === 0} aria-label="Previous line">
          <ChevronLeft />
        </Button>
        <span className="text-sm tabular-nums">
          Line {index + 1} of {data.items.length}
        </span>
        <Button variant="outline" size="sm" onClick={() => setIndex((i) => Math.min(i + 1, data.items.length - 1))} disabled={index === data.items.length - 1} aria-label="Next line">
          <ChevronRight />
        </Button>
        <Badge variant="secondary" data-testid="darija-left">
          {data.items.length - done} left
        </Badge>
      </div>
      {item && (
        <ItemForm
          key={`${pass}-${item.id}`}
          item={item}
          pass={pass}
          criteria={data.criteria}
          saved={data.labels[item.id]}
          draft={data.drafts[item.id]}
          onSaved={(label) => {
            setData({ ...data, labels: { ...data.labels, [item.id]: label } });
            setIndex((i) => Math.min(i + 1, data.items.length - 1));
          }}
        />
      )}
    </div>
  );
}

function PassPicker({ pass, setPass, note }: { pass: number; setPass: (p: number) => void; note?: string }) {
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2" role="group" aria-label="Pass">
        {[1, 2].map((p) => (
          <Button key={p} size="sm" variant={p === pass ? "default" : "outline"} onClick={() => setPass(p)}>
            Pass {p}
          </Button>
        ))}
        <span className="text-xs text-muted-foreground">
          {pass === 1 ? "Correct Claude's draft (not a native speaker)." : "Blind: no draft, no pass 1. No LLM help."}
        </span>
      </div>
      {note && <p className="text-sm text-muted-foreground">{note}</p>}
    </div>
  );
}

function ItemForm({ item, pass, criteria, saved, draft, onSaved }: { item: Item; pass: number; criteria: string[]; saved?: DarijaLabel; draft?: DarijaLabel; onSaved: (l: DarijaLabel) => void }) {
  const start = saved ?? draft;
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>(() => Object.fromEntries(criteria.map((c) => [c, (start?.[c] as Verdict | undefined) ?? false])));
  const [rewrite, setRewrite] = useState(start?.rewrite ?? "");
  const [reason, setReason] = useState(saved?.reason ?? "");

  const save = async () => {
    try {
      const d = await api<{ label: DarijaLabel }>(`/api/manager/agreement/${ROUND}/${pass}/${item.id}`, {
        admin: true,
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...verdicts, reason: reason.trim(), rewrite: rewrite.trim() }),
      });
      toast.success(`${item.id} saved`);
      onSaved(d.label);
    } catch (err) {
      toast.error(`Could not save: ${(err as Error).message}`);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="font-mono text-sm">
          {item.id} {saved ? <Badge variant="secondary">labelled</Badge> : draft && <Badge variant="outline">Claude&apos;s draft</Badge>}
        </CardTitle>
        <CardDescription>
          {item.source} · {item.stratum}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <div className="flex gap-2 rounded bg-primary/10 px-2 py-1">
          <span className="shrink-0 font-mono text-xs leading-6 text-muted-foreground">caller</span>
          <p dir={textDir(item.caller)} className="flex-1" data-testid="darija-caller">
            {item.caller ? <BidiText text={item.caller} /> : "(nothing yet)"}
          </p>
        </div>
        <div className="flex gap-2 rounded bg-muted/50 px-2 py-1 text-base">
          <span className="shrink-0 font-mono text-xs leading-6 text-muted-foreground">Sara</span>
          <p dir={textDir(item.sara)} className="flex-1" data-testid="darija-sara">
            <BidiText text={item.sara} />
          </p>
        </div>
        {criteria.map((c) => (
          <div key={c} className="flex flex-wrap items-center gap-2" role="group" aria-label={c}>
            <span className="w-36 font-mono text-xs">{c}</span>
            {([["Pass", false], ["Fail", true], ["n/a", null]] as const).map(([name, v]) => (
              <Button
                key={name}
                size="sm"
                variant={verdicts[c] === v ? (v ? "destructive" : "default") : "outline"}
                aria-pressed={verdicts[c] === v}
                className="h-7"
                onClick={() => setVerdicts((x) => ({ ...x, [c]: v }))}
              >
                {name}
              </Button>
            ))}
          </div>
        ))}
        {!saved && draft?.reason && <p className="text-xs text-muted-foreground">Claude&apos;s note: {draft.reason}</p>}
        <label className="block space-y-1">
          <span className="text-xs text-muted-foreground">Better Darija: how a Moroccan agent would say it (empty if the line is fine)</span>
          <textarea dir={textDir(rewrite)} className="min-h-16 w-full rounded-md border bg-background p-2 text-base" aria-label="Better Darija" value={rewrite} onChange={(e) => setRewrite(e.target.value)} />
        </label>
        <input className="w-full rounded-md border bg-background p-2" placeholder="Why (optional)" aria-label="Why" value={reason} onChange={(e) => setReason(e.target.value)} />
        <Button size="sm" onClick={save}>
          Save and next
        </Button>
      </CardContent>
    </Card>
  );
}
