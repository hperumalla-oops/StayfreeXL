import { AudioLines, CircleCheck, FileText, LoaderCircle, Mic, Play, RotateCcw, Send, Square } from "lucide-react";
import { Fragment, useEffect, useRef, useState } from "react";
import type { MicState, QueueItem } from "../audio";
import type { Consultation, Lang, Speaker, State, Utterance } from "../types";
import { LANGS } from "../types";
import { Card, timecode } from "./ui";

const WHO: Record<Speaker, string> = { doctor: "Doctor", patient: "Patient", unknown: "Unknown" };
const CUE: Partial<Record<State, string>> = {
  conversation: "Patient joined · conversation",
  prescription: "Saathi, prescription · dictation started",
  review: "Saathi, done · prescription ready",
};

export interface ConsultActions {
  flipSpeaker: (u: Utterance) => void;
  retryUtterance: (u: Utterance) => void;
  retrySegment: (seq: number) => void;
  sendTurn: (speaker: Speaker, text: string, language: Lang | null) => Promise<void>;
  patch: (fields: Partial<Consultation>) => Promise<void>;
  toggleRecord: () => void;
  endDictation: () => void;
  runDemo: () => void;
  openRx: () => void;
}

export function ConsultView({ consult, utts, queue, mic, demoRunning, hasRx, sttReal, act }: {
  consult: Consultation; utts: Utterance[]; queue: QueueItem[]; mic: MicState; demoRunning: boolean;
  hasRx: boolean; sttReal: boolean; act: ConsultActions;
}) {
  return (
    <div className="consult">
      {/* Below 1180px both columns dissolve into one stack ordered Record, transcript, language, intake (see .slot-* in styles.css). */}
      <div className="col">
        <div className="slot-t"><Transcript consult={consult} utts={utts} queue={queue} demoRunning={demoRunning} hasRx={hasRx} act={act} /></div>
      </div>
      <div className="col sticky">
        <div className="slot-rec"><Recorder consult={consult} queue={queue} mic={mic} sttReal={sttReal} act={act} /></div>
        <div className="slot-lang"><LanguageCard consult={consult} act={act} /></div>
        <div className="slot-intake"><Intake consult={consult} act={act} /></div>
      </div>
    </div>
  );
}

