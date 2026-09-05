# Brief template

This is the literal per-slot block `ci-calendar` writes into
`_raw/analysis/<date>-calendar.md`. One block per slot, heading level `##`.
It is already atom-shaped per `contract/sources/analysis.md` (one atom per
`##` section): `category:`/`stem:`/`edges:` lines first, then the atom body
using bold labels the promotion step turns into `##` sections. Fill every
`{{…}}` placeholder; never leave a placeholder in the written file. Omit the
`edges:` line entirely (not an empty line) if a slot genuinely has no
insight/recommendation to cite yet — but `exemplifies` edges to pillar/hook/
tone are never optional, every slot has a pillar, a hook, and a tone.

```
## {{Concrete brief title, e.g. "Reel: the 6am myth (Mindset, contrarian, direct)"}}
category: brief
stem: b-{{YYYY-MM-DD}}-{{3-to-5-word-kebab-slug}}
edges:
  exemplifies → [[{{slug}}/pillars/{{pillar-slug}}]]
  exemplifies → [[{{slug}}/hooks/{{hook_type}}]]
  exemplifies → [[{{slug}}/tones/{{tone}}]]
  derived_from → [[{{slug}}/insights/{{insight-stem}}]]
  derived_from → [[{{slug}}/recommendations/{{recommendation-stem}}]]

**Summary**
One sentence: platform, format, pillar, and the angle, e.g. "Instagram reel
in the Mindset pillar challenging the idea that a 6am routine is required,
contrarian hook, direct tone." ^[inferred]

**Hook Angle**
A concrete opening line in the client's own voice — not a description of a
hook, the actual line she would say or write first, ≤15 words, matching the
chosen hook_type's pattern (see `${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md`
for the pattern this hook_type implies) and pulling vocabulary/rhythm from
the client's `voice-guide` atom when one exists. Example for a contrarian
hook: "Your 6am alarm isn't discipline. It's a habit you never questioned."
Never a generic placeholder like "a strong hook about X" — write the actual
sentence. ^[inferred]

**Format And Timing**
`{{platform}} · {{format}} · {{published_dow}} · {{local_hour}}:00 {{timezone}}`
— one line, plus a short clause on why this day/hour (cites the account
snapshot: "matches the account's #1 online-peak hour for Instagram this
period" or names the generic-default fallback per `scheduling-rules.md` §6
when no snapshot exists yet). ^[extracted]

**CTA**
`{{cta_type}}` — one line giving the literal CTA text to use (written and/or
spoken), matching `scheduling-rules.md` §8. ^[inferred]

**Why Now**
2–4 sentences making the evidentiary case for this slot, each claim citing
the specific atom it rests on by wikilink — e.g. "The Mindset pillar carries
the account's highest engagement index this window
([[{{slug}}/pillars/{{pillar-slug}}]])); contrarian hooks on reels have
outperformed other hook types in the same pillar by 1.4× save rate
([[{{slug}}/hooks/contrarian]], [[{{slug}}/insights/{{insight-stem}}]]); this
angle has not run in the last 14 days ([[{{slug}}/posts/{{recent-exemplar}}]]
was the last Mindset post, on a different angle)." If part of the reasoning
has no supporting insight/recommendation yet, say so plainly instead of
inventing a citation ("no insight ties tone to this pillar yet; tone chosen
from exemplar-post majority only"). ^[inferred]

**Status**
proposed
```

## Rules for filling it in

- **Never invent an atom path.** Every `[[{{slug}}/...]]` link in `edges:`
  or `Why Now` must be a real path you actually read this run (via qmd or a
  direct file read) — if a category has no atom yet (e.g. no `insight` atom
  exists for this pillar), drop that edge/citation rather than guessing a
  stem.
- **Hook Angle is the one place where the model writes real prose in the
  client's voice** — every other field is a rule-derived value (pillar,
  format, day, hour, CTA type all come from `scheduling-rules.md`, not model
  choice). Keep Hook Angle to one concrete line, not a paragraph.
- **`## Status` is always `proposed`** for a freshly written calendar note —
  `ci-calendar` never marks a brief `accepted`/`testing`/`validated`; only a
  human deciding to shoot it, or a later `ci-analyze` run tying a published
  post back to a `brief_id`, changes that.
- A brief atom's `valid_as_of`/`decay: fast` come from the analysis note's
  own `analysis_date` frontmatter field at promotion time — do not add
  `valid_as_of`/`decay` lines inside the `##` section body yourself.
- content-intel **never creates the creative asset** (no caption draft, no
  video, no image) — the brief is the plan, not the content. Say this
  explicitly in the calendar note's top-level Summary line (see
  `SKILL.md` step 6) and never attach or reference a media file the skill
  itself produced.
