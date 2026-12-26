"use client";

import { Mic, MicOff, Phone, PhoneOff, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { BidiText, textDir } from "@/components/bidi-text";
import { DemoCustomers } from "@/components/call/demo-customers";
import { WorkingIndicator } from "@/components/call/working-indicator";
import { clock } from "@/components/manager/words";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { VoiceOrb, type OrbMode } from "@/components/voice-orb";
import { api, type DemoCustomer } from "@/lib/api";
import { ENDED_TEXT } from "@/lib/call-state";
import { useCall, type Mic as MicState, type Status } from "@/lib/use-call";
import { cn } from "@/lib/utils";

export function CallScreen() {
  const { call, status, mic, callerSpeaking, start, end, toggleMute, say, levels } = useCall();
  const [customer, setCustomer] = useState<DemoCustomer | null>(null);
  const [draft, setDraft] = useState("");
  const [visibleRequest, setVisibleRequest] = useState<string | null>(null);
  const chat = useRef<HTMLDivElement>(null);
  const atEnd = useRef(true); // someone reading earlier messages is not pulled back down
  const lastTop = useRef(0);
  const inCall = status === "live" || status === "connecting" || status === "reconnecting";
  const speaking = status === "live" && mic === "on" && callerSpeaking;

  const requestId = status === "live" ? call.progress?.requestId : undefined;
  const progress = requestId && visibleRequest === requestId ? call.progress : null;

  useEffect(() => {
    if (!requestId) return;
    const show = setTimeout(() => setVisibleRequest(requestId), 300);
    return () => clearTimeout(show);
  }, [requestId]);

  useEffect(() => {
    if (atEnd.current && chat.current) chat.current.scrollTop = chat.current.scrollHeight;
  }, [call.lines, progress, speaking, status]);
  useEffect(() => {
    if (call.error) toast.error(call.error);
  }, [call.error]);

  const startCall = () => {
    atEnd.current = true;
    window.scrollTo(0, 0); // on a phone the customer list is below the call
    void start();
  };
  const send = (text: string) => {
    atEnd.current = true;
    return say(text);
  };

  // A reconnect is a new call: Sara asks for the number again, so only the lines after it count.
  const thisCall = call.lines.slice(call.lines.findLastIndex((l) => l.role === "system") + 1);
  const numberSent = thisCall.some((l) => l.role === "caller" && l.text === customer?.phone);

  return (
    <div className="grid grid-cols-1 gap-4 lg:h-[calc(100dvh-6.5rem)] lg:min-h-[34rem] lg:grid-cols-[1fr_360px]">
      <Card className={cn("gap-0 py-0", status !== "idle" && "h-[calc(100dvh-5.5rem)] min-h-[26rem] lg:h-auto")}>
        {status === "idle" && (
          <div className="flex flex-1 flex-col items-center justify-center gap-6 px-6 py-10 text-center">
            <VoiceOrb mode="idle" levels={levels} />
            <div className="space-y-2">
              <h1 className="text-2xl font-semibold">Talk to Sara</h1>
              <p className="max-w-sm text-base text-muted-foreground">
                Ask about an order, a return or a refund. Speak Darija, French or English.
              </p>
            </div>
            <Button className="h-12 rounded-full px-7 text-base" onClick={startCall}>
              <Phone /> Call ShopEasy
            </Button>
            <p className="text-muted-foreground">
              {customer ? (
                <>
                  Calling as <span className="font-medium text-foreground">{customer.name}</span>
                </>
              ) : (
                "Pick a demo customer first, so you have a phone number to give her."
              )}
            </p>
          </div>
        )}

        {inCall && (
          <div className="flex items-center gap-4 border-b px-4 py-3">
            <SaraStatus status={status} mic={mic} thinking={!!progress} levels={levels} />
            <div className="ml-auto flex gap-2">
              <Button
                variant="outline"
                className="h-11 px-3.5"
                onClick={toggleMute}
                disabled={mic === "off" || mic === "blocked"}
                aria-pressed={mic === "muted"}
              >
                {mic === "muted" ? <MicOff /> : <Mic />}
                <span className="sr-only sm:not-sr-only">{mic === "muted" ? "Unmute" : "Mute"}</span>
              </Button>
              <Button variant="destructive" className="h-11 px-3.5" onClick={end}>
                <PhoneOff />
                <span className="sr-only sm:not-sr-only">End call</span>
              </Button>
            </div>
          </div>
        )}

        {(inCall || call.lines.length > 0) && (
          <div
            ref={chat}
            onScroll={(e) => {
              const el = e.currentTarget;
              // only a move up is the reader's: a message can land between our own scroll and this event
              if (el.scrollHeight - el.scrollTop - el.clientHeight < 80) atEnd.current = true;
              else if (el.scrollTop < lastTop.current) atEnd.current = false;
              lastTop.current = el.scrollTop;
            }}
            className="min-h-0 flex-1 space-y-3 overflow-y-auto bg-muted/40 p-4"
            role="log"
            tabIndex={0}
            aria-label="Transcript"
          >
            {call.lines.map((l, i) => (
              <div
                key={l.id}
                className={cn(
                  "w-fit max-w-[85%] rounded-2xl px-4 py-2 text-base sm:max-w-[75%]",
                  l.role === "caller" && "ml-auto bg-primary text-primary-foreground",
                  l.role === "sara" && "bg-card shadow-sm",
                  l.role === "system" && "mx-auto text-center text-xs text-muted-foreground",
                  !l.final && "opacity-70",
                )}
              >
                {l.role === "sara" && call.lines[i - 1]?.role !== "sara" && (
                  <span className="mb-0.5 block text-xs font-medium text-primary">Sara</span>
                )}
                <p dir={textDir(l.text)} className="break-words text-start">
                  <BidiText text={l.text} />
                </p>
              </div>
            ))}
            {speaking && <SpeakingBubble />}
            {progress && <WorkingIndicator progress={progress} />}
          </div>
        )}

        {inCall && (
          <div className="space-y-2 border-t p-4">
            {mic === "blocked" && (
              <p role="status" className="flex items-center gap-2 rounded-lg bg-saffron/20 px-3 py-2">
                <MicOff className="size-4 shrink-0" /> Sara can&apos;t hear you: the microphone is blocked. You can type instead.
              </p>
            )}
            {status === "live" && customer && !numberSent && (
              <Button variant="secondary" onClick={() => send(customer.phone)}>
                Send my number: <span className="tabular-nums">{customer.phone}</span>
              </Button>
            )}
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (send(draft)) setDraft("");
              }}
            >
              <Input
                className="h-11 text-base md:text-base"
                value={draft}
                dir={textDir(draft)}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={status === "live" ? "Or type to Sara" : "Connecting…"}
                disabled={status !== "live"}
                maxLength={2000}
                aria-label="Message to Sara"
              />
              <Button type="submit" className="size-11" disabled={status !== "live" || !draft.trim()} aria-label="Send">
                <Send />
              </Button>
            </form>
          </div>
        )}

        {status === "ended" && (
          <div
            className={cn(
              "flex flex-col items-center justify-center gap-4 p-6 text-center",
              call.lines.length > 0 ? "border-t" : "flex-1",
            )}
          >
            <p className="text-base font-medium" role="status">
              {ENDED_TEXT[call.endedReason ?? ""] ?? "The call has ended."}
            </p>
            {call.callId && <SolvedQuestion key={call.callId} callId={call.callId} />}
            <Button className="h-11 rounded-full px-6" onClick={startCall}>
              <Phone /> Call again
            </Button>
          </div>
        )}
      </Card>

      <DemoCustomers selected={customer} onSelect={setCustomer} refreshKey={call.shopUpdates} />
    </div>
  );
}

