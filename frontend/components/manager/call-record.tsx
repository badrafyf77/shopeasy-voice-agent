"use client";

import { CircleCheck, CircleMinus, CircleX, Flag, Pause, Play } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { TechnicalDetails } from "@/components/manager/technical-details";
import { clock, JUDGES, language, length, outcome, problem, VERDICTS, when } from "@/components/manager/words";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { adminToken, api, ApiError, type ReviewLabel, type Sound, type Trace, type Verdict } from "@/lib/api";
import { BACKEND_URL } from "@/lib/config";
import { cn } from "@/lib/utils";

type Side = "both" | "caller" | "sara";
type Loaded = { trace: Trace; sound: Sound | null; labels: ReviewLabel[] };

/** One call: who and when, the two sound tracks, the conversation, then your review. */
export function CallRecord({ callId, modes, onSaved }: { callId: string; modes: string[]; onSaved: () => void }) {
  const [data, setData] = useState<Loaded | null>(null);
  const [error, setError] = useState("");
  const [brokeTurn, setBrokeTurn] = useState<number | null>(null);
  const [marking, setMarking] = useState(false);
  const player = usePlayer(callId, !!data?.sound);

  useEffect(() => {
    let active = true;
    api<Loaded>(`/api/manager/calls/${callId}`, { admin: true }).then(
      (d) => active && setData(d),
      (err: Error) => active && setError(err instanceof ApiError && err.status === 404 ? "This call is no longer kept." : `Could not load this call: ${err.message}`),
    );
    return () => {
      active = false;
    };
  }, [callId]);

  if (error) return <p role="alert" className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">{error}</p>;
  if (!data) return <p className="text-muted-foreground">Loading the call…</p>;
  const { trace, sound, labels } = data;

  return (
    <article className="divide-y rounded-xl bg-card text-sm ring-1 ring-foreground/10" aria-label="Call record" data-call={callId}>
      <Summary trace={trace} />
      <Judges scores={trace.monitoring ?? {}} />
      <section className="p-4" aria-label="Recording">
        {sound ? <Tracks sound={sound} player={player} /> : <p className="text-muted-foreground">No recording for this call.</p>}
      </section>
      <Conversation trace={trace} time={player.time} playing={player.playing} onPlay={sound ? player.play : undefined} brokeTurn={brokeTurn} onBroke={marking ? setBrokeTurn : undefined} />
      <Review callId={callId} modes={modes} labels={labels} brokeTurn={brokeTurn} marking={marking} onMark={setMarking} onSaved={onSaved} />
      <TechnicalDetails trace={trace} onPlay={sound ? player.play : undefined} />
    </article>
  );
}

function Summary({ trace }: { trace: Trace }) {
  const found = Object.entries(trace.monitoring ?? {}).filter(([mode, score]) => score.fail && !(mode in JUDGES));
  return (
    <header className="space-y-2.5 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="mr-1 text-lg font-semibold">{trace.started_at ? when(trace.started_at) : "Call"}</h2>
        <Badge variant="secondary">{outcome(trace.ended?.outcome ?? null)}</Badge>
        {trace.ended?.language && <Badge variant="outline">{language(trace.ended.language)}</Badge>}
        <Badge variant="outline">{length(trace.duration_s)}</Badge>
        <Badge variant="outline">{trace.ended?.customer_id ? `Customer ${trace.ended.customer_id}` : "Customer not verified"}</Badge>
      </div>
      {trace.verdict && (
        <p className="flex items-center gap-1.5">
          {trace.verdict.solved ? <CircleCheck className="size-4 text-emerald-600 dark:text-emerald-500" aria-hidden /> : <CircleX className="size-4 text-destructive" aria-hidden />}
          The caller said the problem was {trace.verdict.solved ? "solved" : "not solved"}.
        </p>
      )}
      {found.length > 0 && <p className="text-muted-foreground">Found automatically: {found.map(([mode]) => problem(mode)).join(" · ")}</p>}
    </header>
  );
}

