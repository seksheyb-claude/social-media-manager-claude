# Post rules

Applies to raw notes under `_raw/instagram/` and `_raw/youtube/`. Each raw note
is one published item and yields exactly one atom: category `post`, or `story`
when the raw frontmatter says `format: story`. Never drop a post note unless
it is `ingest_status: deferred` with no metrics and no text (then quarantine).

Raw note shape (produced by content-intel; do not expect deviations):
frontmatter = `source_path`, `file_name`, `extracted_at`, then the machine
block; body = `## Profile`, `## Caption`, `## Transcript`, `## Metrics`,
`## Comments`, `## Attribution (inferred)` or `## Attribution`, `## Ingest Notes`.

Authoring:
- `title` = `<Platform> <format>: <hook_line or title, ≤60 chars>` e.g.
  `Instagram reel: Your morning routine is making you slower`.
- `sources` = `[<source_path value>]` (e.g. `instagram:17895695668004550`).
- Copy the whole machine frontmatter block from the raw note into the atom
  frontmatter, key for key, value for value (`content_id` through
  `yt_analytics_source`). It is machine-owned; the author neither edits nor
  omits any key.
- `## Summary`: two sentences — what the post is and how it performed relative
  to baseline (`engagement_index`), each `^[extracted]`.
- `## Profile`: copy the raw `## Profile` line verbatim (it names platform,
  format, pillar, hook type, tone and headline ratios in prose so retrieval
  works on words, not frontmatter). `^[extracted]`.
- `## Performance`: copy the raw `## Metrics` table verbatim. `^[extracted]`.
- `## Transcript` and `## Caption`: copy verbatim (transcript only when
  `transcript_status` is `ok` or `low_confidence`; mark low-confidence
  transcripts `^[ambiguous]`). At least one of the two sections must exist.
- `## Audience Signals`: comment themes, questions asked, sentiment from the
  raw `## Comments` and `comment_themes`; no usernames. `^[extracted]`.
- `## Attribution (inferred)` (or `## Attribution` when confirmed): pillar,
  hook type, tone, CTA type with the raw note's reasoning.
- Edges: `exemplifies` → `[[{{slug}}/pillars/<pillar-slug>]]`,
  `[[{{slug}}/hooks/<hook_type>]]`, `[[{{slug}}/tones/<tone>]]`;
  `derived_from` → `[[{{slug}}/accounts/<handle>-overview]]`. Skip an edge
  only when the raw value is `null`.
- `tier`: `core` when `engagement_index ≥ 1.5` or the note is a top-3 of its
  week; `supporting` otherwise; `peripheral` for stories.
- Provenance: metrics/caption/transcript are extracted; attribution inferred →
  typically `{extracted: 0.6, inferred: 0.4}` while inferred,
  `{extracted: 0.9, inferred: 0.1}` after confirmation.
- Story atoms: same, minus transcript/caption requirement; `tier: peripheral`;
  `valid_as_of` not required (stories do not decay; they are final at capture).
