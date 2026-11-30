import { OctagonAlert, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { Flag, Suggestion } from "../types";

export function Card({ title, aside, children, className = "", footer }: {
  title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; footer?: ReactNode;
}) {
  return (
    <section className={`card ${className}`}>
      {title !== undefined && (
        <header className="card-h">
          <h2>{title}</h2>
          {aside && <div className="aside">{aside}</div>}
        </header>
      )}
      {children}
      {footer}
    </section>
  );
}

export function FlagBox({ flag, onSuggestion }: { flag: Flag; onSuggestion?: (s: Suggestion) => void }) {
  const Icon = flag.severity === "red" ? OctagonAlert : TriangleAlert;
  const chips = flag.suggestions.filter((s) => s.catalog_id || s.value);
  return (
    <div className={`flag ${flag.severity}`} role={flag.severity === "red" ? "alert" : undefined}>
      <Icon size={16} aria-label={flag.severity === "red" ? "Blocking" : "Warning"} />
      <div>
        {flag.message}
        {chips.length > 0 && onSuggestion && (
          <div className="chips">
            {chips.map((s, i) => (
              <button type="button" className="chip" key={i} onClick={() => onSuggestion(s)}>
                {s.name ?? s.value}
                {s.generic_name && <small>{s.generic_name}</small>}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export function initials(name: string | null | undefined) {
  const parts = (name || "Dr").replace(/^dr\.?\s*/i, "").split(/\s+/).filter(Boolean);
  return (parts[0]?.[0] ?? "D").toUpperCase() + (parts[1]?.[0] ?? "").toUpperCase();
}

export function timecode(ms: number | null) {
  if (ms == null) return "";
  const s = Math.floor(ms / 1000);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

export function shortTime(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  const today = new Date();
  const sameDay = d.toDateString() === today.toDateString();
  return sameDay
    ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleDateString([], { day: "2-digit", month: "short" });
}