/** The orb, what Sara is doing in words, and how long the call has lasted. */
function SaraStatus({
  status,
  mic,
  thinking,
  levels,
}: {
  status: Status;
  mic: MicState;
  thinking: boolean;
  levels: () => { mic: number; sara: number };
}) {
  const live = status === "live";
  const [talking, setTalking] = useState(false);
  useEffect(() => {
    if (!live) return;
    const t = setInterval(() => setTalking(levels().sara > 0.02), 200);
    return () => clearInterval(t);
  }, [live, levels]);

  const mode: OrbMode = !live ? "connecting" : thinking ? "thinking" : talking ? "speaking" : "listening";
  const text = {
    idle: "",
    connecting: status === "reconnecting" ? "Reconnecting…" : "Connecting…",
    thinking: "Sara is checking…",
    speaking: "Sara is speaking",
    listening: mic === "muted" ? "You are muted" : mic === "on" ? "Sara is listening" : "Sara is waiting",
  }[mode];

  return (
    <div className="flex min-w-0 items-center gap-3">
      <VoiceOrb small mode={mode} levels={levels} />
      <div className="min-w-0">
        <p className="font-medium" aria-live="polite">
          {text}
        </p>
        {live && <Timer />}
      </div>
    </div>
  );
}

function Timer() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const began = Date.now();
    const t = setInterval(() => setSeconds((Date.now() - began) / 1000), 1000);
    return () => clearInterval(t);
  }, []);
  return (
    <p role="timer" aria-label="Call length" className="text-sm tabular-nums text-muted-foreground">
      {clock(seconds)}
    </p>
  );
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

/** The caller's verdict after the call (a button, not a question from Sara). */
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
  if (state === "done")
    return (
      <p className="text-muted-foreground" role="status">
        Thank you for your answer.
      </p>
    );
  return (
    <div className="flex flex-wrap items-center justify-center gap-2" role="group" aria-label="Was your problem solved?">
      <span>Was your problem solved?</span>
      <Button variant="outline" className="h-10 px-5" disabled={state === "sending"} onClick={() => answer(true)}>
        Yes
      </Button>
      <Button variant="outline" className="h-10 px-5" disabled={state === "sending"} onClick={() => answer(false)}>
        No
      </Button>
    </div>
  );
}