/** What each AI judge decided about the call, with its reason when it found a problem. */
function Judges({ scores }: { scores: NonNullable<Trace["monitoring"]> }) {
  return (
    <section className="space-y-2.5 p-4" aria-label="Automatic review">
      <h3 className="font-medium">Automatic review</h3>
      <ul className="space-y-2">
        {Object.entries(JUDGES).map(([mode, good]) => {
          const score = scores[mode];
          const { Icon, ink } = !score
            ? { Icon: CircleMinus, ink: "text-muted-foreground" }
            : score.fail
              ? { Icon: CircleX, ink: "text-destructive" }
              : { Icon: CircleCheck, ink: "text-emerald-600 dark:text-emerald-500" };
          return (
            <li key={mode} className="flex gap-1.5">
              <Icon className={cn("mt-0.5 size-4 shrink-0", ink)} aria-hidden />
              <div className="min-w-0">
                <p className={cn(!score && "text-muted-foreground")}>{!score ? `Not checked yet: ${good}` : score.fail ? problem(mode) : good}</p>
                {score?.fail && score.why.length > 0 && (
                  <details className="text-muted-foreground">
                    <summary className="cursor-pointer">Why</summary>
                    <p className="mt-1 leading-relaxed break-words">{score.why.join(" ")}</p>
                  </details>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** The call's audio. The WAV has the caller on the left channel and Sara on the right, so each side can play alone. */
function usePlayer(callId: string, ready: boolean) {
  const el = useRef<HTMLAudioElement | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [side, setSide] = useState<Side>("both");
  const graph = useRef<{ context: AudioContext; caller: GainNode; sara: GainNode } | null>(null);

  useEffect(() => {
    if (!ready) return;
    let active = true; // a late recording is ignored, not cancelled (see calls-panel)
    const audio = new Audio();
    let url = "";
    audio.ontimeupdate = () => setTime(audio.currentTime);
    audio.onplay = () => setPlaying(true);
    audio.onpause = () => setPlaying(false);
    fetch(`${BACKEND_URL}/api/manager/calls/${callId}/audio`, { headers: { Authorization: `Bearer ${adminToken.get()}` } })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(r.statusText))))
      .then((blob) => {
        if (!active) return;
        audio.src = url = URL.createObjectURL(blob);
        el.current = audio;
        setLoaded(true);
      })
      .catch((err: Error) => {
        if (active) toast.error(`Could not load the recording: ${err.message}`);
      });
    return () => {
      active = false;
      audio.pause();
      if (url) URL.revokeObjectURL(url);
      void graph.current?.context.close();
      graph.current = null;
    };
  }, [callId, ready]);

  const mix = (to: Side) => {
    if (!graph.current) return;
    graph.current.caller.gain.value = to === "sara" ? 0 : 1;
    graph.current.sara.gain.value = to === "caller" ? 0 : 1;
  };
  const play = (from?: number) => {
    const audio = el.current;
    if (!audio) return;
    if (!graph.current) {
      const context = new AudioContext(); // built on the first click: browsers block sound before one
      const split = context.createChannelSplitter(2);
      context.createMediaElementSource(audio).connect(split);
      const [caller, sara] = [0, 1].map((channel) => {
        const gain = context.createGain();
        split.connect(gain, channel);
        gain.connect(context.destination); // one channel goes to both ears
        return gain;
      });
      graph.current = { context, caller, sara };
      mix(side);
    }
    void graph.current.context.resume();
    if (from !== undefined) seek(from);
    audio.play().catch((err: Error) => toast.error(`Could not play the recording: ${err.message}`));
  };
  const seek = (to: number) => {
    if (!el.current) return;
    el.current.currentTime = to;
    setTime(to);
  };
  return {
    ready: loaded,
    time,
    playing,
    side,
    play,
    seek,
    pause: () => el.current?.pause(),
    listen: (to: Side) => {
      setSide(to);
      mix(to);
    },
  };
}

const COLUMNS = 220;

/** A mirrored bar per column, as tall as the loudest moment in it. */
function wave(levels: number[]) {
  const most = Math.max(...levels, 1500); // a silent side stays flat instead of showing its noise
  const size = levels.length / COLUMNS;
  return Array.from({ length: COLUMNS }, (_, i) => {
    const loud = Math.max(0, ...levels.slice(Math.floor(i * size), Math.max(Math.floor((i + 1) * size), Math.floor(i * size) + 1)));
    const h = Math.max(0.5, (loud / most) * 19);
    return `M${i + 0.15} ${20 - h}h.7v${2 * h}h-.7z`;
  }).join("");
}

function Tracks({ sound, player }: { sound: Sound; player: ReturnType<typeof usePlayer> }) {
  const total = sound.caller.length * sound.step;
  const lanes = useMemo(
    () => [
      { side: "caller" as const, name: "Caller", ink: "text-chart-2", path: wave(sound.caller) },
      { side: "sara" as const, name: "Sara", ink: "text-chart-1", path: wave(sound.sara) },
    ],
    [sound],
  );
  const played = total ? Math.min(player.time / total, 1) * 100 : 0;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <Button size="icon-lg" className="rounded-full" disabled={!player.ready} onClick={() => (player.playing ? player.pause() : player.play())} aria-label={player.playing ? "Pause" : "Play the call"}>
          {player.playing ? <Pause /> : <Play />}
        </Button>
        <span className="text-muted-foreground tabular-nums">
          {clock(player.time)} / {clock(total)}
        </span>
        <div className="ml-auto flex gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Listen to">
          {(
            [
              ["both", "Both"],
              ["caller", "Caller only"],
              ["sara", "Sara only"],
            ] as const
          ).map(([side, name]) => (
            <button
              key={side}
              type="button"
              aria-pressed={player.side === side}
              onClick={() => player.listen(side)}
              className={cn("rounded-md px-2.5 py-1 font-medium text-muted-foreground", player.side === side && "bg-background text-foreground shadow-sm")}
            >
              {name}
            </button>
          ))}
        </div>
      </div>
      <div className="grid grid-cols-[4.5rem_1fr] gap-y-1.5">
        {lanes.map(({ side, name, ink, path }, row) => {
          const muted = player.side !== "both" && player.side !== side;
          return (
            <div key={side} className={cn("contents", muted && "[&>*]:opacity-30")}>
              <span className="flex items-center gap-2 font-medium" style={{ gridArea: `${row + 1} / 1` }}>
                <span className={cn("size-2.5 rounded-full bg-current", ink)} aria-hidden /> {name}
              </span>
              <div className={cn("relative h-12 rounded-md bg-muted/50", ink)} style={{ gridArea: `${row + 1} / 2` }} aria-hidden>
                {[{ opacity: 0.35 }, { clipPath: `inset(0 ${100 - played}% 0 0)` }].map((style, i) => (
                  <svg key={i} viewBox={`0 0 ${COLUMNS} 40`} preserveAspectRatio="none" className="absolute inset-0 size-full" style={style}>
                    <path d={path} fill="currentColor" />
                  </svg>
                ))}
              </div>
            </div>
          );
        })}
        <div className="relative rounded-md has-focus-visible:ring-3 has-focus-visible:ring-ring/50" style={{ gridArea: "1 / 2 / 3 / 3" }}>
          <span className="absolute inset-y-0 w-0.5 -translate-x-1/2 rounded bg-foreground" style={{ left: `${played}%` }} aria-hidden />
          <input
            type="range"
            min={0}
            max={total}
            step={0.1}
            value={player.time}
            disabled={!player.ready}
            onChange={(e) => player.seek(Number(e.target.value))}
            aria-label="Position in the recording"
            aria-valuetext={clock(player.time)}
            className="absolute inset-0 size-full cursor-pointer appearance-none opacity-0 [&::-webkit-slider-thumb]:h-full [&::-webkit-slider-thumb]:w-px [&::-webkit-slider-thumb]:appearance-none"
          />
        </div>
      </div>
    </div>
  );
}

function Conversation({ trace, time, playing, onPlay, brokeTurn, onBroke }: { trace: Trace; time: number; playing: boolean; onPlay?: (from: number) => void; brokeTurn: number | null; onBroke?: (turn: number | null) => void }) {
  const box = useRef<HTMLOListElement>(null);
  const active = playing || time > 0 ? trace.turns.findLastIndex((line) => line.start <= time) : -1;

  useEffect(() => {
    // follow the recording inside this box, never move the page
    const line = box.current?.children[active] as HTMLElement | undefined;
    if (playing && line && box.current) box.current.scrollTo({ top: line.offsetTop - box.current.clientHeight / 3, behavior: "smooth" });
  }, [active, playing]);

  return (
    <section className="p-4" aria-label="Conversation">
      <h3 className="mb-3 font-medium">Conversation</h3>
      <ol ref={box} className="relative max-h-[55vh] space-y-3 overflow-y-auto rounded-lg bg-muted/40 p-4 empty:hidden" aria-label="Transcript" tabIndex={0}>
        {trace.turns.map((line, i) => {
          const caller = line.role === "customer";
          const broke = brokeTurn === line.turn;
          return (
            <li key={i} className={cn("flex max-w-[85%] flex-col gap-1", caller && "ml-auto items-end")}>
              <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <span className={cn("size-2 rounded-full", caller ? "bg-chart-2" : "bg-chart-1")} aria-hidden />
                <b className="font-medium text-foreground">{caller ? "Caller" : "Sara"}</b>
                {onPlay ? (
                  <button type="button" onClick={() => onPlay(line.start)} className="flex items-center gap-1 rounded px-1 py-0.5 tabular-nums hover:bg-accent hover:text-foreground" aria-label={`Play from ${clock(line.start)}`}>
                    <Play className="size-3" aria-hidden /> {clock(line.start)}
                  </button>
                ) : (
                  <span className="tabular-nums">{clock(line.start)}</span>
                )}
                {line.repeated && <span>· said again</span>}
                {onBroke && (
                  <button type="button" aria-pressed={broke} onClick={() => onBroke(broke ? null : line.turn)} className={cn("flex items-center gap-1 rounded px-1 py-0.5 hover:bg-destructive/10 hover:text-destructive", broke && "bg-destructive/10 font-medium text-destructive")}>
                    <Flag className="size-3" aria-hidden /> It went wrong here
                  </button>
                )}
              </span>
              <p
                dir={textDir(line.text ?? "")}
                aria-current={i === active}
                className={cn(
                  "w-fit rounded-2xl px-4 py-2 text-start text-[0.95rem] leading-relaxed break-words transition-shadow",
                  caller ? "rounded-tr-sm bg-chart-2/15" : "rounded-tl-sm bg-card shadow-sm ring-1 ring-foreground/5",
                  i === active && (caller ? "ring-2 ring-chart-2" : "ring-2 ring-chart-1"),
                )}
              >
                <BidiText text={line.text || "…"} />
              </p>
            </li>
          );
        })}
      </ol>
      {!trace.turns.some((line) => line.role === "customer") && <p className="mt-3 text-muted-foreground">The caller didn&apos;t say anything.</p>}
    </section>
  );
}

function Review({ callId, modes, labels, brokeTurn, marking, onMark, onSaved }: { callId: string; modes: string[]; labels: ReviewLabel[]; brokeTurn: number | null; marking: boolean; onMark: (on: boolean) => void; onSaved: () => void }) {
  const [note, setNote] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const noteBox = useRef<HTMLTextAreaElement>(null);
  const last = labels.at(-1);

  const startBad = useCallback(() => {
    onMark(true);
    setTimeout(() => noteBox.current?.focus());
  }, [onMark]);

  const save = useCallback(
    async (verdict: Verdict) => {
      if (verdict === "fail" && !note.trim()) return startBad();
      try {
        await api(`/api/manager/calls/${callId}/label`, {
          admin: true,
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ verdict, note: note.trim(), broke_turn: verdict === "fail" ? brokeTurn : null, modes: verdict === "defer" ? [] : tags }),
        });
        toast.success(`Review saved: ${VERDICTS[verdict].toLowerCase()}`);
        onSaved();
      } catch (err) {
        toast.error(`Could not save the review: ${(err as Error).message}`);
      }
    },
    [callId, note, brokeTurn, tags, onSaved, startBad],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || ["INPUT", "TEXTAREA", "SELECT"].includes((e.target as HTMLElement).tagName)) return;
      if (e.key.toLowerCase() === "d") void save("defer");
      if (e.key.toLowerCase() === "f") {
        e.preventDefault(); // the "f" is not typed into the note it focuses
        startBad();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [save, startBad]);

  return (
    <section className="space-y-3 p-4" aria-label="Your review">
      <div className="flex items-center gap-2">
        <h3 className="font-medium">How did Sara do?</h3>
        {last && <Badge variant={last.verdict === "fail" ? "destructive" : "secondary"}>Reviewed: {VERDICTS[last.verdict]}</Badge>}
      </div>
      {marking && <p className="text-muted-foreground">Say what went wrong. You can also mark the message with “It went wrong here” above.</p>}
      <textarea
        ref={noteBox}
        dir={textDir(note)}
        className="min-h-16 w-full rounded-lg border bg-background p-2.5 outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
        placeholder={marking ? "What went wrong? (needed)" : "Add a note (optional)"}
        aria-label="Review note"
        maxLength={2000}
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <details className="rounded-lg border px-3 py-2">
        <summary className="cursor-pointer font-medium">Choose the problems{tags.length > 0 && ` (${tags.length})`}</summary>
        <div className="flex flex-wrap gap-1.5 pt-3 pb-1" role="group" aria-label="Problems in this call">
          {modes.map((m) => (
            <Button key={m} size="sm" variant={tags.includes(m) ? "destructive" : "outline"} aria-pressed={tags.includes(m)} onClick={() => setTags((t) => (t.includes(m) ? t.filter((x) => x !== m) : [...t, m]))}>
              {problem(m)}
            </Button>
          ))}
        </div>
      </details>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Save your review">
        <Button size="lg" onClick={() => save("pass")}>
          <CircleCheck /> Good
        </Button>
        <Button size="lg" variant="destructive" onClick={() => (marking ? save("fail") : startBad())}>
          <CircleX /> {marking ? "Save as bad" : "Bad"}
        </Button>
        <Button size="lg" variant="ghost" onClick={() => save("defer")}>
          Skip
        </Button>
      </div>
      {labels.length > 0 && (
        <details className="text-muted-foreground">
          <summary className="cursor-pointer">Earlier reviews ({labels.length})</summary>
          <ul className="mt-2 space-y-1.5" aria-label="Earlier reviews">
            {labels.map((l) => (
              <li key={l.at}>
                {when(l.at)} · <b>{VERDICTS[l.verdict]}</b>
                {l.modes?.length ? ` · ${l.modes.map(problem).join(", ")}` : ""}
                {l.note && ` · ${l.note}`}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
