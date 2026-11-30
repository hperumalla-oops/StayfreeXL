---
name: Stayfree XL
description: A calm clinical workspace where one Record tap turns an OPD consult into a verified, bilingual prescription.
colors:
  accent: "#0e7490"
  accent-hover: "#0b6079"
  accent-ink: "#0b5368"
  accent-soft: "#e8f4f7"
  accent-line: "#bfe0e8"
  doctor-tint: "#f3f9fb"
  patient: "#166534"
  patient-soft: "#effaf2"
  patient-line: "#b6e2c3"
  red: "#b42318"
  red-soft: "#fef3f2"
  red-line: "#f6c8c2"
  amber: "#93510b"
  amber-soft: "#fffaeb"
  amber-line: "#f5d79e"
  rec: "#d92d20"
  bg: "#f6f8fa"
  surface: "#ffffff"
  surface-2: "#f9fafb"
  ink: "#0f172a"
  ink-2: "#334155"
  ink-3: "#5b6577"
  line: "#e3e8ee"
  line-2: "#cdd5df"
  tray: "#e9edf2"
typography:
  display:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "clamp(28px, 4vw, 54px)"
    fontWeight: 650
    lineHeight: 1.06
    letterSpacing: "-0.03em"
  section:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, sans-serif"
    fontSize: "clamp(28px, 3vw, 38px)"
    fontWeight: 650
    lineHeight: 1.12
    letterSpacing: "-0.025em"
  lede:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.55
  headline:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "22px"
    fontWeight: 650
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.5
    letterSpacing: "-0.005em"
  transcript:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "Inter, Noto Sans Kannada, Noto Sans Telugu, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"cv11\", \"ss01\""
  control:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.5
  label:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 500
    lineHeight: 1.45
  meta:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.4
  script-confirm:
    fontFamily: "Noto Sans Kannada, Noto Sans Telugu, Inter, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1.25
rounded:
  sm: "8px"
  md: "12px"
  lg: "16px"
  paper: "3px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  card-x: "18px"
  gap: "20px"
  page: "24px"
  landing-gutter: "48px"
  section: "88px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    typography: "{typography.control}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "36px"
  button-secondary-hover:
    backgroundColor: "{colors.surface-2}"
  button-large:
    typography: "{typography.control}"
    rounded: "{rounded.sm}"
    padding: "0 20px"
    height: "48px"
  button-ghost:
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "30px"
  button-record:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
    height: "64px"
  button-record-live:
    backgroundColor: "{colors.rec}"
    textColor: "{colors.surface}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0 11px"
    height: "38px"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.md}"
    padding: "16px 18px"
  badge-accent:
    backgroundColor: "{colors.accent-soft}"
    textColor: "{colors.accent-ink}"
    typography: "{typography.meta}"
    rounded: "{rounded.pill}"
    height: "24px"
  badge-patient:
    backgroundColor: "{colors.patient-soft}"
    textColor: "{colors.patient}"
    typography: "{typography.meta}"
    rounded: "{rounded.pill}"
    height: "24px"
  flag-red:
    backgroundColor: "{colors.red-soft}"
    textColor: "{colors.red}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
  flag-amber:
    backgroundColor: "{colors.amber-soft}"
    textColor: "{colors.amber}"
    rounded: "{rounded.sm}"
    padding: "10px 12px"
  chip-suggestion:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.pill}"
    height: "28px"
  rail-item-active:
    backgroundColor: "{colors.accent-soft}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
  language-confirm:
    backgroundColor: "{colors.patient-soft}"
    textColor: "{colors.patient}"
    rounded: "{rounded.md}"
    padding: "16px"
  seg-tabs:
    backgroundColor: "{colors.surface-2}"
    rounded: "10px"
    padding: "4px"
  seg-tab-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "7px"
    height: "34px"
  desk:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    height: "620px"
  paper-tray:
    backgroundColor: "{colors.tray}"
    padding: "22px 26px 8px"
  paper-sheet:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.paper}"
    padding: "20px 20px 18px"
  step-dot:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.surface}"
    rounded: "{rounded.pill}"
    size: "36px"
