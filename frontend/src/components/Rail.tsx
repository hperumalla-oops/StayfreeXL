import { LogOut, Mic, Plus, Settings2, X } from "lucide-react";
import type { Consultation, Doctor } from "../types";
import { initials, shortTime } from "./ui";

const STATE_LABEL: Record<string, string> = {
  created: "New", intake: "Intake", conversation: "Conversation", prescription: "Dictating",
  review: "In review", approved: "Approved", printed: "Printed", cancelled: "Cancelled",
};

export function Rail({ appName, me, recent, currentId, view, open, onClose, onNew, onOpen, onProfile, onLogout }: {
  appName: string; me: Doctor; recent: Consultation[]; currentId: string | null; view: string; open: boolean; onClose: () => void;
  onNew: () => void; onOpen: (id: string) => void; onProfile: () => void; onLogout: () => void;
}) {
  return (
    <nav className={`rail ${open ? "open" : ""}`} aria-label="Main">
      <div className="rail-brand">
        <div className="mark"><Mic size={17} /></div>
        <div><b>{appName}</b><span>OPD prescriptions</span></div>
        <button className="btn ghost sm rail-close" onClick={onClose} aria-label="Close menu"><X size={17} /></button>
      </div>
      <div className="rail-section">
        <button className="btn primary block" onClick={onNew}><Plus size={16} />New patient</button>
      </div>
      <div className="rail-label">Today's consults</div>
      <div className="recent">
        {recent.length === 0 && <p className="hint" style={{ padding: "4px 10px" }}>No consults yet.</p>}
        {recent.map((c) => (
          <button key={c.id} className="recent-item" aria-current={view === "consult" && c.id === currentId}
                  onClick={() => { onOpen(c.id); onClose(); }}>
            <b>{c.patient_name || "Unnamed patient"}{c.token ? ` · ${c.token}` : ""}</b>
            <span className="num">{shortTime(c.created_at)} · {STATE_LABEL[c.state] ?? c.state}</span>
          </button>
        ))}
      </div>
      <div className="rail-section" style={{ borderTop: "1px solid var(--line)", paddingTop: 8 }}>
        <button className="rail-item" aria-current={view === "profile"} onClick={onProfile}><Settings2 size={16} />Profile &amp; voice</button>
      </div>
      <div className="rail-foot">
        <div className="avatar">{initials(me.name)}</div>
        <div className="who"><b>{me.name || me.email || "Doctor"}</b><span>{me.registration_number || "Registration not set"}</span></div>
        <button className="btn ghost sm" onClick={onLogout} aria-label="Sign out" title="Sign out"><LogOut size={15} /></button>
      </div>
    </nav>
  );
}
