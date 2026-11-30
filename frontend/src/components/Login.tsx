import { ArrowLeft, Info, LoaderCircle, Mic } from "lucide-react";
import { useState } from "react";
import type { Status } from "../types";

export interface SupabaseClient {
  auth: {
    signInWithPassword(c: { email: string; password: string }): Promise<{ data: { session: { access_token: string } | null }; error: { message: string } | null }>;
    signUp(c: { email: string; password: string }): Promise<{ data: { session: { access_token: string } | null }; error: { message: string } | null }>;
  };
}

export function Login({ status, appName, sb, guest, onDemo, onBack, onToken }: {
  status: Status | null; appName: string; sb: SupabaseClient | null; guest: boolean;
  onDemo: () => Promise<void>; onBack: () => void; onToken: (t: string) => Promise<void>;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const supabase = status?.auth_mode === "supabase";

  async function run(fn: () => Promise<void>) {
    setBusy(true); setMsg(null);
    try { await fn(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  }

  return (
    <div className="login">
      <button className="btn ghost login-back" onClick={onBack}><ArrowLeft size={16} />Back to {appName}</button>
      <div className="login-card">
        <div className="brand-row"><Mic size={22} className="brand-icon" /><h1>{appName}</h1></div>
        <p>Record the consult once. Saathi turns the doctor's dictation into a checked prescription and a patient copy in the patient's own language.</p>
        {status?.demo_mode && (
          <p className="note"><Info size={16} /><span>Demo mode: no API keys are set, so transcription and extraction run on built-in rules. The full flow still works with <b>Run demo consult</b>.</span></p>
        )}
        {supabase ? (
          <form className="stack" onSubmit={(e) => { e.preventDefault(); void run(async () => {
            if (!sb) throw new Error("Sign-in is still loading. Try again in a moment.");
            if (mode === "signup") {
              const { data, error } = await sb.auth.signUp({ email, password });
              if (error) throw new Error(error.message);
              if (data.session) { await onToken(data.session.access_token); return; }
              setMode("signin");
              setMsg("Account created. Open the link in your email to confirm it, then sign in here.");
              return;
            }
            const { data, error } = await sb.auth.signInWithPassword({ email, password });
            if (error) throw new Error(error.message);
            if (data.session) await onToken(data.session.access_token);
          }); }}>
            <div className="seg-tabs" role="tablist" aria-label="Account">
              <button type="button" role="tab" aria-selected={mode === "signin"} onClick={() => { setMode("signin"); setMsg(null); }}>Sign in</button>
              <button type="button" role="tab" aria-selected={mode === "signup"} onClick={() => { setMode("signup"); setMsg(null); }}>Create account</button>
            </div>
            <label className="field"><span>Email</span><input className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
            <label className="field"><span>Password</span><input className="input" type="password" minLength={mode === "signup" ? 6 : undefined}
              autoComplete={mode === "signup" ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
            {mode === "signup" && <p className="hint">After you sign in, you'll add your name and record three short voice clips so Saathi can tell your voice from the patient's.</p>}
            <button className="btn primary lg block" disabled={busy}>{busy && <LoaderCircle size={18} className="spin" />}{mode === "signup" ? "Create account" : "Sign in"}</button>
            {guest && <>
              <div className="or"><span>or</span></div>
              <button type="button" className="btn lg block" disabled={busy} onClick={() => void run(onDemo)}>Continue as guest doctor</button>
            </>}
          </form>
        ) : (
          <button className="btn primary lg block" disabled={busy || !status} onClick={() => void run(onDemo)}>
            {busy && <LoaderCircle size={18} className="spin" />}Continue as guest doctor
          </button>
        )}
        {msg && <p className={msg.startsWith("Account") ? "hint" : "err"} role="status">{msg}</p>}
      </div>
    </div>
  );
}
