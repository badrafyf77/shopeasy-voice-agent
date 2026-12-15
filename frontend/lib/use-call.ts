"use client";

// One voice call over the backend's /live WebSocket. The backend runs one call per socket, so a reconnect
// after a dropped connection is a new call (Sara greets again); we retry a few times and say so.

import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { Player, Recorder, toBase64 } from "@/lib/audio";
import { addLine, initialCall, reduce, type CallState, type ServerMessage } from "@/lib/call-state";
import { LIVE_WS_URL } from "@/lib/config";

export type Status = "idle" | "connecting" | "live" | "reconnecting" | "ended";
export type Mic = "off" | "on" | "muted" | "blocked";

const RETRIES = [1000, 2000, 4000];
const STABLE_CONNECTION_MS = 15000;
const MICROPHONE_WAIT_MS = 3000;

type Action = { msg: ServerMessage } | { line: { role: "caller" | "system"; text: string } } | { reset: true };

function reducer(state: CallState, action: Action): CallState {
  if ("reset" in action) return initialCall;
  if ("line" in action) return addLine(state, action.line.role, action.line.text);
  return reduce(state, action.msg);
}

export function useCall() {
  const [call, dispatch] = useReducer(reducer, initialCall);
  const [status, setStatus] = useState<Status>("idle");
  const [mic, setMic] = useState<Mic>("off");
  const [callerSpeaking, setCallerSpeaking] = useState(false);
  const socket = useRef<WebSocket | null>(null);
  const recorder = useRef<Recorder | null>(null);
  const player = useRef<Player | null>(null);
  const wanted = useRef(false); // the user still wants the call (not ended by them or by ShopEasy)
  const retry = useRef(0);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const send = useCallback((payload: object) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(payload));
  }, []);

  const stopAudio = useCallback(() => {
    recorder.current?.stop();
    recorder.current = null;
    setCallerSpeaking(false);
    setMic((m) => (m === "blocked" ? m : "off"));
  }, []);

  const connect = useCallback(() => {
    function open() {
      setStatus((s) => (s === "reconnecting" ? s : "connecting"));
      const ws = new WebSocket(LIVE_WS_URL);
      let openedAt: number | undefined;
      socket.current = ws;
      ws.onopen = () => {
        if (socket.current !== ws || !wanted.current) return;
        openedAt = performance.now();
        setStatus("live");
      };
      ws.onmessage = (e) => {
        if (socket.current !== ws) return;
        let msg: ServerMessage;
        try {
          msg = JSON.parse(e.data);
        } catch {
          return;
        }
        if (msg.type === "audio") player.current?.play(msg.data, msg.mime_type);
        if (msg.type === "interrupted") player.current?.stop();
        if (msg.type === "call_ended") {
          wanted.current = false; // let Sara's goodbye finish playing; stop listening
          stopAudio();
        }
        dispatch({ msg });
      };
      ws.onclose = () => {
        if (socket.current !== ws) return;
        socket.current = null;
        dispatch({ msg: { type: "connection_lost" } });
        // A socket can open and then fail during provider startup. Count those failures
        // against the budget until a connection has stayed open long enough to be stable.
        if (openedAt !== undefined && performance.now() - openedAt >= STABLE_CONNECTION_MS) {
          retry.current = 0;
        }
        if (wanted.current && retry.current < RETRIES.length) {
          setStatus("reconnecting");
          player.current?.stop();
          dispatch({ line: { role: "system", text: "Connection lost. Reconnecting: this starts a new call." } });
          retryTimer.current = setTimeout(() => wanted.current && open(), RETRIES[retry.current++]);
          return;
        }
        if (wanted.current) {
          player.current?.stop();
          dispatch({ msg: { type: "call_ended", reason: "connection_lost" } });
        }
        wanted.current = false;
        stopAudio();
        setStatus("ended");
      };
    }
    open();
  }, [stopAudio]);

  const start = useCallback(async () => {
    clearTimeout(retryTimer.current);
    dispatch({ reset: true });
    wanted.current = true;
    retry.current = 0;
    player.current ??= new Player();
    player.current.unlock(); // inside the click
    setStatus("connecting");
    setMic("off");
    const rec = new Recorder((pcm) => send({ type: "audio", mime_type: "audio/pcm;rate=16000", data: toBase64(pcm) }));
    recorder.current = rec;
    const ready = rec.start(setCallerSpeaking).then(
      () => { if (recorder.current === rec) setMic("on"); },
      () => { if (recorder.current === rec) setMic("blocked"); },
    );

    // Play the opening once capture is ready. A pending permission prompt must still allow typed calls.
    let timeout: ReturnType<typeof setTimeout> | undefined;
    await Promise.race([ready, new Promise<void>((resolve) => {
      timeout = setTimeout(resolve, MICROPHONE_WAIT_MS);
    })]);
    clearTimeout(timeout);
    if (wanted.current && recorder.current === rec) connect();
  }, [connect, send]);

  const end = useCallback(() => {
    wanted.current = false;
    send({ type: "close" });
    clearTimeout(retryTimer.current);
    const ws = socket.current;
    socket.current = null;
    ws?.close();
    player.current?.stop();
    stopAudio();
    dispatch({ msg: { type: "call_ended", reason: "hung_up" } });
    setStatus("ended");
  }, [send, stopAudio]);

  const toggleMute = useCallback(() => {
    const rec = recorder.current;
    if (!rec) return;
    rec.setMuted(!rec.muted);
    if (rec.muted) setCallerSpeaking(false);
    setMic(rec.muted ? "muted" : "on");
  }, []);

  const say = useCallback(
    (text: string) => {
      const t = text.trim().slice(0, 2000);
      if (!t || socket.current?.readyState !== WebSocket.OPEN) return false;
      send({ type: "text", text: t });
      dispatch({ line: { role: "caller", text: t } });
      return true;
    },
    [send],
  );

  const levels = useCallback(
    () => ({ mic: recorder.current?.level() ?? 0, sara: player.current?.level() ?? 0 }),
    [],
  );

  useEffect(
    () => () => {
      wanted.current = false;
      clearTimeout(retryTimer.current);
      socket.current?.close();
      socket.current = null;
      recorder.current?.stop();
      recorder.current = null;
      player.current?.close();
    },
    [],
  );

  return { call, status, mic, callerSpeaking, start, end, toggleMute, say, levels };
}
