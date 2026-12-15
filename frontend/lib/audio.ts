// Browser audio for a Live call, ported from the starter UI: 16 kHz mic capture (AudioWorklet, PCM16 chunks)
// and 24 kHz PCM16 playback. Both expose a level (0..1) for the voice orb.

import type { FluidVad } from "@fluidinference/fluidvad/dist/fluidvad.js";

export class Recorder {
  private ctx: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private worklet: AudioWorkletNode | null = null;
  private analyser: AnalyserNode | null = null;
  private speechDetector: FluidVad | null = null;
  private token = 0;
  muted = false;

  constructor(private onChunk: (pcm16: ArrayBuffer) => void, private sampleRate = 16000) {}

  async start(onSpeechChange?: (speaking: boolean) => void): Promise<void> {
    if (this.stream) return;
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("Microphone capture is not available here.");
    const token = ++this.token;
    const ctx = new AudioContext({ sampleRate: this.sampleRate });
    let stream: MediaStream | null = null;
    try {
      await ctx.resume();
      await ctx.audioWorklet.addModule("/audio-recorder-worklet.js");
      const worklet = new AudioWorkletNode(ctx, "audio-recorder-worklet");
      worklet.port.onmessage = (e: MessageEvent<ArrayBuffer>) => {
        if (this.muted) return;
        this.onChunk(e.data);
        if (this.speechDetector && onSpeechChange) {
          const samples = Float32Array.from(new Int16Array(e.data), (sample) => sample / 32768);
          for (const event of this.speechDetector.push(samples)) {
            onSpeechChange(event.isStart);
            event.free();
          }
        }
      };
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      if (token !== this.token) throw new Error("stopped while starting");
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(worklet);
      source.connect(analyser);
      Object.assign(this, { ctx, stream, source, worklet, analyser });
      if (onSpeechChange && ctx.sampleRate === 16000) {
        void this.loadSpeechDetector(token).catch((error) => {
          console.warn("Could not load the speaking indicator", error);
        });
      }
    } catch (err) {
      stream?.getTracks().forEach((t) => t.stop());
      void ctx.close().catch(() => {});
      throw err;
    }
  }

  private async loadSpeechDetector(token: number) {
    const { default: initialize, FluidVad, VadOptions } = await import("@fluidinference/fluidvad/dist/fluidvad.js");
    await initialize();
    if (token !== this.token) return;
    const options = new VadOptions();
    options.threshold = 0.65;
    options.minSilenceDuration = 0.55;
    this.speechDetector = new FluidVad(options);
  }

  setMuted(muted: boolean) {
    this.muted = muted;
    if (muted) this.speechDetector?.reset();
  }

  level(): number {
    return this.muted ? 0 : rms(this.analyser);
  }

  stop() {
    this.token += 1;
    if (this.worklet) this.worklet.port.onmessage = null;
    this.source?.disconnect();
    this.worklet?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    this.speechDetector?.free();
    this.speechDetector = null;
    void this.ctx?.close().catch(() => {});
    this.ctx = this.stream = this.source = this.worklet = this.analyser = null;
    this.muted = false;
  }
}

export class Player {
  private ctx: AudioContext | null = null;
  private out: GainNode | null = null;
  private analyser: AnalyserNode | null = null;
  private sources = new Set<AudioBufferSourceNode>();
  private nextStart = 0;

  private ready(): AudioContext {
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.out = this.ctx.createGain();
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 512;
      this.out.connect(this.analyser);
      this.analyser.connect(this.ctx.destination);
    }
    if (this.ctx.state === "suspended") void this.ctx.resume();
    return this.ctx;
  }

  /** Must run inside a click (browsers only start audio after a user gesture). */
  unlock() {
    this.ready();
  }

  /** Queue one PCM16 chunk; chunks play back to back without gaps. */
  play(base64: string, mimeType = "audio/pcm;rate=24000") {
    const ctx = this.ready();
    const rate = Number(/rate=(\d+)/.exec(mimeType)?.[1] ?? 24000);
    const samples = pcm16(base64);
    const buffer = ctx.createBuffer(1, samples.length, rate);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < samples.length; i++) channel[i] = samples[i] / 0x8000;
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(this.out!);
    src.onended = () => this.sources.delete(src);
    this.nextStart = Math.max(this.nextStart, ctx.currentTime + 0.02);
    src.start(this.nextStart);
    this.nextStart += buffer.duration;
    this.sources.add(src);
  }

  /** Barge-in: drop everything queued. */
  stop() {
    for (const src of this.sources) {
      src.onended = null;
      try {
        src.stop();
      } catch {
        // already ended
      }
    }
    this.sources.clear();
    this.nextStart = 0;
  }

  get playing(): boolean {
    return this.sources.size > 0;
  }

  level(): number {
    return rms(this.analyser);
  }

  close() {
    this.stop();
    void this.ctx?.close().catch(() => {});
    this.ctx = this.out = this.analyser = null;
  }
}

function rms(analyser: AnalyserNode | null): number {
  if (!analyser) return 0;
  const data = new Float32Array(analyser.fftSize);
  analyser.getFloatTimeDomainData(data);
  let sum = 0;
  for (const v of data) sum += v * v;
  return Math.min(1, Math.sqrt(sum / data.length) * 4);
}

export function toBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

function pcm16(base64: string): Int16Array {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return new Int16Array(bytes.buffer, 0, Math.floor(bytes.length / 2));
}

/** A mono 16-bit WAV file from PCM16 chunks (dev recording mode). */
export function wav(chunks: ArrayBuffer[], sampleRate = 16000): Blob {
  const size = chunks.reduce((n, c) => n + c.byteLength, 0);
  const header = new DataView(new ArrayBuffer(44));
  const text = (at: number, s: string) => [...s].forEach((ch, i) => header.setUint8(at + i, ch.charCodeAt(0)));
  text(0, "RIFF");
  header.setUint32(4, 36 + size, true);
  text(8, "WAVE");
  text(12, "fmt ");
  header.setUint32(16, 16, true);
  header.setUint16(20, 1, true); // PCM
  header.setUint16(22, 1, true); // mono
  header.setUint32(24, sampleRate, true);
  header.setUint32(28, sampleRate * 2, true);
  header.setUint16(32, 2, true);
  header.setUint16(34, 16, true);
  text(36, "data");
  header.setUint32(40, size, true);
  return new Blob([header.buffer, ...chunks], { type: "audio/wav" });
}
