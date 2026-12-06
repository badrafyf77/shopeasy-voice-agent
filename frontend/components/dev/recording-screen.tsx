"use client";

import { Circle, Save, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Recorder, wav } from "@/lib/audio";
import { adminToken, ApiError } from "@/lib/api";
import { BACKEND_URL } from "@/lib/config";

const NAME = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const MAX_BYTES = 10 * 1024 * 1024;

/** Dev recording mode (plan 7.6): record your own eval clips; the backend saves them to data/audio/. */
export function RecordingScreen() {
  const [name, setName] = useState("");
  const [token, setToken] = useState("");
  const [recording, setRecording] = useState(false);
  const [clip, setClip] = useState<Blob | null>(null);
  const [off, setOff] = useState(false);
  const chunks = useRef<ArrayBuffer[]>([]);
  const recorder = useRef<Recorder | null>(null);
  const url = clip ? URL.createObjectURL(clip) : null;

  useEffect(() => () => recorder.current?.stop(), []);
  useEffect(() => () => void (url && URL.revokeObjectURL(url)), [url]);

  const record = async () => {
    chunks.current = [];
    setClip(null);
    const rec = new Recorder((pcm) => chunks.current.push(pcm));
    try {
      await rec.start();
      recorder.current = rec;
      setRecording(true);
    } catch (e) {
      toast.error(`Microphone: ${(e as Error).message}`);
    }
  };

  const stop = () => {
    recorder.current?.stop();
    recorder.current = null;
    setRecording(false);
    setClip(wav(chunks.current));
  };

  const save = async () => {
    const auth = token.trim() || adminToken.get(); // the manager login's token works too
    if (!clip) return;
    const res = await fetch(`${BACKEND_URL}/api/dev/recordings/${name}`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${auth}`, "Content-Type": "audio/wav" },
      body: clip,
    }).catch((e: Error) => new ApiError(0, e.message));
    if (res instanceof ApiError) return toast.error(`Could not reach the backend: ${res.message}`);
    if (res.status === 404) return setOff(true);
    if (!res.ok) return toast.error(res.status === 401 ? "Wrong admin token." : `Save failed (${res.status}).`);
    const body = (await res.json()) as { saved: string; bytes: number };
    toast.success(`Saved ${body.saved} (${Math.round(body.bytes / 1024)} KB)`);
    setName("");
    setClip(null);
  };

  return (
    <Card className="mx-auto max-w-xl">
      <CardHeader>
        <CardTitle>Dev recording mode</CardTitle>
        <CardDescription>
          Record eval clips in your own voice (16 kHz WAV). They are saved to <code>data/audio/</code> on the backend, which is
          gitignored. Calls themselves are never recorded.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {off && (
          <p role="alert" className="rounded-md bg-saffron/20 p-3 text-sm">
            Dev recording mode is off. Set <code>SHOPEASY_DEV_RECORDING=true</code> in <code>.env.local</code> and restart the
            backend.
          </p>
        )}
        <div className="flex items-center gap-3">
          {recording ? (
            <Button variant="destructive" onClick={stop}>
              <Square /> Stop
            </Button>
          ) : (
            <Button onClick={record}>
              <Circle className="fill-current" /> Record
            </Button>
          )}
          {recording && <span className="animate-pulse text-sm text-destructive">Recording…</span>}
          {url && !recording && <audio controls src={url} className="h-9 flex-1" aria-label="Recorded clip" />}
        </div>
        <div className="grid gap-2">
          <Input
            placeholder="clip name, e.g. order-darija-01"
            value={name}
            onChange={(e) => setName(e.target.value.toLowerCase())}
            aria-label="Clip name"
            aria-invalid={!!name && !NAME.test(name)}
          />
          <Input type="password" placeholder="admin token (or log in on the Manager page)" value={token} onChange={(e) => setToken(e.target.value)} aria-label="Admin token" autoComplete="off" />
          {clip && clip.size > MAX_BYTES && <p className="text-sm text-destructive">The clip is over 10 MB; record a shorter one.</p>}
          <Button onClick={save} disabled={!clip || !NAME.test(name) || clip.size > MAX_BYTES}>
            <Save /> Save clip
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
