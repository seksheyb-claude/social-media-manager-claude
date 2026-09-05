# Note format

Frontmatter (all required, no nulls unless the field's rule says nullable):
`title`, `category` (singular, from the table in "What the wiki is"), `tags`
(list, lowercase kebab), `summary` (one sentence), `sources` (list of raw-note
basenames or scheme ids such as `instagram:17895695668004550`,
`youtube:dQw4w9WgXcQ`, `analysis:2026-09-08-insights.md` — never URLs, never
absolute paths), `relationships` (list of `{type, target}`; types:
`related_to`, `derived_from`, `exemplifies`, `supports`, `contradicts`,
`supersedes`; targets are full vault-relative extensionless quoted wikilinks,
e.g. `"[[{{slug}}/pillars/mindset]]"`), `provenance` (map of
`extracted`/`inferred`/`ambiguous` summing to 1.00), `base_confidence` (0–1),
`lifecycle` (draft|verified|disputed), `lifecycle_changed` (date), `tier`
(core|supporting|peripheral), `created`, `updated` (dates).

Decaying categories (snapshot, insight, recommendation, brief, report) also
require `valid_as_of` (date) and `decay` (`fast` = 3 months, `slow` = 12).

Machine fields: atoms authored from `_raw/instagram`, `_raw/youtube` and
`_raw/account` carry the raw note's machine frontmatter block copied
**unchanged** (see "Post rules" / "Account snapshot rules"). Numbers are never
re-derived, rounded, or converted by an author. Nullable machine fields keep
the literal `null`.

Body: exactly one H1 equal to `title`; flat `##` sections only (no `###`);
every claim-bearing paragraph ends `^[extracted]`, `^[inferred]` or
`^[ambiguous]`; a table counts as one paragraph and its last line ends with the
marker. Omit sections the source doesn't support — no placeholders. Section
names never contain the words "outcome" or "impact" (the performance section
is `## Performance`).

Attribution: a post whose `pillar`, `hook_type` or `tone` is still inferred
carries a `## Attribution (inferred)` section, `lifecycle: draft`, and
`provenance.extracted` at most 0.60. Once the client confirms (raw note says
`attribution: confirmed`) the section is `## Attribution`, paragraphs end
`^[extracted]`, and lifecycle is `verified`.

Stems: `posts/<ig|yt>-<YYYY-MM-DD>-<3-to-5-word-slug>.md` (published date, slug
from the hook line or title; never the numeric id alone); `stories/ig-story-
<YYYY-MM-DD>-<slug>.md`; `snapshots/<YYYY-MM-DD>-<platform>.md`;
`insights/<YYYY-Www>-<slug>.md`; `recommendations/<YYYY-Www>-<slug>.md`;
`briefs/b-<YYYY-MM-DD>-<slug>.md`; `reports/<YYYY-Www>-weekly.md` or
`reports/<YYYY-MM-DD>-onboarding.md`; `baselines/<YYYY-MM-DD>.md`;
`pillars/<slug>.md`, `hooks/<hook_type>.md`, `tones/<tone>.md`,
`personas/<slug>.md`, `accounts/<handle>-overview.md`, `voice/voice-guide.md`,
`voice/reference-captions.md`.

Universal sections allowed on any atom: `## See Also`, `## Open Questions`.
