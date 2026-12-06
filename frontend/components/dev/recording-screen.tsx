"use client";

import { Check, Circle, Save, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Recorder, wav } from "@/lib/audio";
import { adminToken, api, ApiError } from "@/lib/api";
import { BACKEND_URL } from "@/lib/config";

const NAME = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const MAX_BYTES = 10 * 1024 * 1024;
type ClipToRecord = { name: string; text: string; noisy: boolean; recorded: boolean };

/** Dev recording mode (plan 7.6): record your own eval clips; the backend saves them to data/audio/. */
export function RecordingScreen() {
  const [name, setName] = useState("");
  const [token, setToken] = useState("");
  const [recording, setRecording] = useState(false);
  const [clip, setClip] = useState<Blob | null>(null);
  const [off, setOff] = useState(false);
  const [clips, setClips] = useState<ClipToRecord[]>([]);
  const chunks = useRef<ArrayBuffer[]>([]);
  const recorder = useRef<Recorder | null>(null);
  const url = clip ? URL.createObjectURL(clip) : null;

  const auth = () => token.trim() || adminToken.get(); // the manager login's token works too
  // the L3 clips to record (plan 8.1); quiet when the mode is off or the token is missing
  const loadClips = () =>
    api<{ clips: ClipToRecord[] }>("/api/dev/clips", { headers: { Authorization: `Bearer ${auth()}` } })
      .then((r) => setClips(r.clips))
      .catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps -- once on load; later after each save
  useEffect(() => void loadClips(), []);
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
    if (!clip) return;
    const res = await fetch(`${BACKEND_URL}/api/dev/recordings/${name}`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${auth()}`, "Content-Type": "audio/wav" },
      body: clip,
    }).catch((e: Error) => new ApiError(0, e.message));
    if (res instanceof ApiError) return toast.error(`Could not reach the backend: ${res.message}`);
    if (res.status === 404) return setOff(true);
    if (!res.ok) return toast.error(res.status === 401 ? "Wrong admin token." : `Save failed (${res.status}).`);
    const body = (await res.json()) as { saved: string; bytes: number };
    toast.success(`Saved ${body.saved} (${Math.round(body.bytes / 1024)} KB)`);
    setName("");
    setClip(null);
    loadClips();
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
          <Input type="password" placeholder="admin token (or log in on the Manager page)" value={token} onChange={(e) => setToken(e.target.value)} onBlur={loadClips} aria-label="Admin token" autoComplete="off" />
          {clip && clip.size > MAX_BYTES && <p className="text-sm text-destructive">The clip is over 10 MB; record a shorter one.</p>}
          <Button onClick={save} disabled={!clip || !NAME.test(name) || clip.size > MAX_BYTES}>
            <Save /> Save clip
          </Button>
        </div>
        {clips.length > 0 && (
          <section aria-label="Clips to record" className="space-y-2">
            <h2 className="text-sm font-medium">
              L3 clips: {clips.filter((c) => c.recorded).length} of {clips.length} recorded. Click one to use its name; keep
              digits and order numbers exact.
            </h2>
            <ul className="max-h-96 space-y-1 overflow-y-auto">
              {clips.map((c) => (
                <li key={c.name}>
                  <button
                    type="button"
                    onClick={() => setName(c.name)}
                    aria-pressed={name === c.name}
                    className="flex w-full items-start gap-2 rounded-md p-2 text-left text-sm hover:bg-muted aria-pressed:bg-muted"
                  >
                    <Check aria-label={c.recorded ? "recorded" : "not recorded"} className={c.recorded ? "mt-0.5 size-4 shrink-0 text-primary" : "mt-0.5 size-4 shrink-0 opacity-0"} />
                    <span className="flex-1">
                      <code className="text-xs text-muted-foreground">{c.name}</code>
                      <span className="block">{c.text}</span>
                    </span>
                    {c.noisy && <Badge variant="secondary">background noise</Badge>}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </CardContent>
    </Card>
  );
}
