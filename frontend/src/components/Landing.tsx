import {
  ArrowRight, AudioLines, BadgeCheck, Check, CircleAlert, FileCheck2, Languages, LoaderCircle, Mic, Moon, Pause, Play,
  RotateCcw, ShieldCheck, Sun, Sunrise, Sunset, Type,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import "../landing.css";

/* --------------------------------------------------------------------------------------------
 * The replay: the synthetic demo consult (data/demo_consult.json) and what it prints.
 * Each step lands one transcript event and may fill lines on the two copies.
 * ------------------------------------------------------------------------------------------ */
type Who = "doctor" | "patient";
type Ev = { who: Who; text: string; lang: "en" | "kn"; dict?: boolean } | { cue: string };
const EVENTS: Ev[] = [
  { who: "doctor", lang: "en", text: "Token 42, Ramesh Kumar, 50, male." },
  { who: "patient", lang: "kn", text: "ನಮಸ್ಕಾರ ಡಾಕ್ಟರ್, ನನಗೆ ಎರಡು ವಾರದಿಂದ ತಲೆನೋವು ಇದೆ." },
  { who: "doctor", lang: "kn", text: "ಸಕ್ಕರೆ ಕಾಯಿಲೆ ಇದೆಯಾ? ಯಾವ ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳುತ್ತಿದ್ದೀರಾ?" },
  { who: "patient", lang: "kn", text: "ಹೌದು, ಸಕ್ಕರೆ ಇದೆ. ಈಗ ಯಾವ ಮಾತ್ರೆಯನ್ನೂ ತೆಗೆದುಕೊಳ್ಳುತ್ತಿಲ್ಲ." },
  { cue: "Saathi, prescription · dictation started" },
  { who: "doctor", lang: "en", dict: true, text: "BP 140 by 90. Diagnosis hypertension with type 2 diabetes." },
  { who: "doctor", lang: "en", dict: true, text: "Start Amlo 5 OD after breakfast, Metformin 500 BD after food for 30 days." },
  { who: "doctor", lang: "en", dict: true, text: "Dolo 650 SOS for headache, max 3 a day." },
  { who: "doctor", lang: "en", dict: true, text: "Avoid salt, walk daily. Review after two weeks." },
  { cue: "Saathi, done · prescription checked" },
];
// Step at which each part of the copies appears (index into EVENTS, 1-based count of landed events).
const AT = { header: 1, lang: 2, vitals: 6, meds: 7, sos: 8, advice: 9, checked: 10, approved: 11 };
const LAST = 12; // a held beat on the approved state before looping
const FIRST = 7; // open mid-consult: dictation under way and the first medicines already inked

const MEDS = [
  { name: "Amlo 5", strength: "5 mg", sched: "1-0-0-0", food: "After food", days: "–", slots: [1, 0, 0, 0], kn: "ಊಟದ ನಂತರ", knDays: "", at: AT.meds },
  { name: "Metformin 500", strength: "500 mg", sched: "1-0-0-1", food: "After food", days: "30", slots: [1, 0, 0, 1], kn: "ಊಟದ ನಂತರ", knDays: "30 ದಿನಗಳ ಕಾಲ", at: AT.meds },
  { name: "Dolo 650", strength: "650 mg", sched: "SOS, max 3/day", food: "–", days: "–", slots: null, kn: "ಅಗತ್ಯವಿದ್ದಾಗ ಮಾತ್ರ, ದಿನಕ್ಕೆ ಗರಿಷ್ಠ 3 ಬಾರಿ", knDays: "", at: AT.sos },
] as const;
const SLOT_ICONS = [Sunrise, Sun, Sunset, Moon];
const SLOT_NAMES = ["Morning", "Afternoon", "Evening", "Night"];

function useReplay() {
  const reduced = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const [step, setStep] = useState(reduced ? LAST : FIRST);
  const [playing, setPlaying] = useState(!reduced);
  useEffect(() => {
    if (!playing) return;
    const delay = step >= LAST ? 4200 : step === AT.checked ? 1500 : 1250;
    const id = window.setTimeout(() => setStep((s) => (s >= LAST ? 1 : s + 1)), delay);
    return () => window.clearTimeout(id);
  }, [step, playing]);
  return { step, playing, setPlaying, restart: () => { setStep(1); setPlaying(true); } };
}

function Desk() {
  const { step, playing, setPlaying, restart } = useReplay();
  const shown = EVENTS.slice(0, Math.min(step, EVENTS.length));
  const on = (k: number) => step >= k;
  const now = (k: number) => step === k;
  const recording = step > 0 && step < AT.checked;
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.scrollTo({ top: ref.current.scrollHeight, behavior: "smooth" }); }, [step]);

  return (
    <div className="desk" aria-label="Replay of a synthetic demo consult">
      <section className="desk-tr" aria-label="Live consult transcript">
        <header className="desk-h">
          <span>Live consult</span>
          {recording ? <span className="desk-live"><span className="pulse" />Recording</span>
            : on(AT.checked) ? <span className="desk-done"><Check size={14} />Done</span> : <span>Ready</span>}
        </header>
        <div className="desk-turns" ref={ref} aria-live="off">
          {shown.map((e, i) => "cue" in e ? (
            <div key={i} className="l-cue"><AudioLines size={14} />{e.cue}</div>
          ) : (
            <div key={i} className={`l-turn ${e.who} ${e.dict ? "dict" : ""}`}>
              <span className={`l-who ${e.who}`}>{e.who === "doctor" ? "Doctor" : "Patient"}</span>
              <span className={e.lang === "kn" ? "l-kn" : ""} lang={e.lang}>{e.text}</span>
              {e.who === "patient" && <span className="l-chip">KN</span>}
            </div>
          ))}
        </div>
        <footer className={`desk-f ${now(AT.lang) ? "now" : ""}`}>
          {on(AT.lang)
            ? <span className="l-lang"><BadgeCheck size={15} /><span lang="kn" className="l-kn">ಹೌದು, ಕನ್ನಡ</span> Kannada confirmed by the patient</span>
            : <span className="muted">Patient language: listening…</span>}
        </footer>
      </section>

      <section className="desk-sheets" aria-label="The two printed copies">
        <header className="desk-h">
          <span>Printed copies</span>
          <span className="desk-ctl">
            {on(AT.approved) ? <span className="l-ok"><BadgeCheck size={14} />Approved · v1</span>
              : on(AT.checked) ? <span className="l-warn"><CircleAlert size={14} />1 warning</span>
              : on(AT.vitals) ? <span className="muted"><LoaderCircle size={13} className="spin" />Drafting</span> : <span className="muted">Waiting</span>}
            <button className="l-icon-btn" onClick={() => setPlaying(!playing)} aria-label={playing ? "Pause replay" : "Play replay"}>
              {playing ? <Pause size={14} /> : <Play size={14} />}
            </button>
            <button className="l-icon-btn" onClick={restart} aria-label="Replay from the start"><RotateCcw size={14} /></button>
          </span>
        </header>
        <div className="tray">
          {/* Doctor copy */}
          <article className="paper" aria-label="Doctor copy">
            <div className="p-head">
              <div><b>District Government Hospital</b><span>General Medicine OPD</span></div>
              <div className="p-right"><b>Dr. Asha Rao</b><span>Reg. KMC-1234</span></div>
            </div>
            <div className={`p-line ${on(AT.header) ? "in" : ""} ${now(AT.header) ? "now" : ""}`}>
              <span><em>Patient</em> Ramesh Kumar · 50 M</span><span><em>Token</em> 42</span>
            </div>
            <div className={`p-line ${on(AT.vitals) ? "in" : ""} ${now(AT.vitals) ? "now" : ""}`}>
              <span><em>BP</em> 140/90 mmHg</span><span><em>Dx</em> Hypertension with type 2 diabetes</span>
            </div>
            <div className="p-rx">Rx</div>
            <table className="p-table">
              <thead><tr><th>Medicine</th><th className="c-str">Strength</th><th>M-A-E-N</th><th className="c-food">Food</th><th>Days</th></tr></thead>
              <tbody>
                {MEDS.map((m) => (
                  <tr key={m.name} className={`${on(m.at) ? "in" : ""} ${now(m.at) ? "now" : ""} ${m.name === "Amlo 5" && on(AT.checked) && !on(AT.approved) ? "warn" : ""}`}>
                    <td><b>{m.name}</b></td><td className="c-str">{m.strength}</td><td className="num">{m.sched}</td><td className="c-food">{m.food}</td><td className="num">{m.days}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className={`p-line ${on(AT.advice) ? "in" : ""} ${now(AT.advice) ? "now" : ""}`}>
              <span><em>Advice</em> Avoid salt · Walk daily</span><span><em>Review</em> in 2 weeks</span>
            </div>
            {on(AT.checked) && (
              <div className="p-flag"><CircleAlert size={13} />
                {on(AT.approved) ? "Amlo 5: duration not stated. Acknowledged by the doctor." : "Amlo 5: duration not stated. Needs the doctor's tick."}
              </div>
            )}
            <div className={`p-foot ${on(AT.approved) ? "in" : ""}`}><span>Approved version 1</span><span className="num">ref: c91edf7d</span></div>
          </article>

          {/* Patient copy */}
          <article className="paper patient" aria-label="Patient copy in Kannada" lang="kn">
            <div className={`p-head pk ${on(AT.lang) ? "" : "faint"}`}>
              <div><b lang="en">Token 42 · Ramesh Kumar</b><span className="l-kn">ನಿಮ್ಮ ಔಷಧಿಗಳು</span></div>
              <span className="p-langtag">ಕನ್ನಡ</span>
            </div>
            {MEDS.map((m) => (
              <div key={m.name} className={`pk-med ${on(m.at) ? "in" : ""} ${now(m.at) ? "now" : ""}`}>
                <b lang="en">{m.name}</b>
                {m.slots ? (
                  <span className="pk-icons" aria-label={`Take: ${m.slots.map((s, i) => (s ? SLOT_NAMES[i] : null)).filter(Boolean).join(", ")}`}>
                    {SLOT_ICONS.map((Icon, i) => <i key={i} className={m.slots![i] ? "on" : ""}><Icon size={13} /><span className="num">{m.slots![i]}</span></i>)}
                  </span>
                ) : <span className="pk-soschip num" lang="en">SOS ≤3</span>}
                <span className="pk-sub l-kn">{m.kn}{m.knDays ? ` · ${m.knDays}` : ""}</span>
              </div>
            ))}
            <div className={`pk-adv ${on(AT.advice) ? "in" : ""} ${now(AT.advice) ? "now" : ""}`}>
              <span className="l-kn">ಸಲಹೆಗಳು</span>
              <p className="l-kn">ಉಪ್ಪು ಕಡಿಮೆ ತಿನ್ನಿ · ಪ್ರತಿದಿನ ನಡೆಯಿರಿ</p>
              <p className="l-kn"><span className="num" lang="en">14-12-2026</span> ರಂದು ಮತ್ತೆ ಬನ್ನಿ</p>
            </div>
            <div className={`p-draft ${on(AT.approved) ? "in" : ""}`} lang="en"><ShieldCheck size={13} />DRAFT: phrases await a native speaker's check</div>
          </article>
        </div>
        <p className="tray-cap">Synthetic demo consult. Drug names print exactly as the doctor said them.</p>
      </section>
    </div>
  );
}

/* -------------------------------------------------------------------------------------------- */

export function Landing({ appName, guest, onGuest, onLogin }: {
  appName: string; guest: boolean; onGuest: () => Promise<void>; onLogin: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  async function go() {
    setBusy(true); setErr(null);
    try { await onGuest(); } catch (e) { setErr((e as Error).message); setBusy(false); }
  }
  const Guest = ({ big }: { big?: boolean }) => guest ? (
    <button className={`btn primary ${big ? "lg" : ""}`} onClick={() => void go()} disabled={busy}>
      {busy ? <LoaderCircle size={16} className="spin" /> : null}
      {big ? "Continue as guest doctor" : <><span className="l-full">Continue as guest doctor</span><span className="l-short">Guest doctor</span></>}
      {big && <ArrowRight size={17} />}
    </button>
  ) : null;

  return (
    <div className="landing">
      <nav className="l-nav" aria-label="Site">
        <a className="l-brand" href="#top"><span className="mark"><Mic size={16} /></span>{appName}</a>
        <div className="l-links"><a href="#how">How it works</a><a href="#safety">Safety</a><a href="#review">Review</a></div>
        <span className="spacer" />
        <button className="btn" onClick={onLogin}>Log in</button>
        <Guest />
      </nav>

      <header className="l-hero" id="top">
        <div className="l-hero-text">
          <h1>Speak the consult once. Get a checked prescription in the patient's language.</h1>
          <div className="l-hero-cta"><Guest big />{err && <p className="err" role="status">{err}</p>}</div>
          <div className="l-hero-side">
            <p>Saathi listens to the OPD consult, drafts the prescription, flags anything that needs a second look, and prints a patient copy that no machine translated.</p>
            {err && <p className="err" role="status">{err}</p>}
          </div>
        </div>
        <Desk />
        <p className="l-hero-after">Saathi listens to the OPD consult, drafts the prescription, flags anything that needs a second look, and prints a patient copy that no machine translated.</p>
      </header>

      <main>
        <section className="l-sec" id="how">
          <h2>One recording. Three moments the doctor controls.</h2>
          <ol className="l-steps">
            <li><span className="dot num">1</span><h3>Record the consult</h3>
              <p>Tick consent and press Record once. Saathi transcribes each turn, tells the doctor's voice from the patient's, and detects the patient's language. The patient taps once to confirm it.</p></li>
            <li><span className="dot num">2</span><h3>Say “Saathi, prescription”</h3>
              <p>Dictate the way you would write it: <q>Metformin 500 BD after food for 30 days.</q> Saathi structures each line and matches every drug against the catalog.</p></li>
            <li><span className="dot num">3</span><h3>Review, approve, print</h3>
              <p>Doses are checked against daily limits. A red issue blocks approval; an amber one needs a tick. Approve, and both copies print with a reference code.</p></li>
          </ol>
        </section>

        <section className="l-sec l-split" id="safety">
          <div>
            <h2>A patient copy the doctor can check without reading Kannada.</h2>
            <ul className="l-points">
              <li><Languages size={20} /><div><b>No machine translation, ever</b><p>Every line on the patient copy comes from a phrase library that native speakers verify. An unverified phrase prints with a DRAFT mark.</p></div></li>
              <li><Type size={20} /><div><b>Drug names exactly as said</b><p>The pharmacist sees what the doctor prescribed, not a model's guess at it.</p></div></li>
              <li><Sun size={20} /><div><b>Icons and digits carry the dose</b><p>Morning, afternoon, evening and night icons, numbers and dates read the same in any language, so the doctor can check them at a glance.</p></div></li>
              <li><FileCheck2 size={20} /><div><b>The model only extracts</b><p>Deterministic code validates every field it returns. Nothing reaches paper until the doctor approves it.</p></div></li>
            </ul>
          </div>
          <figure className="l-shot paper-shot">
            <img src="/landing/patient-copy.webp" alt="The printed patient copy in Kannada, with dosing icons for each medicine" loading="lazy" width={1640} height={1740} />
            <figcaption>The real printed patient copy from the demo consult. The DRAFT mark stays until native speakers verify these phrases.</figcaption>
          </figure>
        </section>

        <section className="l-sec" id="review">
          <h2>Nothing prints until the doctor approves it.</h2>
          <p className="l-lede">The review screen puts every medicine, warning and the live patient copy side by side. Fix a line and every check runs again.</p>
          <figure className="l-shot wide">
            <picture>
              <source media="(max-width: 860px)" srcSet="/landing/review-approve.webp" width={900} height={760} />
              <img src="/landing/review.webp" alt="The review screen: vitals, medicines with a missing-duration warning, and the approval panel" loading="lazy" width={2880} height={1800} />
            </picture>
            <figcaption className="l-mobile-only">The approval panel: every warning needs a tick before the doctor can approve.</figcaption>
          </figure>
          <dl className="l-facts">
            <div><dt>Languages</dt><dd>Kannada, Telugu, Hindi and English</dd></div>
            <div><dt>On the desk</dt><dd>One shared laptop or tablet; the patient touches it once</dd></div>
            <div><dt>Voice ID</dt><dd>Three ten-second clips, and the doctor's turns label themselves</dd></div>
            <div><dt>To run it</dt><dd><code>docker compose up</code>, no API keys needed for the demo</dd></div>
          </dl>
        </section>

        <section className="l-close">
          <h2>Try it on the demo consult.</h2>
          <p>Continue as the guest doctor and press <b>Run demo consult</b>. It takes about a minute.</p>
          <div className="l-close-cta"><Guest big /><button className="btn lg" onClick={onLogin}>Log in</button></div>
        </section>
      </main>
      <footer className="l-foot"><span>{appName}</span><span>Demo data is synthetic. Validate locally before clinical use.</span></footer>
    </div>
  );
}