---

# Design System: Stayfree XL

## Overview

**Creative North Star: "The Quiet Consult Desk"**

Stayfree XL is the category standard played straight: a calm clinical workspace at Stripe Dashboard craft, built for a high-volume government OPD where a doctor and patient share one laptop across a desk. White cards sit on a cool slate ground, separated by 1px hairlines and the faintest shadows. One deep teal carries every primary action and every "you are here" signal. Nothing is decorative, nothing is metaphorical, and there are no KPI tiles. The live consult is the centre of gravity, and state is never ambiguous.

Colour is semantic before it is aesthetic. Teal belongs to the doctor and the app (actions, selection, current step, doctor turns). Green belongs to the patient and their language. Red and amber appear only for flags, blocking states and the live recording. If you can see a colour, it means something.

Density is moderate and glanceable: 36-38px controls, a 17px transcript line that reads at arm's length, Kannada and Telugu script given its own self-hosted Noto faces and line height. Light theme only, because OPD rooms are bright.

The signed-out landing page is the same world at Persuade scale, not a second brand. It keeps the slate ground, hairlines, single teal and the patient's green, and changes only three things: headlines grow to a fluid display size, gutters widen to 48px, and the proof is the product itself, a looping replay of the demo consult (the desk) where transcript turns land on the left and the doctor and Kannada patient copies write themselves onto A4 paper on the right.

**Key Characteristics:**
- Light, flat-ish surfaces: white cards (12px radius) on slate #F6F8FA, 1px hairlines, quiet two-layer shadows.
- A single teal accent; green reserved for the patient; red/amber reserved for flags and recording.
- Inter for UI, Noto Sans Kannada/Telugu for script, tabular numerals everywhere numbers align.
- Sentence-case labels; no uppercase eyebrows, no decoration.
- One unmistakable primary action per view (Record, Approve, Print; Continue as guest doctor on the landing page).
- Landing page only: fluid display headlines (up to 54px) and A4 paper sheets with their own shadow on a #E9EDF2 tray.

## Colors

A cool slate neutral field with one deep teal voice and two reserved semantic families.

### Primary
- **Clinical Teal** (accent): primary buttons, the Record button at rest, the brand mark, the done/current stepper dots, the active tab underline, checkbox accent, and the focus outline. Hover deepens to **Deep Teal** (accent-hover).
- **Teal Ink** (accent-ink): text on teal-soft surfaces (active rail item, active tab label, current step, links, cue lines, suggestion chips).
- **Teal Wash** (accent-soft): selection backgrounds (active rail item, recent consult, avatar, dictation turns, the 4px halo around the current step).
- **Teal Hairline** (accent-line): borders of teal badges, doctor speaker pills and suggestion chips. Currently a literal in CSS, not a custom property.
- **Doctor Tint** (doctor-tint): row background of doctor turns in the transcript, so speaker is readable without reading the label. Literal in CSS.

### Secondary
- **Patient Green** (patient, patient-soft, patient-line): the patient's speaker pill, the detected-language badge (KN, TE), the language-confirm card and its 56px checkbox, the selected language segment, the "Approved" badge and approved box, and recorded-clip ticks in the voice profile.

### Tertiary (semantic status)
- **Blocking Red** (red, red-soft, red-line): red flags, which block approval; the "n blocking" tab badge; error text.
- **Warning Amber** (amber, amber-soft, amber-line): amber flags that need explicit acknowledgement, the demo-mode/heads-up banner, draft-phrase badges, the login key notice.
- **Recording Red** (rec): the live Record button, the audio level bars, the danger button. Brighter than Blocking Red because it signals live activity, not an error.

