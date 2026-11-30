import { BadgeCheck, LoaderCircle, OctagonAlert, Plus, Printer, Trash2, Volume2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, printUrl } from "../api";
import type { AdviceItem, AdvicePhrase, Consultation, Flag, Lang, Medicine, Prescription, RxRow, Suggestion } from "../types";
import { LANGS } from "../types";
import { Card, FlagBox } from "./ui";

const SLOTS = [["morning", "M"], ["afternoon", "A"], ["evening", "E"], ["night", "N"]] as const;
const blankMed = (): Medicine => ({
  raw_text: "", name_as_spoken: "", catalog_id: null, strength: null, form: null, dose_quantity: "1",
  schedule: { morning: 0, afternoon: 0, evening: 0, night: 0 }, as_needed: false, max_per_day: null,
  food: "unspecified", duration_days: null, route: null, schedule_assumed: false,
});
const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
const numOrNull = (v: string) => (v.trim() === "" ? null : Number(v));

export function ReviewView({ consult, rx, onSaved, onApproved, notify }: {
  consult: Consultation; rx: RxRow; onSaved: (r: RxRow & { consultation: Consultation }) => void;
  onApproved: (r: RxRow & { consultation: Consultation }) => void; notify: (m: string) => void;
}) {
  const [draft, setDraft] = useState<Prescription>(() => clone(rx.structured));
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [lang, setLang] = useState<Lang>(rx.patient_language);
  const [advice, setAdvice] = useState<AdvicePhrase[]>([]);

  useEffect(() => { setDraft(clone(rx.structured)); setDirty(false); setLang(rx.patient_language); }, [rx.id, rx.version]);
  useEffect(() => {
    api<{ advice: AdvicePhrase[] }>(`/phrases/advice?language=${lang}`).then((r) => setAdvice(r.advice)).catch(() => setAdvice([]));
  }, [lang]);

  const flagsAt = (prefix: string) => rx.flags.filter((f) => f.field.startsWith(prefix));
  // Amber general flags already sit in the approval checklist; only blocking ones repeat up here.
  const general = rx.flags.filter((f) => f.severity === "red" && !f.field.startsWith("medicines[") && !f.field.startsWith("advice["));
  const locked = rx.status === "approved";

  function edit(fn: (d: Prescription) => void) { const d = clone(draft); fn(d); setDraft(d); setDirty(true); }
  function editMed(i: number, fn: (m: Medicine) => void) { edit((d) => fn(d.medicines[i])); }

  async function save(next = draft, nextLang = lang) {
    setSaving(true);
    try {
      const body = clone(next);
      body.medicines = body.medicines.filter((m) => m.name_as_spoken.trim()).map((m) => ({ ...m, raw_text: m.raw_text || m.name_as_spoken }));
      body.advice = body.advice.filter((a) => a.raw_text.trim() || a.library_key);
      const r = await api<RxRow & { consultation: Consultation }>(`/consultations/${consult.id}/prescription`,
        { method: "PATCH", json: { prescription: body, patient_language: nextLang } });
      onSaved(r);
      notify(`Saved as version ${r.version}`);
    } catch (e) { notify((e as Error).message); } finally { setSaving(false); }
  }

  function pickSuggestion(i: number, s: Suggestion) {
    const d = clone(draft);
    const m = d.medicines[i];
    if (s.catalog_id && s.name) {
      const strength = m.name_as_spoken.match(/\d+(\.\d+)?\s*$/)?.[0] ?? "";
      m.name_as_spoken = `${s.name} ${strength}`.trim(); m.catalog_id = s.catalog_id;
    }
    if (s.value) m.strength = s.value;
    setDraft(d); void save(d);
  }

  return (
    <div className="review">
      <div className="col">
        {general.length > 0 && <div className="stack">{general.map((f) => <FlagBox key={f.id} flag={f} />)}</div>}

        <Card title="Vitals & diagnosis">
          <div className="card-b stack">
            <div className="vitals">
              <label className="field bp-field"><span>BP (mmHg)</span>
                <span className="bp">
                  <input className="input num" aria-label="Systolic" value={draft.vitals.bp_systolic ?? ""} disabled={locked}
                         onChange={(e) => edit((d) => { d.vitals.bp_systolic = numOrNull(e.target.value); })} />/
                  <input className="input num" aria-label="Diastolic" value={draft.vitals.bp_diastolic ?? ""} disabled={locked}
                         onChange={(e) => edit((d) => { d.vitals.bp_diastolic = numOrNull(e.target.value); })} />
                </span>
              </label>
              {([["pulse", "Pulse /min"], ["temp", "Temp °F"], ["spo2", "SpO₂ %"], ["weight", "Weight kg"]] as const).map(([k, label]) => (
                <label className="field" key={k}><span>{label}</span>
                  <input className="input num" value={draft.vitals[k] ?? ""} disabled={locked}
                         onChange={(e) => edit((d) => { d.vitals[k] = numOrNull(e.target.value); })} /></label>
              ))}
            </div>
            <label className="field"><span>Diagnosis</span>
              <input className="input" value={draft.diagnosis ?? ""} disabled={locked}
                     onChange={(e) => edit((d) => { d.diagnosis = e.target.value || null; })} /></label>
          </div>
        </Card>

        <Card title="Medicines" aside={<span className="hint num">{draft.medicines.length}</span>}
              footer={!locked ? <div className="card-f"><button className="btn sm" onClick={() => edit((d) => { d.medicines.push(blankMed()); })}><Plus size={15} />Add medicine</button></div> : null}>
          <div className="med-head" aria-hidden="true"><span>Medicine as said</span><span>Strength</span><span>Dose</span><span>Food</span><span>Days</span><span /></div>
          {draft.medicines.map((m, i) => (
            <MedRow key={i} m={m} i={i} flags={flagsAt(`medicines[${i}]`)} locked={locked}
                    edit={(fn) => editMed(i, fn)} remove={() => edit((d) => { d.medicines.splice(i, 1); })}
                    pick={(s) => pickSuggestion(i, s)} />
          ))}
          {draft.medicines.length === 0 && <p className="hint card-b">No medicines. Add one, or dictate again.</p>}
        </Card>

        <Card title="Advice" footer={!locked ? <div className="card-f"><button className="btn sm" onClick={() => edit((d) => { d.advice.push({ raw_text: "", library_key: null, patient_copy: "auto" }); })}><Plus size={15} />Add advice</button></div> : null}>
          {draft.advice.length === 0 && <p className="hint card-b">No advice.</p>}
          {draft.advice.map((a, i) => (
            <AdviceRow key={i} a={a} lang={lang} phrases={advice} flags={flagsAt(`advice[${i}]`)} locked={locked}
                       change={(next, commit) => { const d = clone(draft); d.advice[i] = next; setDraft(d); setDirty(true); if (commit) void save(d); }}
                       remove={() => { const d = clone(draft); d.advice.splice(i, 1); setDraft(d); void save(d); }} />
          ))}
        </Card>

        <Card title="Follow-up & patient copy">
          <div className="card-b vitals followup">
            <label className="field"><span>Come back in (days)</span>
              <input className="input num" value={draft.follow_up?.in_days ?? ""} disabled={locked}
                     onChange={(e) => edit((d) => { const n = numOrNull(e.target.value); d.follow_up = n || d.follow_up?.date ? { in_days: n, date: null, raw_text: d.follow_up?.raw_text ?? "" } : null; })} /></label>
            <label className="field"><span>On date</span>
              <input className="input num" type="date" value={draft.follow_up?.date ?? ""} disabled={locked}
                     onChange={(e) => edit((d) => { d.follow_up = { in_days: d.follow_up?.in_days ?? null, date: e.target.value || null, raw_text: d.follow_up?.raw_text ?? "" }; })} /></label>
            <label className="field"><span>Patient copy language</span>
              <select className="select" value={lang} disabled={locked}
                      onChange={(e) => { const l = e.target.value as Lang; setLang(l); void save(draft, l); }}>
                {(Object.keys(LANGS) as Lang[]).map((l) => <option key={l} value={l}>{LANGS[l].name}</option>)}
              </select></label>
          </div>
        </Card>

        {dirty && !locked && (
          <div className="savebar">
            <span className="hint">Unsaved changes. Saving creates version {rx.version + 1} and re-runs every check.</span>
            <span style={{ flex: 1 }} />
            <button className="btn ghost" onClick={() => { setDraft(clone(rx.structured)); setDirty(false); }}>Discard</button>
            <button className="btn primary" onClick={() => void save()} disabled={saving}>{saving && <LoaderCircle size={15} className="spin" />}Save changes</button>
          </div>
        )}
      </div>

      <div className="col sticky">
        <ApprovePanel consult={consult} rx={rx} dirty={dirty} onApproved={onApproved} notify={notify} />
        <Card title={locked ? "Printed copies" : "Patient copy preview"} aside={<a className="btn sm" href={printUrl(consult.id, true, `${rx.version}-${rx.status}`)} target="_blank" rel="noreferrer">Open</a>}>
          <SheetPreview key={`${rx.version}-${rx.status}`} src={printUrl(consult.id, true, `${rx.version}-${rx.status}`)} />
        </Card>
      </div>
    </div>
  );
}

