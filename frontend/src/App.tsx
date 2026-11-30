import { FileText, Info, LoaderCircle, Menu, Mic, Plus, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, safeGet, safeSet, setToken, uuid } from "./api";
import { LiveRecorder, type MicState, type QueueItem, UploadQueue } from "./audio";
import { ConsultView, type ConsultActions } from "./components/ConsultView";
import { Landing } from "./components/Landing";
import { Login, type SupabaseClient } from "./components/Login";
import { ProfileView } from "./components/ProfileView";
import { Rail } from "./components/Rail";
import { ReviewView } from "./components/ReviewView";
import type { Consultation, Doctor, Event, Lang, RxRow, Speaker, State, Status, TurnResult, Utterance } from "./types";

const APP_NAME = document.title && !document.title.includes("{{") ? document.title : "Stayfree XL";
const STEPS: { key: State; label: string }[] = [
  { key: "intake", label: "Intake" }, { key: "conversation", label: "Conversation" },
  { key: "prescription", label: "Prescription" }, { key: "review", label: "Review" }, { key: "approved", label: "Approved" },
];
const ORDER: State[] = ["created", "intake", "conversation", "prescription", "review", "approved", "printed"];
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

declare global { interface Window { supabase?: { createClient: (u: string, k: string) => SupabaseClient & { auth: { getSession(): Promise<{ data: { session: { access_token: string } | null } }>; onAuthStateChange(cb: (e: string, s: { access_token: string } | null) => void): void; signOut(): Promise<void> } } } } }

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [booted, setBooted] = useState(false);
  const [sb, setSb] = useState<ReturnType<NonNullable<Window["supabase"]>["createClient"]> | null>(null);
  const [me, setMe] = useState<Doctor | null>(null);
  const [view, setView] = useState<"consult" | "profile">("consult");
  const [tab, setTab] = useState<"consult" | "rx">("consult");
  const [consult, setConsult] = useState<Consultation | null>(null);
  const [utts, setUtts] = useState<Utterance[]>([]);
  const [rx, setRx] = useState<RxRow | null>(null);
  const [recent, setRecent] = useState<Consultation[]>([]);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [mic, setMic] = useState<MicState>("off");
  const [demoRunning, setDemoRunning] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [bannerOpen, setBannerOpen] = useState(true);
  const [navOpen, setNavOpen] = useState(false);
  // Signed out: the landing page, or the login screen at #login (so Back returns to the landing page).
  const [loginOpen, setLoginOpen] = useState(() => location.hash === "#login");
  useEffect(() => {
    const on = () => setLoginOpen(location.hash === "#login");
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const consultRef = useRef<Consultation | null>(null);
  consultRef.current = consult;
  const recRef = useRef<LiveRecorder | null>(null);
  const queueRef = useRef<UploadQueue | null>(null);

  const notify = useCallback((m: string) => { setToast(m); window.setTimeout(() => setToast((t) => (t === m ? null : t)), 4200); }, []);
  // A toast belongs to the screen that raised it.
  useEffect(() => { setToast(null); setNavOpen(false); }, [view, consult?.id]);

  const loadRecent = useCallback(async () => {
    try { setRecent((await api<{ consultations: Consultation[] }>("/consultations?limit=30")).consultations); } catch { /* ignore */ }
  }, []);

  const openConsult = useCallback(async (id: string) => {
    const v = await api<{ consultation: Consultation; utterances: Utterance[]; prescription: RxRow | null }>(`/consultations/${id}`);
    setConsult(v.consultation); setUtts(v.utterances); setRx(v.prescription);
    queueRef.current?.reset(v.consultation.next_audio_seq);
    safeSet("sf_consult", id);
    setView("consult");
    setTab(v.prescription && ["review", "approved", "printed"].includes(v.consultation.state) ? "rx" : "consult");
    return v;
  }, []);

  const stopRecording = useCallback(async (endIfDictating: boolean) => {
    recRef.current?.stop(); recRef.current = null;
    for (let i = 0; i < 120 && (queueRef.current?.pending ?? 0) > 0; i++) await sleep(250);
    const c = consultRef.current;
    if (endIfDictating && c && c.state === "prescription") {
      try {
        const r = await api<{ consultation: Consultation; prescription: RxRow | null }>(`/consultations/${c.id}/end-dictation`, { method: "POST" });
        setConsult(r.consultation); setRx(r.prescription); if (r.prescription) setTab("rx");
      } catch (e) { notify((e as Error).message); }
    }
  }, [notify]);

  const applyResult = useCallback(async (r: TurnResult) => {
    const c = consultRef.current;
    if (!c) return;
    if (r.consultation) setConsult(r.consultation);
    if (r.utterance) {
      const u = r.utterance;
      setUtts((prev) => { const i = prev.findIndex((x) => x.id === u.id); if (i < 0) return [...prev, u]; const n = [...prev]; n[i] = u; return n; });
    }
    const events: Event[] = r.events ?? [];
    for (const e of events) if (e.type === "error" && typeof e.message === "string") notify(e.message);
    if (events.some((e) => e.type === "mode_changed")) {
      const v = await api<{ consultation: Consultation; utterances: Utterance[]; prescription: RxRow | null }>(`/consultations/${c.id}`);
      setConsult(v.consultation); setUtts(v.utterances); setRx(v.prescription);
    }
    if (events.some((e) => e.type === "prescription_ready")) {
      setRx(await api<RxRow>(`/consultations/${c.id}/prescription`));
      setTab("rx");
      if (recRef.current) void stopRecording(false);
      void loadRecent();
    }
  }, [loadRecent, notify, stopRecording]);

  if (!queueRef.current) queueRef.current = new UploadQueue(setQueue, (r) => applyResult(r));

  // ------------------------------------------------------------ boot
  const afterLogin = useCallback(async () => {
    const d = await api<Doctor>("/me");
    setMe(d);
    void loadRecent();
    if (!d.name) {
      setView("profile");
      window.setTimeout(() => notify("Welcome. Add your name, then record your voice to finish setting up."), 400);
      return;
    }
    const last = safeGet("sf_consult");
    if (last) { try { await openConsult(last); } catch { safeSet("sf_consult", null); } }
  }, [loadRecent, notify, openConsult]);

  useEffect(() => {
    (async () => {
      let s: Status | null = null;
      try { s = await api<Status>("/status"); setStatus(s); } catch { setStatus(null); }
      try {
        if (s?.auth_mode === "supabase" && s.supabase) {
          await new Promise<void>((res, rej) => {
            const el = document.createElement("script");
            el.src = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.min.js";
            el.onload = () => res(); el.onerror = () => rej(new Error("Couldn't load sign-in"));
            document.head.appendChild(el);
          });
          const client = window.supabase!.createClient(s.supabase.url, s.supabase.anon_key);
          setSb(client);
          client.auth.onAuthStateChange((_e, sess) => { if (sess) setToken(sess.access_token); });
          const { data } = await client.auth.getSession();
          if (data.session) { setToken(data.session.access_token); await afterLogin(); }
        } else if (safeGet("sf_token")) {
          await afterLogin();
        }
      } catch (e) {
        if ((e as ApiError).status === 401) setToken(null);
      } finally { setBooted(true); }
    })();
  }, [afterLogin]);

  // ------------------------------------------------------------ consult actions
  const newConsult = useCallback(async (consent = false) => {
    if (recRef.current) await stopRecording(false);
    const c = await api<Consultation>("/consultations", { method: "POST", json: { recording_consent: consent }, headers: { "Idempotency-Key": uuid() } });
    setConsult(c); setUtts([]); setRx(null); setTab("consult"); setView("consult");
    queueRef.current?.reset(c.next_audio_seq);
    safeSet("sf_consult", c.id);
    void loadRecent();
    return c;
  }, [loadRecent, stopRecording]);

  const patch = useCallback(async (fields: Partial<Consultation>) => {
    const c = consultRef.current; if (!c) return;
    try {
      const r = await api<{ consultation: Consultation }>(`/consultations/${c.id}`, { method: "PATCH", json: fields });
      setConsult(r.consultation);
      if ("patient_name" in fields || "token" in fields) void loadRecent();
    } catch (e) { notify((e as Error).message); }
  }, [loadRecent, notify]);

  const sendTurn = useCallback(async (speaker: Speaker, text: string, language: Lang | null) => {
    let c = consultRef.current;
    if (!c) { c = await newConsult(); consultRef.current = c; }
    try {
      const r = await api<TurnResult>(`/consultations/${c.id}/text-turn`, { method: "POST", json: { speaker, text, language } });
      await applyResult(r);
    } catch (e) { notify((e as Error).message); throw e; }
  }, [applyResult, newConsult, notify]);

  const runDemo = useCallback(async () => {
    setDemoRunning(true);
    try {
      const c = await newConsult(true);
      consultRef.current = c;
      const script = await api<{ turns: { speaker: Speaker; text: string; language: Lang }[] }>("/demo/script");
      for (const t of script.turns) {
        await sendTurn(t.speaker, t.text, t.language);
        const cur = consultRef.current;
        if (cur && cur.language_detected && !cur.language_confirmed && t.speaker === "patient") {
          await sleep(700);
          await patch({ language_confirmed: true, patient_language: cur.language_detected }); // the patient's tap
        }
        await sleep(520);
      }
      void loadRecent();
    } catch (e) { notify(`Demo stopped: ${(e as Error).message}`); }
    finally { setDemoRunning(false); }
  }, [loadRecent, newConsult, notify, patch, sendTurn]);

  const toggleRecord = useCallback(async () => {
    if (recRef.current) { await stopRecording(true); return; }
    const c = consultRef.current; if (!c) return;
    queueRef.current!.nextSeq = Math.max(queueRef.current!.nextSeq, c.next_audio_seq);
    const rec = new LiveRecorder((s, a, b) => { const cur = consultRef.current; if (cur) queueRef.current!.push(cur.id, s, a, b); }, setMic);
    recRef.current = rec;
    try { await rec.start(); }
    catch (e) { recRef.current = null; setMic("off"); notify(`Couldn't start recording: ${(e as Error).message}. The microphone needs HTTPS or localhost.`); }
  }, [notify, stopRecording]);

  const act: ConsultActions = {
    flipSpeaker: async (u) => {
      const c = consultRef.current; if (!c) return;
      const next = ({ doctor: "patient", patient: "unknown", unknown: "doctor" } as const)[u.speaker];
      try {
        const r = await api<TurnResult>(`/consultations/${c.id}/utterances/${u.id}/speaker`, { method: "POST", json: { speaker: next } });
        await applyResult({ ...r, events: [...(r.events ?? []), { type: "mode_changed" }] });
      } catch (e) { notify((e as Error).message); }
    },
    retryUtterance: async (u) => {
      const c = consultRef.current; if (!c) return;
      try { await applyResult(await api<TurnResult>(`/consultations/${c.id}/utterances/${u.id}/retry`, { method: "POST" })); }
      catch (e) { notify((e as Error).message); }
    },
    retrySegment: (seq) => queueRef.current?.retry(seq),
    sendTurn,
    patch,
    toggleRecord: () => void toggleRecord(),
    endDictation: () => void (async () => {
      const c = consultRef.current; if (!c) return;
      try {
        const r = await api<{ consultation: Consultation; prescription: RxRow | null; events: Event[] }>(`/consultations/${c.id}/end-dictation`, { method: "POST" });
        setConsult(r.consultation); setRx(r.prescription); if (r.prescription) setTab("rx");
        const v = await api<{ utterances: Utterance[] }>(`/consultations/${c.id}`); setUtts(v.utterances);
      } catch (e) { notify((e as Error).message); }
    })(),
    runDemo: () => void runDemo(),
    openRx: () => setTab("rx"),
  };

  // ------------------------------------------------------------ render
  if (!booted) return <div className="login"><LoaderCircle className="spin" size={26} color="var(--accent)" /></div>;
  if (!me) {
    const guest = async () => {
      const r = await api<{ access_token: string }>("/auth/demo", { method: "POST" });
      setToken(r.access_token);
      if (location.hash) history.replaceState(null, "", location.pathname);
      await afterLogin();
    };
    const guestOn = status ? (status.guest_login ?? status.auth_mode === "demo") : true;
    if (!loginOpen) {
      return <Landing appName={APP_NAME} guest={guestOn} onGuest={guest} onLogin={() => { location.hash = "login"; }} />;
    }
    return <Login status={status} appName={APP_NAME} sb={sb} guest={guestOn} onDemo={guest}
      onBack={() => { history.replaceState(null, "", location.pathname); setLoginOpen(false); }}
      onToken={async (t) => { setToken(t); history.replaceState(null, "", location.pathname); await afterLogin(); }} />;
  }

  const stateIdx = consult ? ORDER.indexOf(consult.state === "printed" ? "approved" : consult.state === "created" ? "intake" : consult.state) : -1;
  const reds = rx ? rx.flags.filter((f) => f.severity === "red").length : 0;
  const title = consult?.patient_name
    ? `${consult.patient_name}${consult.patient_age != null ? `, ${consult.patient_age}` : ""}${consult.patient_sex ? ` ${consult.patient_sex[0].toUpperCase()}` : ""}`
    : consult ? "New patient" : "No patient open";

  return (
    <div className="shell">
      {navOpen && <div className="scrim" onClick={() => setNavOpen(false)} aria-hidden="true" />}
      <Rail appName={APP_NAME} me={me} recent={recent} currentId={consult?.id ?? null} view={view} open={navOpen} onClose={() => setNavOpen(false)}
            onNew={() => void newConsult()} onOpen={(id) => void openConsult(id).catch((e) => notify((e as Error).message))}
            onProfile={() => setView("profile")}
            onLogout={async () => { await recRef.current?.stop(); if (sb) await sb.auth.signOut(); setToken(null); safeSet("sf_consult", null); location.reload(); }} />
      <main className="main">
        <div className="topbar">
          <button className="btn ghost sm" onClick={() => setNavOpen(true)} aria-label="Open menu" aria-expanded={navOpen}><Menu size={18} /></button>
          <b>{APP_NAME}</b>
          <span className="spacer" />
          <button className="btn sm" onClick={() => void newConsult()}><Plus size={15} />New patient</button>
        </div>
        {status && status.messages.length > 0 && bannerOpen && (
          <div className="banner" role="status">
            <Info size={16} style={{ flex: "none", marginTop: 2 }} />
            <div><b>{status.demo_mode ? "Demo mode." : "Heads up."}</b> {status.messages[0]}
              {status.messages.length > 1 && (
                <details><summary style={{ cursor: "pointer" }}>{status.messages.length - 1} more {status.messages.length === 2 ? "note" : "notes"}</summary>
                  <ul>{status.messages.slice(1).map((m) => <li key={m}>{m}</li>)}</ul></details>
              )}</div>
            <button className="btn ghost sm" onClick={() => setBannerOpen(false)} aria-label="Dismiss"><X size={15} /></button>
          </div>
        )}

        {view === "profile" ? (
          <>
            <header className="phead" style={{ paddingBottom: 16 }}><div className="phead-row"><h1>Profile &amp; voice</h1></div></header>
            <div className="scroll"><ProfileView me={me} status={status} onSaved={setMe} notify={notify} /></div>
          </>
        ) : !consult ? (
          <div className="scroll">
            <div className="home">
              <div className="login-card">
                <div className="brand-row"><Mic size={22} className="brand-icon" /><h1>Start the next consult</h1></div>
                <p>Open a new patient and press Record once. Read the token and details, talk with the patient, then say <b>“Saathi, prescription”</b> and dictate.</p>
                <div className="row">
                  <button className="btn primary lg" onClick={() => void newConsult()}>New patient</button>
                  <button className="btn lg" onClick={() => void runDemo()} disabled={demoRunning}>Run demo consult</button>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <>
            <header className="phead">
              <div className="phead-row">
                <h1>{title}</h1>
                <span className="meta num">{consult.token ? `Token ${consult.token}` : "Token not set"}</span>
                <span className="spacer" />
                {consult.state !== "cancelled" && stateIdx > 0 && (
                  <span className="step-compact num" aria-hidden="true">
                    <span className="dot">{stateIdx}/{STEPS.length}</span>{STEPS[stateIdx - 1]?.label}
                  </span>
                )}
                {consult.state === "cancelled" ? <span className="badge">Cancelled</span> : (
                  <ol className="stepper" aria-label="Consult progress">
                    {STEPS.map((s, i) => {
                      const idx = ORDER.indexOf(s.key);
                      const cls = idx < stateIdx ? "done" : idx === stateIdx ? "now" : "";
                      return <li key={s.key} className={`step ${cls}`} aria-current={cls === "now" ? "step" : undefined}><span className="dot num">{i + 1}</span>{s.label}</li>;
                    })}
                  </ol>
                )}
              </div>
              <div className="tabs" role="tablist">
                <button role="tab" className="tab" aria-selected={tab === "consult"} onClick={() => setTab("consult")}><Mic size={15} />Consult</button>
                <button role="tab" className="tab" aria-selected={tab === "rx"} disabled={!rx} onClick={() => setTab("rx")} style={!rx ? { opacity: 0.5 } : undefined}>
                  <FileText size={15} />Prescription
                  {rx && <span className={`badge ${rx.status === "approved" ? "green" : reds ? "red" : "amber"} num`}>{rx.status === "approved" ? "Approved" : reds ? `${reds} blocking` : `v${rx.version}`}</span>}
                </button>
              </div>
            </header>
            <div className="scroll">
              {tab === "rx" && rx ? (
                <ReviewView consult={consult} rx={rx} notify={notify}
                  onSaved={(r) => { setRx(r); setConsult(r.consultation); }}
                  onApproved={(r) => { setRx(r); setConsult(r.consultation); notify("Approved. Print both copies and sign the doctor copy."); void loadRecent(); }} />
              ) : (
                <ConsultView consult={consult} utts={utts} queue={queue} mic={mic} demoRunning={demoRunning} hasRx={!!rx}
                             sttReal={!!status?.providers.stt?.real} act={act} />
              )}
            </div>
          </>
        )}
      </main>
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}