### Neutral
- **Slate Ground** (bg): the app background behind all cards.
- **Paper White** (surface): cards, rail, page header, inputs, top bar.
- **Mist** (surface-2): hover fills, card sub-headers (medicine table head, composer, cue rows), disabled inputs.
- **Slate Ink** (ink): headings, transcript text, input values.
- **Slate 700** (ink-2): secondary text, field labels, ghost buttons.
- **Slate Muted** (ink-3): meta, hints, timestamps, inactive tabs and steps. Holds 4.5:1 on white.
- **Hairline** (line): every card border and row divider. **Control Line** (line-2): input, button and pill borders, stepper connectors, the landing steps connector and facts rule, scrollbar thumb.
- **Paper Tray** (tray): the cool grey desk surface printed sheets sit on: the review preview's sheet wrap, the landing desk's copies column, and the framed patient-copy screenshot. Only paper sits on it.

The paper sheets themselves carry the print sheet's own near-black ink and grey rules (see Print sheet), not the app's slate tokens, because they are facsimiles of what prints.

### Named Rules
**The One Teal Rule.** Teal marks action and position only: the primary button, the current selection, the current step, focus. It is never used as decoration or as a section colour.

**The Green Belongs to the Patient Rule.** Green appears only where the patient or their language is the subject (patient turns, language confirm, approved state). Never use green for a generic success toast or a doctor-side control.

**The Flags-Only Rule.** Red and amber are reserved for flags, blocking states, warnings that need acknowledgement, and live recording. A neutral message never borrows them for emphasis.

## Typography

**Display Font:** none (no display face; headings are Inter at heavier weight)
**Body Font:** Inter (self-hosted latin + latin-ext, variable 100-900), falling back to Noto Sans Kannada, Noto Sans Telugu, system-ui
**Script Font:** Noto Sans Kannada / Noto Sans Telugu (self-hosted TTF, variable)

**Character:** A workhorse UI face with the `cv11` and `ss01` features on, paired with Noto script faces so Kannada and Telugu sit on the same baseline rhythm as English. Weights do the hierarchy. Inside the app, sizes stay in a tight 12-26px band; only the signed-out landing page steps up to Persuade scale, still in Inter at 650.

### Hierarchy
- **Display** (650, clamp(28px, 4vw, 54px), 1.06, -0.03em; landing only): the hero headline, max 21ch (22ch at ≤1180px), fixed at 27px/1.1 at ≤860px.
- **Section** (650, clamp(28px, 3vw, 38px), 1.12, -0.025em; landing only): section and close-band headlines, max 22ch. Step and point headings under them are 19px/650 and 16px/650.
- **Lede** (400, 17px, 1.55, slate muted; landing only): hero subcopy, section ledes and close-band text, max 60ch; 16px under the desk on phones.
- **Headline** (650, 22px, letter-spacing -0.015em): page header patient name ("Ramesh Kumar, 50 M"), the home card title. The login title steps up to 24px/-0.02em.
- **Title** (600, 15px): card headers ("Live transcript", "Recording", "Approve"), empty-state titles at 17px.
- **Transcript** (400, 17px, 1.5): each transcript turn. The largest running text, because the doctor reads it across a desk.
- **Body** (400, 15px, 1.5): default text and input values.
- **Control** (500, 14px): buttons, tabs, rail items, flag text. Large buttons step to 16px/600; the Record button is 18px/650.
- **Label** (500, 13px): field labels, hints, stepper labels, banner text.
- **Meta** (600, 12px): badges, speaker pills, rail section label, medicine table header, timestamps (12px/400).
- **Script confirm** (600, 26px, 1.25): the patient's "yes, Kannada" line in the language card, set in the script stack.

### Named Rules
**The Sentence-Case Rule.** Every label, header and section name is sentence case at 12-13px/600 or 500. No uppercase tracking, no eyebrows above headings. Landing headlines open their section directly, with no label above them.

