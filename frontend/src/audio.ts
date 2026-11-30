/* Browser audio: WAV encoding, fixed-length capture (enrollment), Silero VAD (live), ordered upload queue. */
import { ApiError, api, uuid } from "./api";
import type { TurnResult } from "./types";

declare global {
  interface Window { vad?: { MicVAD: { new: (opts: Record<string, unknown>) => Promise<MicVAD> } } }
}
interface MicVAD { start(): void; pause(): void; destroy?: () => void }

export function encodeWav(samples: Float32Array, rate = 16000): Blob {
  const buf = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(buf);
  const w = (o: number, s: string) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  w(0, "RIFF"); v.setUint32(4, 36 + samples.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data");
  v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

function resampleTo16k(buf: Float32Array, rate: number): Float32Array {
  if (rate === 16000) return buf;
  const n = Math.round((buf.length * 16000) / rate);
  const out = new Float32Array(n);
  const r = (buf.length - 1) / Math.max(1, n - 1);
  for (let i = 0; i < n; i++) {
    const x = i * r, i0 = Math.floor(x), f = x - i0;
    out[i] = buf[i0] * (1 - f) + (buf[Math.min(i0 + 1, buf.length - 1)] ?? 0) * f;
  }
  return out;
}

export async function recordFixed(seconds: number, onTick: (left: number) => void): Promise<Float32Array> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
  const ctx = new AudioContext();
  const src = ctx.createMediaStreamSource(stream);
  const proc = ctx.createScriptProcessor(4096, 1, 1);
  const chunks: Float32Array[] = [];
  proc.onaudioprocess = (e) => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  src.connect(proc); proc.connect(ctx.destination);
  for (let s = seconds; s > 0; s--) { onTick(s); await new Promise((r) => setTimeout(r, 1000)); }
  onTick(0);
  proc.disconnect(); src.disconnect(); stream.getTracks().forEach((t) => t.stop());
  const all = new Float32Array(chunks.reduce((a, c) => a + c.length, 0));
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  const rate = ctx.sampleRate;
  await ctx.close();
  return resampleTo16k(all, rate);
}

function loadScript(src: string): Promise<void> {
  return new Promise((res, rej) => {
    if (document.querySelector(`script[src="${src}"]`)) return res();
    const s = document.createElement("script");
    s.src = src; s.onload = () => res(); s.onerror = () => rej(new Error(`Couldn't load ${src}`));
    document.head.appendChild(s);
  });
}

export type MicState = "off" | "loading" | "listening" | "speech";

/** Live recording with in-browser VAD: emits finished speech segments (16 kHz mono), split at 25 s. */
export class LiveRecorder {
  private vad: MicVAD | null = null;
  private t0 = 0;
  constructor(private onSegment: (s: Float32Array, startMs: number, endMs: number) => void,
              private onState: (s: MicState) => void) {}

  async start() {
    this.onState("loading");
    await loadScript("https://cdn.jsdelivr.net/npm/onnxruntime-web@1.14.0/dist/ort.js");
    await loadScript("https://cdn.jsdelivr.net/npm/@ricky0123/vad-web@0.0.22/dist/bundle.min.js");
    if (!window.vad) throw new Error("Voice detector failed to load");
    this.t0 = performance.now();
    this.vad = await window.vad.MicVAD.new({
      positiveSpeechThreshold: 0.6,
      negativeSpeechThreshold: 0.45,
      redemptionFrames: 6, // ~600 ms trailing silence
      minSpeechFrames: 4, // drop < ~0.4 s
      preSpeechPadFrames: 2,
      onSpeechStart: () => this.onState("speech"),
      onVADMisfire: () => this.onState("listening"),
      onSpeechEnd: (audio: Float32Array) => {
        this.onState("listening");
        const endMs = Math.round(performance.now() - this.t0);
        const startMs = Math.max(0, endMs - Math.round(audio.length / 16));
        const max = 25 * 16000;
        for (let off = 0; off < audio.length; off += max) {
          const part = audio.subarray(off, Math.min(audio.length, off + max));
          if (part.length < 0.4 * 16000) continue;
          this.onSegment(part, startMs + Math.round(off / 16), startMs + Math.round((off + part.length) / 16));
        }
      },
    });
    this.vad.start();
    this.onState("listening");
  }

  stop() {
    try { this.vad?.pause(); this.vad?.destroy?.(); } catch { /* already stopped */ }
    this.vad = null;
    this.onState("off");
  }
}

export interface QueueItem {
  seq: number; blob: Blob; startMs: number; endMs: number; consult: string; key: string;
  status: "queued" | "sending" | "done" | "failed"; attempts: number; error?: string;
}

/** Uploads one segment at a time, in order, retrying with backoff. Nothing is silently dropped. */
export class UploadQueue {
  items: QueueItem[] = [];
  private busy = false;
  nextSeq = 1;
  constructor(private onChange: (items: QueueItem[]) => void, private onResult: (r: TurnResult) => Promise<void>) {}

  reset(nextSeq: number) { this.items = []; this.nextSeq = nextSeq; this.emit(); }
  get pending() { return this.items.filter((i) => i.status === "queued" || i.status === "sending").length; }

  push(consult: string, samples: Float32Array, startMs: number, endMs: number) {
    this.items.push({ seq: this.nextSeq++, blob: encodeWav(samples), startMs, endMs, consult, key: uuid(), status: "queued", attempts: 0 });
    this.emit();
    void this.pump();
  }

  retry(seq: number) {
    const it = this.items.find((i) => i.seq === seq);
    if (it && it.status === "failed") { it.status = "queued"; it.attempts = 0; it.error = undefined; this.emit(); void this.pump(); }
  }

  private emit() { this.onChange([...this.items]); }

  async pump() {
    if (this.busy) return;
    this.busy = true;
    try {
      for (;;) {
        const it = this.items.find((i) => i.status === "queued" || i.status === "sending");
        if (!it) break;
        it.status = "sending"; this.emit();
        const fd = new FormData();
        fd.append("audio", it.blob, `seg${it.seq}.wav`);
        fd.append("seq", String(it.seq)); fd.append("start_ms", String(it.startMs)); fd.append("end_ms", String(it.endMs));
        try {
          const r = await api<TurnResult>(`/consultations/${it.consult}/utterances`, { method: "POST", body: fd, headers: { "Idempotency-Key": it.key } });
          it.status = "done";
          this.emit();
          await this.onResult(r);
        } catch (e) {
          const err = e as ApiError;
          const expected = err.data && typeof err.data.expected_seq === "number" ? err.data.expected_seq : null;
          if (err.status === 409 && expected !== null) {
            // The server expects an earlier seq (e.g. after a page refresh): renumber what is left.
            let n = expected;
            this.items.filter((i) => i.status !== "done").forEach((i) => { i.seq = n++; });
            this.nextSeq = n; it.status = "queued"; continue;
          }
          if (err.status && err.status < 500 && err.status !== 429) {
            it.status = "failed"; it.error = err.message; this.emit(); break;
          }
          it.attempts += 1;
          if (it.attempts >= 5) { it.status = "failed"; it.error = err.message; this.emit(); break; }
          it.status = "queued"; this.emit();
          await new Promise((r) => setTimeout(r, Math.min(8000, 500 * 2 ** it.attempts)));
        }
      }
    } finally { this.busy = false; }
  }
}
