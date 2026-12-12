# Navigation artwork readability follow-up

Owner-authorized local follow-up to the first unified logo set, 12 December 2026:

1. Use the chosen dark compact-card style with cream text, a larger logo area and responsive layout. Ensure large Home/series frames contain the whole image and rule.
2. Normalize primary text scale in each wordmark. SSM uses equal-size `START SCALE` / `MODELS (SSM)` lines; Saratov lines share a type size; IST/DiP initials are smaller and their bars remain visible; NAP corner strokes stay clear of lettering. Improve long compound names with visual line breaks.
3. Preserve a fixed common transparent display frame so alpha trimming does not enlarge short initials again. Keep the existing individual-trim and legacy processing modes compatible.
4. Review RU/EN at compact and large card sizes, update the local stand and a separate v2 export, validate the geometry and responsive behaviour, then commit/push with the standing Mila attribution.

Preserve previous source/artwork versions, target UUIDs, names and model data. No production activation, migration or user-data mutation is included. This is native vector/CSS work using the existing font and pipeline; no new renderer dependency is introduced.

Owner follow-up: compact manufacturer navigation uses three columns on desktop, two at <=1000px and one at <=540px. Between 1001px and 1280px, keep the caption below the logo so the third column does not squeeze long names. Validate the localized build and the desktop/breakpoint layout; mirror only the two SCSS changes into the educational frontend snapshot.

Follow-up validation: localized EN/RU build and scoped Prettier PASS; browser confirmed three columns without overflow at 1440px and 1001px in the RU catalogue and at 1280px in the EN factory group. Actual model grids and generated artwork are unchanged.
