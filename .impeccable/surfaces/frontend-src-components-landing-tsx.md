---
version: 1
slug: "frontend-src-components-landing-tsx"
primary_target: "frontend/src/components/Landing.tsx"
related_targets: []
---

# Landing page

Scope: the signed-out face of the app at "/" (frontend/src/components/Landing.tsx). Mode: Persuade.
Audience: hackathon judges first, then hospital decision-makers. Job: in seconds, understand "speak once, get a checked prescription" and act: Continue as guest doctor (top right, plus in the hero) or Log in.
Proof: an animated replay of the synthetic demo consult (code, real demo data) in the hero; real app screenshots of the review screen and the printed copies further down.
Constraints: short (judges skim): hero + at most four sections + close. Light only; no dark/techy look; no hype words. Same world as the app (DESIGN.md).

## Direction contract

THESIS: The first viewport is the consult desk itself: transcript turns land on the left and the doctor copy and Kannada patient copy fill on the right as you watch. It refuses the split hero (copy beside a device mockup) and the row of feature cards.

OWN-WORLD: The app's world at Persuade scale: cool slate ground #F6F8FA, white panels on hairlines, one teal #0E7490 for actions and the current line, green only for the patient's language, amber/red only for flags. Inter at 52-56px/650 for the headline; A4 sheets in white with real shadow on a #E9EDF2 tray; Noto Kannada for the patient copy.

STORY: A judge reads one headline, watches one consult become two checked copies in about 15 seconds, scrolls through how it stays safe (validation flags, phrase library, icon dosing grid), sees the real review screen, and clicks Continue as guest doctor.

FIRST VIEWPORT: Top bar: brand left, section links, Log in + Continue as guest doctor right. Headline full width (two lines) with one-sentence subcopy right-aligned beside it. Below, a full-width desk band (~600px tall): live transcript column 440px left, printed copies tray right, both sheets visible side by side. Primary action: Continue as guest doctor (top right and under the headline on mobile).

FORM: "Two copies, written live", position 5 on the ordered list, seed:f93cd3317f9db7bc. Signature interaction: the replay. Turns land one by one with the app's land motion, the "Saathi, prescription" cue appears, then sheet rows write in line by line with the current line tinted teal; it loops, pauses on hover and has a replay button. Reduced motion shows the finished state.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