/** The printable A4 pages, scaled to the panel width so the sheet reads as paper rather than a squeezed web page. */
function SheetPreview({ src }: { src: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.5);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setScale(Math.min(1, (el.clientWidth - 24) / 794)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return (
    <div className="sheet-wrap" ref={ref} style={{ height: 1123 * 2 * scale + 40 }}>
      <iframe className="sheet" title="Doctor and patient copy preview" src={src}
              style={{ transform: `scale(${scale})`, width: 794, height: 1123 * 2 + 40 }} />
    </div>
  );
}

function MedRow({ m, i, flags, locked, edit, remove, pick }: {
  m: Medicine; i: number; flags: Flag[]; locked: boolean; edit: (fn: (m: Medicine) => void) => void;
  remove: () => void; pick: (s: Suggestion) => void;
}) {
  const sev = flags.some((f) => f.severity === "red") ? "has-red" : flags.length ? "has-amber" : "";
  const name = m.name_as_spoken || `medicine ${i + 1}`;
  return (
    <div className={`med ${sev}`}>
      <div className="med-main">
        <label className="mf"><span className="mlabel">Medicine</span>
          <input className="input" aria-label={`Medicine ${i + 1} name`} value={m.name_as_spoken} disabled={locked}
                 onChange={(e) => edit((x) => { x.name_as_spoken = e.target.value; x.catalog_id = null; })} /></label>
        <label className="mf"><span className="mlabel">Strength</span>
          <input className="input" aria-label={`${name} strength`} value={m.strength ?? ""} disabled={locked}
                 onChange={(e) => edit((x) => { x.strength = e.target.value || null; })} /></label>
        <label className="mf"><span className="mlabel">Dose</span>
          <input className="input num" aria-label={`${name} dose quantity`} value={m.dose_quantity} disabled={locked}
                 onChange={(e) => edit((x) => { x.dose_quantity = e.target.value || "1"; })} /></label>
        <label className="mf"><span className="mlabel">Food</span>
          <select className="select" aria-label={`${name} food`} value={m.food} disabled={locked}
                  onChange={(e) => edit((x) => { x.food = e.target.value as Medicine["food"]; })}>
            <option value="unspecified">Not said</option><option value="before">Before food</option><option value="after">After food</option>
            <option value="with">With food</option><option value="any">Any time</option>
          </select></label>
        <label className="mf"><span className="mlabel">Days</span>
          <input className="input num" aria-label={`${name} days`} placeholder="–" value={m.duration_days ?? ""} disabled={locked}
                 onChange={(e) => edit((x) => { x.duration_days = numOrNull(e.target.value); })} /></label>
        {!locked ? <button className="btn ghost sm" onClick={remove} aria-label={`Remove ${name}`}><Trash2 size={15} /></button> : <span />}
      </div>
      <div className="med-sub">
        <span className="catalog">{m.catalog_id ? <><BadgeCheck size={13} />{m.catalog_id.replace(/_/g, " ")}</> : "Not in catalog"}</span>
        <div className="sched" role="group" aria-label={`${name} schedule`}>
          {SLOTS.map(([slot, label]) => (
            <label key={slot}><span>{label}</span>
              <input className="input num" inputMode="numeric" aria-label={`${name} ${slot}`} value={m.schedule[slot]} disabled={locked || m.as_needed}
                     onChange={(e) => edit((x) => { x.schedule[slot] = Number(e.target.value.replace(/\D/g, "") || 0); x.schedule_assumed = false; })} />
            </label>
          ))}
        </div>
        <label className="check"><input type="checkbox" checked={m.as_needed} disabled={locked}
               onChange={(e) => edit((x) => { x.as_needed = e.target.checked; })} />Only when needed (SOS)</label>
        {m.as_needed && (
          <label className="check">Max
            <input className="input num" style={{ width: 56 }} aria-label={`${name} maximum per day`} value={m.max_per_day ?? ""} disabled={locked}
                   onChange={(e) => edit((x) => { x.max_per_day = numOrNull(e.target.value); })} />/day</label>
        )}
      </div>
      {flags.length > 0 && <div className="stack med-flags">{flags.map((f) => <FlagBox key={f.id} flag={f} onSuggestion={locked ? undefined : pick} />)}</div>}
    </div>
  );
}

function AdviceRow({ a, lang, phrases, flags, locked, change, remove }: {
  a: AdviceItem; lang: Lang; phrases: AdvicePhrase[]; flags: Flag[]; locked: boolean;
  change: (a: AdviceItem, commit: boolean) => void; remove: () => void;
}) {
  const p = phrases.find((x) => x.key === a.library_key);
  return (
    <div className="advice-row">
      <input className="input" aria-label="Advice as said" value={a.raw_text} disabled={locked} onChange={(e) => change({ ...a, raw_text: e.target.value }, false)} />
      <select className="select" aria-label="Phrase library entry" value={a.library_key ?? ""} disabled={locked}
              onChange={(e) => change({ ...a, library_key: e.target.value || null }, true)}>
        <option value="">Not in phrase library</option>
        {phrases.map((x) => <option key={x.key} value={x.key}>{x.english}</option>)}
      </select>
      {!locked ? <button className="btn ghost sm" onClick={remove} aria-label="Remove advice"><Trash2 size={15} /></button> : <span />}
      {a.library_key ? (
        <div className="prints">Prints as <span className="script" lang={lang}>{p?.text ?? "…"}</span>{p?.status === "draft" && <span className="badge amber">draft</span>}</div>
      ) : (
        <div className="prints">
          On the patient copy:
          <select className="select" style={{ width: "auto", height: 30 }} value={a.patient_copy} disabled={locked}
                  onChange={(e) => change({ ...a, patient_copy: e.target.value as AdviceItem["patient_copy"] }, true)}>
            <option value="auto">Choose…</option><option value="omit">Leave it off</option><option value="english">Print in English</option>
          </select>
        </div>
      )}
      {flags.map((f) => <FlagBox key={f.id} flag={f} />)}
    </div>
  );
}

function ApprovePanel({ consult, rx, dirty, onApproved, notify }: {
  consult: Consultation; rx: RxRow; dirty: boolean; onApproved: (r: RxRow & { consultation: Consultation }) => void; notify: (m: string) => void;
}) {
  const reds = rx.flags.filter((f) => f.severity === "red");
  const ambers = rx.flags.filter((f) => f.severity === "amber");
  const [acked, setAcked] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [audio, setAudio] = useState<{ available: boolean; url?: string; reason?: string } | null>(null);
  useEffect(() => { setAcked(new Set()); }, [rx.id]);
  useEffect(() => {
    api<{ available: boolean; url?: string; reason?: string }>(`/consultations/${consult.id}/patient-audio`).then(setAudio).catch(() => setAudio(null));
  }, [consult.id, rx.id, rx.status]);
  const remaining = useMemo(() => ambers.filter((f) => !acked.has(f.id)).length, [ambers, acked]);

  async function approve() {
    setBusy(true);
    try {
      const r = await api<RxRow & { consultation: Consultation }>(`/consultations/${consult.id}/prescription/approve`,
        { method: "POST", json: { acknowledged_amber_flags: [...acked] } });
      onApproved(r);
    } catch (e) {
      const err = e as ApiError;
      notify(err.data?.missing_acknowledgements ? "Tick every warning to acknowledge it." : err.message);
    } finally { setBusy(false); }
  }

  if (rx.status === "approved") {
    return (
      <Card title="Approval">
        <div className="card-b stack">
          <div className="approved-box"><BadgeCheck size={20} />
            <div><b>Approved · version {rx.version}</b>
              <span className="num">{rx.approved_at ? new Date(rx.approved_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : ""} · ref {rx.content_hash?.slice(0, 8)}</span></div>
          </div>
          <div className="row">
            <a className="btn primary" href={printUrl(consult.id, false)} target="_blank" rel="noreferrer"><Printer size={16} />Print both copies</a>
            <button className="btn" disabled={!audio?.available} title={audio?.reason}
                    onClick={() => { if (audio?.url) void new Audio(audio.url).play(); }}><Volume2 size={16} />Play patient audio</button>
          </div>
          {audio && !audio.available && <p className="hint">Patient audio unavailable: {audio.reason}</p>}
          <p className="hint">Editing the prescription now creates a new version that needs approval again.</p>
        </div>
      </Card>
    );
  }

  return (
    <Card title="Approve" aside={<span className="badge num">v{rx.version}</span>}>
      <div className="card-b stack approve">
        {reds.length > 0 && (
          <div className="flag red"><OctagonAlert size={16} /><div><b>{reds.length} blocking {reds.length === 1 ? "issue" : "issues"}.</b> Fix {reds.length === 1 ? "it" : "them"} in the table before approving.</div></div>
        )}
        {ambers.length > 0 && <p className="hint">Acknowledge each warning to approve.</p>}
        {ambers.map((f) => (
          <label key={f.id} className={`ack ${acked.has(f.id) ? "checked" : ""}`}>
            <input type="checkbox" checked={acked.has(f.id)} onChange={(e) => {
              const n = new Set(acked); if (e.target.checked) n.add(f.id); else n.delete(f.id); setAcked(n);
            }} />
            <span>{f.message}</span>
          </label>
        ))}
        {ambers.length === 0 && reds.length === 0 && <p className="hint">No warnings. Check the patient copy, then approve.</p>}
        <button className="btn primary lg block" disabled={busy || dirty || reds.length > 0 || remaining > 0} onClick={() => void approve()}>
          {busy && <LoaderCircle size={18} className="spin" />}
          {dirty ? "Save changes first" : reds.length ? "Fix blocking issues first" : remaining ? `Acknowledge ${remaining} more` : "Approve prescription"}
        </button>
        <p className="hint">Approval locks this version and records your sign-off. Sign the printout too.</p>
      </div>
    </Card>
  );
}
