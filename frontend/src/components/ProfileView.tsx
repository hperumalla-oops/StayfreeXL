import { CircleCheck, LoaderCircle, Mic, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { encodeWav, recordFixed } from "../audio";
import type { Doctor, Status } from "../types";
import { Card } from "./ui";

interface VoiceProfile { enrolled: boolean; clip_count?: number; quality?: { pairwise_min: number | null }; speaker_model_available: boolean }
interface Metrics { consultations: number; approved: number; dictation_to_approval_seconds: { median: number | null; avg: number | null } }

export function ProfileView({ me, status, onSaved, notify }: {
  me: Doctor; status: Status | null; onSaved: (d: Doctor) => void; notify: (m: string) => void;
}) {
  const [f, setF] = useState({ name: me.name ?? "", registration_number: me.registration_number ?? "", hospital: me.hospital ?? "", department: me.department ?? "" });
  const [saving, setSaving] = useState(false);
  const [vp, setVp] = useState<VoiceProfile | null>(null);
  const [clips, setClips] = useState<(Blob | null)[]>([null, null, null]);
  const [recording, setRecording] = useState<{ i: number; left: number } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [metrics, setMetrics] = useState<Metrics | null>(null);

  useEffect(() => {
    api<VoiceProfile>("/voice-profile").then(setVp).catch(() => setVp(null));
    api<Metrics>("/metrics/summary").then(setMetrics).catch(() => setMetrics(null));
  }, []);

  async function save() {
    setSaving(true);
    try { onSaved(await api<Doctor>("/me", { method: "PUT", json: f })); notify("Profile saved"); }
    catch (e) { notify((e as Error).message); } finally { setSaving(false); }
  }

  async function record(i: number) {
    try {
      const s = await recordFixed(10, (left) => setRecording({ i, left }));
      const next = [...clips]; next[i] = encodeWav(s); setClips(next);
    } catch (e) { notify(`Microphone unavailable: ${(e as Error).message}`); }
    finally { setRecording(null); }
  }

  async function upload() {
    setUploading(true);
    try {
      const fd = new FormData();
      clips.forEach((b, i) => b && fd.append("clips", b, `clip${i + 1}.wav`));
      const r = await api<{ warning: string | null }>("/voice-profile", { method: "POST", body: fd });
      setVp(await api<VoiceProfile>("/voice-profile"));
      notify(r.warning ?? "Voice enrolled. New recordings are labelled automatically.");
    } catch (e) { notify((e as Error).message); } finally { setUploading(false); }
  }

  const fields: [keyof typeof f, string][] = [["name", "Name on prescriptions"], ["registration_number", "Registration number"], ["hospital", "Hospital"], ["department", "Department"]];
  const d = metrics?.dictation_to_approval_seconds;

  return (
    <div className="settings">
      <Card title="Doctor profile" footer={<div className="card-f" style={{ borderTop: "1px solid var(--line)" }}>
        <span className="hint">Printed on the header of both copies.</span><span style={{ flex: 1 }} />
        <button className="btn primary" onClick={() => void save()} disabled={saving}>{saving && <LoaderCircle size={15} className="spin" />}Save profile</button>
      </div>}>
        <div className="card-b grid-2">
          {fields.map(([k, label]) => (
            <label className="field" key={k}><span>{label}</span><input className="input" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
          ))}
        </div>
      </Card>

      <Card title="Voice enrollment" aside={vp?.enrolled ? <span className="badge green"><CircleCheck size={13} />Enrolled</span> : <span className="badge">Not enrolled</span>}>
        <div className="card-b stack">
          <p className="hint">Record three clips of about ten seconds each in your normal OPD voice, reading anything aloud. Your turns are then labelled Doctor automatically; anyone else is labelled Patient.</p>
          {vp && !vp.speaker_model_available && <p className="err">The speaker model isn't available on this server.</p>}
          <div className="clips">
            {clips.map((c, i) => (
              <div key={i} className={`clip ${c ? "done" : ""}`}>
                {c ? <CircleCheck size={18} className="clip-ok" /> : <span className="clip-n num">{i + 1}</span>}
                <b>Clip {i + 1}</b>
                <span className="hint num">{recording?.i === i ? `Recording… ${recording.left}s` : c ? "Recorded" : "10 seconds"}</span>
                <button className="btn sm" disabled={!!recording} onClick={() => void record(i)}>
                  {recording?.i === i ? <LoaderCircle size={14} className="spin" /> : <Mic size={14} />}{c ? "Re-record" : "Record"}
                </button>
              </div>
            ))}
          </div>
          <div className="row">
            <button className="btn primary" disabled={uploading || clips.some((c) => !c)} onClick={() => void upload()}>
              {uploading ? <LoaderCircle size={15} className="spin" /> : <Upload size={15} />}Save voice profile
            </button>
            {vp?.quality?.pairwise_min != null && <span className="hint num">Clip consistency {vp.quality.pairwise_min.toFixed(2)}</span>}
          </div>
        </div>
      </Card>

      <Card title="Consult timing">
        <div className="card-b">
          <dl className="kv num">
            <dt>Consults</dt><dd>{metrics?.consultations ?? "—"}</dd>
            <dt>Approved</dt><dd>{metrics?.approved ?? "—"}</dd>
            <dt>Dictation to approval, median</dt><dd>{d?.median != null ? `${d.median} s` : "—"}</dd>
            <dt>Dictation to approval, average</dt><dd>{d?.avg != null ? `${d.avg} s` : "—"}</dd>
          </dl>
        </div>
      </Card>

      {status && (
        <Card title="Services">
          <div className="card-b">
            <dl className="kv">
              {Object.entries(status.providers).map(([k, p]) => (
                <Fragment2 key={k} label={k.replace(/_/g, " ")} value={p.real ? `${p.name}${p.detail ? ` · ${p.detail}` : ""}` : `Demo (${p.detail || p.name})`} live={p.real} />
              ))}
              {Object.entries(status.phrase_library).map(([l, c]) => (
                <Fragment2 key={l} label={`Phrases · ${l}`} value={`${c.verified} verified, ${c.draft} draft`} live={c.draft === 0} />
              ))}
            </dl>
          </div>
        </Card>
      )}
    </div>
  );
}

function Fragment2({ label, value, live }: { label: string; value: string; live: boolean }) {
  return (<><dt style={{ textTransform: "capitalize" }}>{label}</dt><dd><span className={`badge ${live ? "green" : "amber"}`}>{value}</span></dd></>);
}
