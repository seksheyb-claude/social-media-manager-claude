# Analysis note rules

Applies to `_raw/analysis/`. These notes are written by content-intel skills
(onboard, analyze, calendar) from script output plus model synthesis. They are
already atom-shaped: **one atom per `##` section**. The section heading is the
atom `title`; the first line of the section is `category: <value>` naming the
atom category (pillar, hook, tone, persona, audience-insight, insight,
recommendation, brief, report, baseline, voice-guide, account); an optional
`stem: <kebab>` line fixes the filename; an optional `edges:` line lists
edges as `type → [[{{slug}}/…]]` items. Everything after those lines is the
atom body, with its own `##`-less paragraphs and tables — the author promotes
the section's bold labels (`**Definition**`, `**Evidence**`, `**Next step**`)
to `##` sections of the atom.

- Copy tables and numbers verbatim; never recompute, round or "clean up".
- Keep every `[[{{slug}}/posts/…]]`, `[[{{slug}}/insights/…]]` link as an edge
  of the type stated (default `supports` for post links, `derived_from` for
  insight/baseline links, `exemplifies` for pillar/hook/tone links).
- Identity categories (pillar, hook, tone, persona, account): if an atom with
  the same normalized title exists, **extend it** (supersede) rather than
  writing a rival; the section is a revision of that atom.
- `sources` = `[analysis:<raw basename>]`.
- Decaying categories get `valid_as_of` from the note's `analysis_date` and
  `decay: fast` (report, insight, recommendation, brief) — baselines,
  pillars, hooks, tones, personas, voice guide do not decay.
- Provenance: findings computed by scripts are `^[extracted]`; interpretive
  claims the note marks as such are `^[inferred]`; the note says which.
- A `report` section's `**Attribution to confirm**` checkbox block is copied
  verbatim into `## Attribution To Confirm` — the client ticks it in the atom.
