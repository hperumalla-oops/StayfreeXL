-- Supabase-only additions. Apply manually in the Supabase SQL editor AFTER 0001_init.sql.
-- Never applied by the app.

-- 1. Create a doctors row for every new auth user (doctors.id = auth.users.id).
CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
  INSERT INTO public.doctors (id, email, name)
  VALUES (NEW.id, NEW.email, COALESCE(NEW.raw_user_meta_data->>'name', split_part(NEW.email, '@', 1)))
  ON CONFLICT (id) DO NOTHING;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_auth_user();

-- 2. Row level security. The backend connects with the database password (bypasses RLS)
--    and filters every query by doctor id itself. RLS protects direct browser access.
ALTER TABLE public.doctors         ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.voice_profiles  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consultations   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.utterances      ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.prescriptions   ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.drugs           ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.phrases         ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs            ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_log       ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS doctors_self ON public.doctors;
CREATE POLICY doctors_self ON public.doctors
  FOR ALL TO authenticated USING (id = auth.uid()) WITH CHECK (id = auth.uid());

DROP POLICY IF EXISTS voice_profiles_self ON public.voice_profiles;
CREATE POLICY voice_profiles_self ON public.voice_profiles
  FOR ALL TO authenticated USING (doctor_id = auth.uid()) WITH CHECK (doctor_id = auth.uid());

DROP POLICY IF EXISTS consultations_self ON public.consultations;
CREATE POLICY consultations_self ON public.consultations
  FOR ALL TO authenticated USING (doctor_id = auth.uid()) WITH CHECK (doctor_id = auth.uid());

DROP POLICY IF EXISTS utterances_self ON public.utterances;
CREATE POLICY utterances_self ON public.utterances
  FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM public.consultations c WHERE c.id = consultation_id AND c.doctor_id = auth.uid()))
  WITH CHECK (EXISTS (SELECT 1 FROM public.consultations c WHERE c.id = consultation_id AND c.doctor_id = auth.uid()));

DROP POLICY IF EXISTS prescriptions_self ON public.prescriptions;
CREATE POLICY prescriptions_self ON public.prescriptions
  FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM public.consultations c WHERE c.id = consultation_id AND c.doctor_id = auth.uid()))
  WITH CHECK (EXISTS (SELECT 1 FROM public.consultations c WHERE c.id = consultation_id AND c.doctor_id = auth.uid()));

-- Reference data is readable by any signed-in user; writes go through the backend only.
DROP POLICY IF EXISTS drugs_read ON public.drugs;
CREATE POLICY drugs_read ON public.drugs FOR SELECT TO authenticated USING (true);
DROP POLICY IF EXISTS phrases_read ON public.phrases;
CREATE POLICY phrases_read ON public.phrases FOR SELECT TO authenticated USING (true);
-- jobs, audit_log, schema_migrations: no policies => no browser access.

-- 3. Private storage buckets.
INSERT INTO storage.buckets (id, name, public) VALUES
  ('audio-segments', 'audio-segments', false),
  ('enrollment', 'enrollment', false),
  ('patient-audio', 'patient-audio', false)
ON CONFLICT (id) DO NOTHING;