function Transcript({ consult, utts, queue, demoRunning, hasRx, act }: {
  consult: Consultation; utts: Utterance[]; queue: QueueItem[]; demoRunning: boolean; hasRx: boolean; act: ConsultActions;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const pending = queue.filter((q) => q.status !== "done");
  useEffect(() => { ref.current?.scrollTo({ top: ref.current.scrollHeight }); }, [utts.length, pending.length]);
  const live = ["created", "intake", "conversation", "prescription"].includes(consult.state);
  const ended = ["review", "approved", "printed"].includes(consult.state);

  return (
    <Card
      title="Live transcript"
      aside={<>
        <span className="hint num">{utts.length} {utts.length === 1 ? "turn" : "turns"}</span>
        {consult.state === "prescription" && <button className="btn sm" onClick={act.endDictation}><CircleCheck size={15} />Saathi, done</button>}
      </>}
      footer={live ? <Composer act={act} disabled={demoRunning} /> : null}
    >
      <div className="transcript" ref={ref} aria-live="polite">
        {utts.length === 0 && pending.length === 0 && (
          <div className="empty">
            <h3>Ready when the patient is</h3>
            <p>Tick consent and press Record, then read out the token, name, age and sex. Say <b>“Saathi, prescription”</b> to dictate and <b>“Saathi, done”</b> to finish.</p>
            <div className="actions">
              <button className="btn" onClick={act.runDemo} disabled={demoRunning}>
                {demoRunning ? <LoaderCircle size={16} className="spin" /> : <Play size={16} />}Run demo consult
              </button>
            </div>
          </div>
        )}
        {utts.map((u, i) => {
          const cue = i > 0 && u.mode && u.mode !== utts[i - 1].mode ? CUE[u.mode] : undefined;
          return (
            <Fragment key={u.id}>
              {cue && <div className="cue"><AudioLines size={15} />{cue}</div>}
              <Turn u={u} act={act} />
            </Fragment>
          );
        })}
        {ended && utts.length > 0 && (
          <div className="cue">
            <AudioLines size={15} />{CUE.review}
            {hasRx && <button className="btn sm" style={{ marginLeft: "auto" }} onClick={act.openRx}><FileText size={15} />Open prescription</button>}
          </div>
        )}
        {pending.map((q) => (
          <div className="turn" key={`q${q.seq}`}>
            <span className="who-btn" aria-hidden="true">Segment {q.seq}</span>
            <div className={`turn-text muted`}>
              {q.status === "failed" ? `Upload failed${q.error ? `: ${q.error}` : ""}` : "Sending…"}
            </div>
            <div className="turn-meta num">
              {q.status === "failed"
                ? <button className="btn sm" onClick={() => act.retrySegment(q.seq)}><RotateCcw size={14} />Retry</button>
                : <LoaderCircle size={14} className="spin" />}
              {timecode(q.startMs)}
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}

function Turn({ u, act }: { u: Utterance; act: ConsultActions }) {
  const muted = u.stt_status !== "ok";
  const text = u.stt_status === "failed" ? "Transcription failed." : u.stt_status === "dropped" ? "Dropped as background noise." : u.transcript;
  const cls = ["turn", u.speaker, u.dictation_text ? "dict" : ""].join(" ");
  return (
    <div className={cls}>
      <button className={`who-btn ${u.speaker}`} onClick={() => act.flipSpeaker(u)}
              title="Change who spoke" aria-label={`Speaker: ${WHO[u.speaker]}. Change speaker`}>
        {WHO[u.speaker]}
      </button>
      <div className={`turn-text ${muted ? "muted" : ""} ${u.language && u.language !== "en" ? "script" : ""}`} lang={u.language ?? undefined}>{text}</div>
      <div className="turn-meta num">
        {u.stt_status === "failed" && <button className="btn sm" onClick={() => act.retryUtterance(u)}><RotateCcw size={14} />Retry</button>}
        {u.language && (u.speaker === "patient"
          ? <span className="badge green" title={LANGS[u.language]?.name}>{u.language.toUpperCase()}</span>
          : <span>{u.language.toUpperCase()}</span>)}
        {u.start_ms != null && <span>{timecode(u.start_ms)}</span>}
      </div>
      {u.speaker_score != null && !u.speaker_corrected && u.speaker === "unknown" && (
        <div className="turn-sub"><span className="hint">Voice match {u.speaker_score.toFixed(2)}: tap the label if this was you.</span></div>
      )}
    </div>
  );
}

function Composer({ act, disabled }: { act: ConsultActions; disabled: boolean }) {
  const [speaker, setSpeaker] = useState<Speaker>("doctor");
  const [lang, setLang] = useState<"" | Lang>("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  async function send() {
    if (!text.trim()) return;
    setBusy(true);
    try { await act.sendTurn(speaker, text.trim(), lang || null); setText(""); } finally { setBusy(false); }
  }
  return (
    <form className="composer" onSubmit={(e) => { e.preventDefault(); void send(); }}>
      <select className="select" aria-label="Speaker" value={speaker} onChange={(e) => setSpeaker(e.target.value as Speaker)}>
        <option value="doctor">Doctor</option><option value="patient">Patient</option>
      </select>
      <select className="select" aria-label="Language" value={lang} onChange={(e) => setLang(e.target.value as Lang | "")}>
        <option value="">Auto</option>{Object.keys(LANGS).map((l) => <option key={l} value={l}>{l.toUpperCase()}</option>)}
      </select>
      <input className="input" placeholder="Type a turn instead of speaking, e.g. Saathi, prescription" value={text}
             onChange={(e) => setText(e.target.value)} disabled={disabled} aria-label="Turn text" />
      <button className="btn" disabled={busy || disabled || !text.trim()}>{busy ? <LoaderCircle size={15} className="spin" /> : <Send size={15} />}Add</button>
    </form>
  );
}

function Recorder({ consult, queue, mic, sttReal, act }: {
  consult: Consultation; queue: QueueItem[]; mic: MicState; sttReal: boolean; act: ConsultActions;
}) {
  const on = mic !== "off";
  const sending = queue.filter((q) => q.status === "queued" || q.status === "sending").length;
  const failed = queue.filter((q) => q.status === "failed").length;
  const closed = !["created", "intake", "conversation", "prescription"].includes(consult.state);
  const status =
    mic === "loading" ? "Starting the microphone…" :
    mic === "speech" ? "Hearing speech" :
    mic === "listening" ? "Listening" :
    closed ? "Recording is finished for this consult." :
    !consult.recording_consent ? "Tick consent to enable recording." : "Ready to record.";
  return (
    <Card title="Recording" aside={on ? <span className="badge red"><span className="pulse" />Live</span> : undefined}>
      <div className="card-b recorder">
        <label className="check">
          <input type="checkbox" checked={consult.recording_consent} disabled={on || closed}
                 onChange={(e) => void act.patch({ recording_consent: e.target.checked })} />
          Patient consents to recording
        </label>
        <button className={`rec-btn ${on ? "on" : ""}`} onClick={act.toggleRecord}
                disabled={!on && (!consult.recording_consent || closed)}>
          {mic === "loading" ? <LoaderCircle size={22} className="spin" /> : on ? <Square size={20} fill="currentColor" /> : <Mic size={22} />}
          {on ? "Stop" : "Record"}
        </button>
        <div className="rec-status">
          {on && <span className={`level ${mic === "speech" ? "speech" : ""}`} aria-hidden="true"><i /><i /><i /><i /><i /></span>}
          <span>{status}</span>
          {sending > 0 && <span className="badge num" style={{ marginLeft: "auto" }}>{sending} sending</span>}
          {failed > 0 && <span className="badge red num" style={{ marginLeft: sending ? 0 : "auto" }}>{failed} failed</span>}
        </div>
        {!sttReal && <p className="hint">Demo mode: recorded segments upload, but transcription needs an OpenAI key. Type turns or run the demo consult.</p>}
      </div>
    </Card>
  );
}

function LanguageCard({ consult, act }: { consult: Consultation; act: ConsultActions }) {
  const lang = consult.patient_language || consult.language_detected;
  if (!lang) {
    return (
      <Card title="Patient language">
        <div className="card-b"><p className="hint">Detected automatically after the patient's first two turns.</p></div>
      </Card>
    );
  }
  const L = LANGS[lang];
  return (
    <div className={`lang-card ${consult.language_confirmed ? "confirmed" : ""}`}>
      <label className="lang-confirm">
        <input type="checkbox" checked={consult.language_confirmed}
               onChange={(e) => void act.patch({ language_confirmed: e.target.checked, patient_language: lang })}
               aria-label={`Patient confirms ${L.name}`} />
        <span>
          <span className="yes" lang={lang}>{L.yes}</span>
          <small>{consult.language_confirmed ? `${L.name} confirmed by the patient` : `${L.name} detected · patient taps to confirm`}</small>
        </span>
      </label>
      <div className="seg" role="group" aria-label="Switch language">
        {(Object.keys(LANGS) as Lang[]).map((l) => (
          <button key={l} aria-pressed={l === lang} lang={l}
                  onClick={() => void act.patch({ patient_language: l, language_confirmed: false })}>{LANGS[l].native}</button>
        ))}
      </div>
    </div>
  );
}

function Intake({ consult, act }: { consult: Consultation; act: ConsultActions }) {
  const [f, setF] = useState({ token: "", patient_name: "", patient_age: "", patient_sex: "" });
  useEffect(() => {
    setF({ token: consult.token ?? "", patient_name: consult.patient_name ?? "",
           patient_age: consult.patient_age != null ? String(consult.patient_age) : "", patient_sex: consult.patient_sex ?? "" });
  }, [consult.id, consult.token, consult.patient_name, consult.patient_age, consult.patient_sex]);

  function commit(next = f) {
    const body: Partial<Consultation> = {
      token: next.token || null, patient_name: next.patient_name || null,
      patient_age: next.patient_age ? Number(next.patient_age) : null,
      patient_sex: (next.patient_sex || null) as Consultation["patient_sex"],
    };
    const same = body.token === consult.token && body.patient_name === consult.patient_name &&
      body.patient_age === consult.patient_age && body.patient_sex === consult.patient_sex;
    if (!same) void act.patch(body);
  }
  const filled = consult.token || consult.patient_name;
  return (
    <Card title="Intake" aside={filled ? <span className="badge accent">From dictation</span> : undefined}>
      <div className="card-b stack">
        <div className="grid-intake">
          <label className="field"><span>Token</span><input className="input num" value={f.token} inputMode="numeric"
            onChange={(e) => setF({ ...f, token: e.target.value })} onBlur={() => commit()} /></label>
          <label className="field"><span>Patient name</span><input className="input" value={f.patient_name}
            onChange={(e) => setF({ ...f, patient_name: e.target.value })} onBlur={() => commit()} /></label>
        </div>
        <div className="grid-2">
          <label className="field"><span>Age</span><input className="input num" type="number" min={0} max={130} value={f.patient_age}
            onChange={(e) => setF({ ...f, patient_age: e.target.value })} onBlur={() => commit()} /></label>
          <label className="field"><span>Sex</span>
            <select className="select" value={f.patient_sex} onChange={(e) => { const n = { ...f, patient_sex: e.target.value }; setF(n); commit(n); }}>
              <option value="">Not set</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option>
            </select>
          </label>
        </div>
        {!filled && <p className="hint">Fills from the doctor's first words: “Token 42, Ramesh Kumar, 50, male.”</p>}
      </div>
    </Card>
  );
}