**The Persuade Scale Stays Outside Rule.** Display and Section sizes belong to the signed-out landing page. App screens keep the 12-26px band; a bigger heading is never a way to add emphasis inside the workspace.

**The Tabular Numbers Rule.** Tokens, counts, versions, times and step indicators use tabular numerals so columns and counters never jitter.

**The Script Gets Its Own Face Rule.** Any Kannada or Telugu text (transcript, language segments, "prints as" previews) is set in the script stack with lang attributes; never let it fall to a system fallback.

## Layout

App shell: a 248px white rail (brand, New patient, today's consults, profile, signed-in doctor) beside a flexible main column. The main column stacks: optional amber banner, white page header (patient name, token, 5-step stepper, Consult / Prescription tabs), then a scrolling work area.

- **Consult:** two columns, `1fr | 380px`, 20px gap, 20px 24px 28px padding. Left is the live transcript card (height fills the viewport, composer docked at its foot). Right column orders Record first, then language confirm, then intake.
- **Review:** `1fr | 420px`. Left: vitals and diagnosis, the medicines table, advice, follow-up, with a sticky save bar at the bottom. Right (sticky at 20px): Approve card, then a scaled A4 patient-copy preview on a #E9EDF2 tray.
- **Home / login:** one centred card (440px login, 560px home), 18vh top offset on home.
- **Profile:** single column, max 880px.
- **Landing:** a 1440px max column with 48px gutters under a 64px sticky nav. Hero: headline beside a 400px subcopy column (48px gap, bottom-aligned), 32px above the desk. The desk is a 620px band split 440px transcript | copies tray. Sections follow at 88px top padding: a three-column steps row (40px gap); a split of points list and framed patient copy (`1fr | 1.05fr`, 64px gap); a lede, wide review screenshot and four-column facts row. A white close band (96px above, 56px padding, hairlines top and bottom) and a 13px muted footer end the page.

Spacing rhythm: 20px between cards and columns, 24px page padding, 18px card horizontal padding (14px header / 16px body vertical), 12px inside form grids, 8-10px inside rows and controls.

Responsive:
- **≤1180px:** consult and review collapse to one column. The consult columns dissolve into a single ordered stack: Record, transcript, language, intake. The transcript becomes auto height (240px min, 60vh max); sticky panels become static; vitals go to 3 columns.
- **Landing ≤1180px:** hero text stacks; the desk narrows to a 300px transcript column and keeps both sheets side by side in a 1fr | 1fr tray at reduced type (11px sheet, 10px table, Strength column dropped, smaller 24x32px dose slots); the split section stacks; facts go to two columns.
- **Landing ≤860px:** 16px gutters; nav links hide and the nav CTA shortens to "Guest doctor"; a full-width large "Continue as guest doctor" sits under the headline and the subcopy moves below the desk. The desk stacks: a 340px transcript, then a swiping tray (each sheet 88% wide, scroll-snapped, the caption prefixed "Swipe to see the patient copy.", Food column dropped). Steps become a vertical list with the connector running down the dots; facts go to one column; the wide review screenshot swaps to a phone-only crop of the Approve panel with its own caption.
- **≤860px:** the rail becomes a slide-over menu (min(300px, 86vw), shadow-2, scrim at slate 32%, 0.28s ease-out) opened from a white top bar (menu, product name, New patient). The stepper is replaced by a compact "n/5 Mode" pill. Page padding drops to 16px. Medicine rows reflow into a labelled 2-column grid (medicine name full width, delete beside it) and the table header hides, so each field gets a visible label. Composer and transcript turns reflow to two columns; vitals go to 2 columns.

## Elevation & Depth

Hybrid, mostly flat. Depth comes from white on slate and 1px hairlines first; shadows are quiet and two-layered, tinted with slate ink rather than black.

### Shadow Vocabulary
- **Resting** (`--shadow-1: 0 1px 2px rgba(15,23,42,.05), 0 1px 3px rgba(15,23,42,.06)`): every card at rest.
- **Floating** (`--shadow-2: 0 2px 4px rgba(15,23,42,.04), 0 8px 24px rgba(15,23,42,.08)`): things that sit above the page or demand the hand: the Record button, the sticky save bar, login/home card, toast, the slide-over rail, the paper sheet in the preview.
- **Paper** (`0 1px 2px rgba(15,23,42,.08), 0 10px 28px rgba(15,23,42,.12)`): the A4 sheets on the landing desk only. A real sheet on a tray casts a real shadow; it is the one shadow heavier than shadow-2 and it never leaves paper.
- **Button hairline** (`0 1px 1px rgba(15,23,42,.04)`): secondary buttons only.
- **Focus ring** (`0 0 0 3px rgba(14,116,144,.28)`) on inputs; a 2px teal outline with 2px offset on everything else.

### Named Rules
**The Quiet Lift Rule.** Cards rest on shadow-1. Shadow-2 is reserved for the one thing that floats or must be pressed (Record, save bar, overlays). On the landing page shadow-2 also carries the desk and the screenshot frames. Never stack a heavier shadow to create emphasis; the paper shadow is for paper.

The landing nav floats without a shadow: white at 92% with `backdrop-filter: saturate(1.4) blur(8px)` and a hairline below.

## Shapes

Gently rounded, never pill-shaped containers. Cards 12px, controls and flags 8px; the login card, the landing desk and the framed paper screenshot 16px; paper sheets a near-square 3px. The login segmented tabs nest a 7px tab inside a 10px track. Pills (999px) are reserved for small status and selection objects: badges, speaker pills, suggestion chips, language segments, the compact step indicator. Circles mark the stepper dots, clip numbers and the avatar. Borders are 1px hairlines; the two exceptions are deliberate: the language card uses a 2px green border (solid when confirmed) and its checkbox a 2.5px green border at 56px, so the patient's one touch is unmistakable. Amber acknowledgement boxes use a dashed border while unacknowledged and turn solid and neutral once ticked.

## Components

### Buttons
Quiet, tactile, Stripe-like.
- **Shape:** gently rounded (8px), 36px tall; small 30px, large 48px.
- **Primary:** teal fill, white text, 500 weight. Hover to deep teal. Disabled at 50% opacity.
- **Secondary:** white with a control-line border and a 1px hairline shadow; hover to mist with a darker border.
- **Ghost:** no border or fill, slate-700 text; used for icon actions (menu, dismiss, delete row, sign out).
- **Danger:** recording red fill, white text.
- **Focus:** 2px teal outline, 2px offset.

### Record button (signature)
The one action the doctor takes. 64px tall, full column width, 12px radius, 18px/650 white label with a mic icon, teal at rest with shadow-2. Becomes recording red while live; presses to scale 0.985. Disabled turns desaturated slate-teal without shadow. Below it a status line with five red level bars that animate only while speech is detected.

### Cards / Containers
- **Corner Style:** 12px.
- **Background:** white on slate ground.
- **Shadow Strategy:** resting (shadow-1).
- **Border:** 1px hairline.
- **Internal Padding:** header 14px 18px with a hairline below; body 16px 18px; optional right-aligned aside (count, badge, Open button).

### Inputs / Fields
- **Style:** 38px tall, white, 1px control-line border, 8px radius, 15px text. Labels sit above at 13px/500 slate-700. Selects use a custom slate chevron.
- **Focus:** border turns teal plus a 3px teal ring at 28% alpha; no outline.
- **Disabled:** mist fill, slate-700 text.
- Plain `<input>` and `<textarea>` everywhere so dictation tools can fill them.

### Badges and chips
- **Badges:** 24px pills, 12px/600, tinted fill + matching hairline: neutral (mist), accent (teal), green (patient/approved), red (blocking count), amber (draft, version needing acks). A pulsing dot variant marks live states.
- **Speaker pills:** 26px pills in the transcript's first column; teal-ink for doctor, green for patient; tapping cycles the label.
- **Suggestion chips:** 28px white pills with teal hairline and teal-ink text inside flags; hover to teal wash.

### Flags
8px-radius boxes with a 16px icon. Red: red wash, solid red hairline, octagon icon, role="alert". Amber: amber wash, dashed amber border, triangle icon. Rows that carry a flag get a very faint red or amber row tint.

### Navigation
- **Rail:** white, hairline right border. Brand row with a 30px teal mic mark. Full-width primary "New patient". "Today's consults" list: name + token in 13px/600, time and state in 12px muted; active item in teal wash. Profile link and signed-in doctor footer.
- **Tabs:** 14px/500 muted, active in teal ink with a 2px teal underline overlapping the header hairline.
- **Stepper:** five numbered 20px circles joined by 24px hairlines. Done: solid teal with white numeral. Current: teal ring with a 4px teal-wash halo and teal-ink label. Upcoming: muted. Collapses to a "n/5 Mode" teal-wash pill at ≤860px.

### Language confirm (signature)
The patient's one touch. A green-wash card with a 2px green border, a 56px square checkbox (12px radius, 2.5px green border, filling solid green with a white CSS-drawn check), the confirmation sentence in the patient's script at 26px, an English sub-line, and a row of pill segments for switching language.

### Transcript turn
A three-column row (speaker pill 104px, text, language badge or meta) with hairline dividers. Doctor rows get the doctor tint, patient rows stay white, dictation rows get teal wash. New turns land with a 6px rise and fade (0.45s, ease-out-expo). Mode changes appear as a teal-ink cue row on mist.

### Segmented tabs and "or" divider (login)
Sign in / Create account sit in a two-column segmented track: mist fill, hairline border, 10px radius, 4px padding. Each tab is 34px, 14px/500 slate muted; the selected tab lifts to white with shadow-1, slate ink and 600. Below the large primary submit, an "or" divider (13px muted, hairlines either side) introduces the large secondary "Continue as guest doctor".

### Landing nav
64px sticky bar, translucent white with blur and a hairline below. Brand left (28px teal mark, 16px/650). Section links 14px/500 slate-700 with mist on hover, hidden at ≤860px. Right: secondary "Log in" and primary "Continue as guest doctor", shortened to "Guest doctor" on phones.

### Desk replay (signature, landing)
The product proving itself. A white 16px-radius panel on shadow-2, split into a transcript column and a copies column, each under a 48px hairline header (13px/600): "Live consult" with a pulsing red Recording, then a green Done; "Printed copies" with Drafting, an amber warning count, then a green Approved · v1, plus 30px pause and replay icon buttons.
- **Transcript column:** the app's transcript turn at smaller scale (15px text, 22px/11px speaker pills, doctor tint, teal wash for dictation, green KN chips, mist cue rows in teal ink), landing with the app's land motion. A footer confirms the patient's language in green and washes green the moment it lands.
- **Tray and sheets:** the tray holds the doctor copy and patient copy side by side (1.15fr | 1fr). Sheets are white, 3px radius, paper shadow, 12px text in print ink with a 1.5px rule under the head; the patient copy's rule is green.
- **Write-in:** unwritten lines sit at 12% opacity like ruled placeholders. An arriving line fades to full ink (0.4s) and reveals left to right with a `clip-path: inset(0 100% 0 0)` to `inset(0)` sweep (0.7s, ease-out-expo); the line being written carries a teal wash. A flagged table row turns amber wash until approval.
- **Patient copy:** each medicine shows a 15px/650 name, a row of four 28x36px dose slots (sunrise, sun, sunset, moon icons over a digit; taken slots fill solid black) or, for as-needed drugs, an SOS chip (13px/800, 1.5px black border), then the script sub-line. Advice and the return date follow. On approval an amber DRAFT status appears (dashed amber border, amber wash, 11px/600) saying the phrases await a native speaker's check.
- **Timing:** opens mid-consult, advances every 1.25s, holds 4.2s on approved, loops, and can be paused or replayed. Reduced motion shows the finished, approved state with no playback.

### Landing sections
- **Steps row:** three steps on a 2px control-line connector; each a 36px solid teal numbered dot (tabular, 15px/700) with a 6px ground-colour ring, a 19px/650 heading and 1.6 body. Quoted dictation inside is teal ink.
- **Points list:** a 20px line icon beside a 16px/650 point and a 1.6 slate-700 body (max 52ch), 22px apart.
- **Screenshot figures:** real app captures at 12px radius, hairline border and shadow-2, 13px muted caption below. A printed copy is framed on the tray instead: a 16px-radius tray panel with 24px padding (12px on phones) holding the sheet at 3px radius. On phones the wide review capture is replaced by a crop of the Approve panel with its own caption.
- **Facts row:** a definition list under a control-line rule; 13px/600 muted terms over 16px/500 values. Inline code stays in the body face at 14px/600 in a white 6px-radius hairline box.
- **Close band:** a full-width white band between hairlines holding a Section headline, a lede line and two large buttons (primary guest, secondary Log in).

### Toast and banner
Toast: slate-ink pill-ish box (10px radius), white 14px text, shadow-2, bottom centre. Banner: full-width amber wash with amber hairline, dismissible, extra notes collapsed behind an underlined summary.

### Print sheet (separate surface)
`app/templates/print.html` is server-rendered A4 and deliberately outside this system: Noto Sans plus Noto Kannada/Telugu, near-black #111 ink on white, a 2px black header rule, grey-bordered tables for the doctor copy, and 1.5px black-bordered 6px-radius boxes for the patient copy's dosing slots (sun/moon icons, 22px digits), food-order icons and day count. Unapproved and draft copies carry a faint rotated red watermark; its low contrast is intentional (detector suppression in `.impeccable/config.json`) so it never obscures the prescription.

## Do's and Don'ts

### Do:
- **Do** keep exactly one teal primary action visible per region (Record on consult, Approve/Print on review).
- **Do** put every card on white with a 1px hairline (#E3E8EE), 12px radius and shadow-1, on the slate ground.
- **Do** use green only for the patient, their language and the approved state.
- **Do** show flags inline next to the field they concern, red solid and blocking, amber dashed until acknowledged.
- **Do** set Kannada and Telugu in the self-hosted Noto script stack and give the transcript 17px.
- **Do** use tabular numerals for tokens, counts, versions and times.
- **Do** give every field a visible label once the medicine table loses its header at ≤860px.
- **Do** respect reduced motion: all animations and transitions collapse to near zero; the landing replay shows its finished state.
- **Do** keep landing proof real: the replay runs on the demo consult's own data and screenshots are captures of the shipped app.
- **Do** keep the #E9EDF2 tray for paper only (sheets, the review preview, the framed patient copy); live desk sheets take the paper shadow, framed captures and the review preview take shadow-2.

### Don't:
- **Don't** add decoration, illustration, metaphor or dashboard KPI tiles; the thesis refuses them.
- **Don't** use uppercase eyebrows or kicker labels above headings; labels are sentence case.
- **Don't** use teal, green, red or amber as section colours or for emphasis without meaning.
- **Don't** introduce a dark theme or tinted card surfaces; the product runs in bright OPD rooms.
- **Don't** raise card shadows above shadow-1 for emphasis; shadow-2 is for floating and pressable objects only.
- **Don't** use Display or Section sizes inside the app; the 12-26px band holds there.
- **Don't** replace Inter with a display face for headings; hierarchy comes from weight (600-650) and size. (Inter is a deliberate user choice; the overused-font detector rule is suppressed for it.)
