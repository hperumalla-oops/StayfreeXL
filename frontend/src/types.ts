export type Speaker = "doctor" | "patient" | "unknown";
export type Lang = "kn" | "te" | "hi" | "en";
export type State = "created" | "intake" | "conversation" | "prescription" | "review" | "approved" | "printed" | "cancelled";

export interface Consultation {
  id: string;
  state: State;
  token: string | null;
  patient_name: string | null;
  patient_age: number | null;
  patient_sex: "male" | "female" | "other" | null;
  patient_language: Lang | null;
  language_detected: Lang | null;
  language_confirmed: boolean;
  recording_consent: boolean;
  next_audio_seq: number;
  dictation_started_at: string | null;
  approved_at: string | null;
  created_at: string | null;
}

export interface Utterance {
  id: string;
  seq: number | null;
  ordinal: number;
  source: "audio" | "text";
  speaker: Speaker;
  speaker_score: number | null;
  speaker_corrected: boolean;
  start_ms: number | null;
  end_ms: number | null;
  transcript: string | null;
  language: Lang | null;
  stt_status: "pending" | "ok" | "failed" | "dropped" | "skipped";
  stt_error: string | null;
  mode: State | null;
  dictation_text: string | null;
}

export interface Schedule { morning: number; afternoon: number; evening: number; night: number }
export type Food = "before" | "after" | "with" | "any" | "unspecified";

export interface Medicine {
  raw_text: string;
  name_as_spoken: string;
  catalog_id: string | null;
  strength: string | null;
  form: string | null;
  dose_quantity: string;
  schedule: Schedule;
  as_needed: boolean;
  max_per_day: number | null;
  food: Food;
  duration_days: number | null;
  route: string | null;
  schedule_assumed: boolean;
}

export interface AdviceItem { raw_text: string; library_key: string | null; patient_copy: "auto" | "omit" | "english" }
export interface Vitals {
  bp_systolic: number | null; bp_diastolic: number | null; pulse: number | null;
  temp: number | null; spo2: number | null; weight: number | null;
}
export interface FollowUp { in_days: number | null; date: string | null; raw_text: string }
export interface Prescription { vitals: Vitals; diagnosis: string | null; medicines: Medicine[]; advice: AdviceItem[]; follow_up: FollowUp | null }

export interface Suggestion { catalog_id?: string; name?: string; generic_name?: string; score?: number; value?: string }
export interface Flag { id: string; severity: "red" | "amber"; field: string; message: string; suggestions: Suggestion[] }

export interface RxRow {
  id: string;
  version: number;
  status: "draft" | "approved" | "superseded";
  structured: Prescription;
  flags: Flag[];
  patient_language: Lang;
  patient_text: string | null;
  has_draft_phrases: boolean;
  content_hash: string | null;
  acknowledged_flags: string[];
  extraction_provider: string | null;
  approved_at: string | null;
  tts_status: string | null;
  has_audio: boolean;
}

export interface Event { type: "mode_changed" | "intake_extracted" | "language_detected" | "prescription_ready" | "error"; [k: string]: unknown }
export interface TurnResult { utterance?: Utterance; events?: Event[]; consultation?: Consultation }

export interface ProviderInfo { name: string; real: boolean; detail: string; loaded?: boolean }
export interface Status {
  app_name: string;
  demo_mode: boolean;
  auth_mode: "demo" | "supabase";
  guest_login?: boolean;
  database: string;
  providers: Record<string, ProviderInfo>;
  phrase_library: Record<string, { verified: number; draft: number }>;
  messages: string[];
  supabase: { url: string; anon_key: string } | null;
}

export interface Doctor {
  id: string; email: string | null; name: string | null; registration_number: string | null;
  hospital: string | null; department: string | null; is_admin: boolean;
}

export interface AdvicePhrase { key: string; english: string; text: string | null; status: string }

export const LANGS: Record<Lang, { name: string; native: string; yes: string }> = {
  kn: { name: "Kannada", native: "ಕನ್ನಡ", yes: "ಹೌದು, ಕನ್ನಡ" },
  te: { name: "Telugu", native: "తెలుగు", yes: "అవును, తెలుగు" },
  hi: { name: "Hindi", native: "हिन्दी", yes: "हाँ, हिन्दी" },
  en: { name: "English", native: "English", yes: "Yes, English" },
};
