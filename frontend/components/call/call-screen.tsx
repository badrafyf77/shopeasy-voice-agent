"use client";

import { Mic, MicOff, Phone, PhoneOff, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { BrainPanel } from "@/components/call/brain-panel";
import { DemoCustomers } from "@/components/call/demo-customers";
import { Inbox } from "@/components/call/inbox";
import { WorkingIndicator } from "@/components/call/working-indicator";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { VoiceOrb, type OrbMode } from "@/components/voice-orb";
import { api } from "@/lib/api";
import { ENDED_TEXT } from "@/lib/call-state";
import { useCall } from "@/lib/use-call";
import { cn } from "@/lib/utils";

export function CallScreen() {
  const { call, status, mic, callerSpeaking, start, end, toggleMute, say, levels } = useCall();
  const [customer, setCustomer] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [visibleRequest, setVisibleRequest] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const inCall = status === "live" || status === "connecting" || status === "reconnecting";

  const requestId = status === "live" ? call.progress?.requestId : undefined;
  const progress = requestId && visibleRequest === requestId ? call.progress : null;

  useEffect(() => {
    if (!requestId) return;
    const show = setTimeout(() => setVisibleRequest(requestId), 300);
    return () => clearTimeout(show);
  }, [requestId]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" }); // returns a Promise in new Chrome: never the cleanup
  }, [call.lines, progress]);
  useEffect(() => {
    if (mic === "blocked") toast.warning("Microphone blocked: you can still type to Sara.");
  }, [mic]);
  useEffect(() => {
    if (call.error) toast.error(call.error);
  }, [call.error]);

  const mode: OrbMode =
    status === "connecting" || status === "reconnecting"
      ? "connecting"
      : !inCall
        ? "idle"
        : progress
          ? "thinking"
          : "listening";

  // Refresh the inbox when something that writes to it happens (a handoff, an executed action).
  const inboxKey = call.events.filter((e) => e.kind === "handoff" || e.kind === "tool_call").length;

  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr_340px]">
      <DemoCustomers selected={customer} onSelect={setCustomer} />

      <Card className="flex min-h-[calc(100vh-9rem)] flex-col">
        <CardContent className="flex flex-1 flex-col gap-6">
          <div className="flex flex-col items-center gap-5 pt-6">
            <OrbFrame mode={mode} levels={levels} />
            <div className="flex gap-2">
              {!inCall ? (
                <Button size="lg" onClick={start}>
                  <Phone /> Call ShopEasy
                </Button>
              ) : (
                <>
                  <Button
                    size="lg"
                    variant="outline"
                    onClick={toggleMute}
                    disabled={mic === "off" || mic === "blocked"}
                    aria-pressed={mic === "muted"}
                  >
                    {mic === "muted" ? <MicOff /> : <Mic />} {mic === "muted" ? "Unmute" : "Mute"}
                  </Button>
                  <Button size="lg" variant="destructive" onClick={end}>
                    <PhoneOff /> End call
                  </Button>
                </>
              )}
            </div>
            {call.endedReason && !inCall && (
              <p className="text-sm text-muted-foreground" role="status">
                {ENDED_TEXT[call.endedReason] ?? `Call ended (${call.endedReason}).`}
              </p>
            )}
            {call.endedReason && !inCall && call.callId && <SolvedQuestion key={call.callId} callId={call.callId} />}
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto rounded-lg bg-muted/40 p-4" aria-label="Transcript" aria-live="polite">
            {call.lines.length === 0 && (
              <p className="text-center text-sm text-muted-foreground">
                Start a call and speak Darija, French or English. Sara answers in your language.
              </p>
            )}
            {call.lines.map((l) => (
              <div
                key={l.id}
                className={cn(
                  "max-w-[80%] rounded-2xl px-4 py-2 text-sm",
                  l.role === "caller" && "ml-auto bg-primary text-primary-foreground",
                  l.role === "sara" && "bg-card shadow-sm",
                  l.role === "system" && "mx-auto bg-transparent text-xs text-muted-foreground",
                  !l.final && "opacity-70",
                )}
              >
                {l.role === "sara" && <span className="mb-0.5 block text-xs font-medium text-primary">Sara</span>}
                <p dir={textDir(l.text)} className="break-words text-start">
                  <BidiText text={l.text} />
                </p>
              </div>
            ))}
            {status === "live" && mic === "on" && callerSpeaking && <SpeakingBubble />}
            {progress && <WorkingIndicator progress={progress} />}
            <div ref={bottom} />
          </div>

          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (say(draft)) setDraft("");
            }}
          >
            <Input
              value={draft}
              dir={textDir(draft)}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={status === "live" ? "Type to Sara (e.g. your phone number)" : "Start a call to type"}
              disabled={status !== "live"}
              maxLength={2000}
              aria-label="Message to Sara"
            />
            <Button type="submit" disabled={status !== "live" || !draft.trim()} aria-label="Send">
              <Send />
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        <details className="rounded-lg border bg-card p-3">
          <summary className="cursor-pointer text-sm text-muted-foreground">Call diagnostics</summary>
          <div className="mt-3">
            <BrainPanel events={call.events} step={call.step} live={inCall} />
          </div>
        </details>
        <Inbox customerId={customer} refreshKey={inboxKey} />
      </div>
    </div>
  );
}

/** Checks a few times a second whether Sara's audio is playing, to switch listening ↔ speaking. */
function OrbFrame({ mode, levels }: { mode: OrbMode; levels: () => { mic: number; sara: number } }) {
  const [speaking, setSpeaking] = useState(false);
  useEffect(() => {
    if (mode !== "listening") return;
    const t = setInterval(() => setSpeaking(levels().sara > 0.02), 200);
    return () => clearInterval(t);
  }, [mode, levels]);
  return <VoiceOrb mode={mode === "listening" && speaking ? "speaking" : mode} levels={levels} />;
}

function SpeakingBubble() {
  return (
    <div className="ml-auto w-fit rounded-2xl bg-primary/80 px-4 py-2 text-primary-foreground" role="status" aria-label="You are speaking">
      <span className="inline-flex gap-1" aria-hidden>
        {[0, 150, 300].map((d) => (
          <span key={d} className="size-1.5 animate-bounce rounded-full bg-current" style={{ animationDelay: `${d}ms` }} />
        ))}
      </span>
    </div>
  );
}

/** The caller's verdict after the call (plan 12.5, EVALS-DESIGN §14 Q3: a button, not a question from Sara). */
function SolvedQuestion({ callId }: { callId: string }) {
  const [state, setState] = useState<"asking" | "sending" | "done">("asking");
  const answer = async (solved: boolean) => {
    setState("sending");
    try {
      await api(`/api/calls/${callId}/verdict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ solved }),
      });
      setState("done");
    } catch (err) {
      toast.error(`Could not save your answer: ${(err as Error).message}`);
      setState("asking");
    }
  };
  if (state === "done") return <p className="text-sm text-muted-foreground" role="status">Thank you for your answer.</p>;
  return (
    <div className="flex items-center gap-2" role="group" aria-label="Was your problem solved?">
      <span className="text-sm">Was your problem solved?</span>
      <Button size="sm" variant="outline" disabled={state === "sending"} onClick={() => answer(true)}>
        Yes
      </Button>
      <Button size="sm" variant="outline" disabled={state === "sending"} onClick={() => answer(false)}>
        No
      </Button>
    </div>
  );
}
