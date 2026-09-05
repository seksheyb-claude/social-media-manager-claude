# Wave 3 — synthesis playbook

Everything the orchestrator needs to turn the raw corpus into the eight
onboarding analysis notes. Read this whole file before writing the first note.

## Evidence rules (non-negotiable)

1. **Every claim cites `content_id`s.** A sentence about what works names the
   posts it came from, as `[[<slug>/posts/<stem>]]` links (see "Expected
   stems"). A claim with no citable posts is not a finding; it is an Open
   Question. "Her audience loves practical content" is worthless; "the four
   posts with step-by-step captions carry a 3.1% comment rate against a 1.4%
   corpus median, `[[…]]` ×4" is a finding.
2. **Numbers come only from scripts.** Every number in every note is copied
   verbatim from `_analytics/rollup.json`, `_analytics/baseline.json`, or a
   `report_stats.py` result. Do not average, round, re-percent, or "simplify"
   a script's output, and never compute a ratio yourself — if the number you
   want does not exist, either run the script that produces it or say the
   number is not available. A model-computed number in a vault that promises
   script-computed numbers is the single worst failure mode of this plugin.
3. **Minimum n.** No claim from fewer than 3 posts, or fewer than 5 comments,
   without an explicit `^[ambiguous]` marker and the n stated inline. Tables
   from `report_stats.py` already flag cells under `--min-n`; keep the flag.
4. **Pillars are inferred, never imposed.** A pillar exists because a
   recognizable group of posts exists, not because a niche "should" have one.
   Do not import a template pillar set ("Education / Inspiration /
   Behind-the-scenes"); do not create a pillar the client mentioned in her
   brief if the posts do not show it — that mismatch is a finding for the
   state-of-account note. Every pillar names its member posts. 3–5 pillars,
   and if the corpus honestly supports 3, write 3.
5. **Voice comes from top captions AND transcripts.** Read the actual text of
   the top 10 posts by `engagement_index` — captions for phrasing and
   punctuation, transcripts for rhythm and spoken filler. Capture: tone
   (register and its markers), rhythm (sentence length, where she pauses,
   how she opens and closes), vocabulary (her recurring words and the ones she
   avoids), and **what she never says** — the negative space is the most
   useful part of a voice guide and the only part a ghostwriter cannot guess.
   Quote real lines verbatim as reference captions; never invent an example
   "in her style".
6. **Stated intent vs evidence.** Where the client brief and the data
   disagree (stated audience, stated goal, claimed topics), name the gap in
   the state-of-account note as a finding with evidence on both sides. Never
   silently correct the client, and never silently adopt her framing.
7. **Provenance markers.** Script numbers and verbatim quotes end
   `^[extracted]`; interpretation ends `^[inferred]`; anything thin, from a
   low-confidence transcript, or below min-n ends `^[ambiguous]`. A table is
   one paragraph — the marker goes after its last line. Markers must be
   assignable to a weight distribution summing to 1 per the contract, so do
   not mix two markers in one paragraph.
8. **Confidence < 0.7 is a question, not a claim.** Any `hook_type` or `tone`
   still below 0.7 after the Wave-3 re-review goes to the state-of-account
   note's Open Questions and to `hot.md`, and never props up a finding.

## Analysis-note format

Exactly as `${CLAUDE_PLUGIN_ROOT}/references/raw-note-spec.md` "Analysis note
shape" specifies — read it. In brief:

- Frontmatter keys, in order: `source_path: "analysis:<basename>"`,
  `file_name`, `extracted_at`, `analysis_date`, `analysis_kind`, `stale_data`,
  `produced_by: "ci-onboard"`.
- Body: one `# <H1>` for the note, then one `## <atom title>` per atom.
- Each section starts with `category: <cat>`, optionally `stem: <kebab>`,
  optionally `edges: <type> → [[…]]; …`.
- Section content is **bold-labelled paragraphs and tables** — no `###`, no
  `##` other than section boundaries. The bold labels are what the
  `/wiki-ingest` author promotes to the atom's `##` sections, so use the exact
  label names in the recipes below: they map onto the standard sections in
  `contract/atoms.md`.
- Identity categories (pillar, hook, tone, persona, account) must carry a
  `stem` so the atom lands on a predictable path and a later run extends it
  instead of creating a rival.

## Expected stems

`[[<slug>/posts/<stem>]]` links only resolve if the stem matches what
`/wiki-ingest` will actually name the post atom. Nothing computes that for
you: the atom author picks the stem from `contract/note-format.md`
(`posts/<ig|yt>-<YYYY-MM-DD>-<3-to-5-word-slug>`, slug from the hook line or
title, `filename_stopwords` removed). So **ci-onboard computes the stem
first, uses it in every link, and hands the mapping to the author** —
`gates.py` fails the whole batch on one unresolved edge, so a guessed stem
costs a batch.

Compute it once, deterministically:

```bash
python3 - <<'PY'
import sys, re, json
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}/scripts")
import cilib
V, SLUG = "<vault>", "<client_slug>"
STOP = {"<client_slug>", "<ig_handle>", "<yt_handle_token>",
        "the", "a", "an", "and", "of", "to", "is", "in", "on", "for", "your", "my"}
def stem(fm):
    src = fm.get("hook_line") or fm.get("title") or fm["content_id"]
    words = [w for w in re.sub(r"[^a-z0-9]+", " ", str(src).lower()).split() if w not in STOP]
    pre = "ig" if fm["platform"] == "instagram" else "yt"
    d = str(fm.get("published") or "")[:10] or "undated"
    return (f"{pre}-{d}-" + ("-".join(words[:5]) or "untitled"))[:64].rstrip("-")
out = {r["content_id"]: f"{SLUG}/posts/{stem(r)}" for r in cilib.load_raw_posts(V)}
json.dump(out, open(V + "/_analytics/expected-stems.json", "w"), indent=1)
print(json.dumps(out, indent=1))
PY
```

(Stories use `stories/ig-story-<YYYY-MM-DD>-<slug>` — same rule, different
prefix and folder.)

Then, so the author keeps them, **every onboarding analysis note that links to
posts ends with a final section**:

```markdown
## Expected atom stems
category: drop

| content_id | expected stem |
|---|---|
| ig-17895695668004550 | alllove/posts/ig-2026-08-20-morning-routine-making-you-slower |
```

`category: drop` means the section is instruction to the author, not an atom.
State above the table: "Author each post atom at exactly the stem listed here;
the `[[…]]` links in this note assume it." Mention the same requirement in the
`/wiki-ingest` handoff line printed at the end of the run.

## Index backfill (run before writing any note)

Wave 1 wrote its notes before `_analytics/baseline.json` existed, so
`engagement_index`, `views_index` and `baseline_version` are null everywhere.
After `baseline.py --write`, re-derive them and re-render the two body
sections that display them:

```bash
python3 - <<'PY'
import sys, json
from pathlib import Path
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}/scripts")
import cilib, derive_metrics
V = "<vault>"
base = json.loads((Path(V) / "_analytics/baseline.json").read_text())
for p in cilib.raw_post_paths(V):
    fm, body = cilib.read_note(p)
    d = derive_metrics.derive({**fm, "baseline": base})
    for k in cilib.DERIVED_KEYS:
        if k in d:
            fm[k] = d[k]
    body = cilib.replace_section(body, "## Metrics", cilib.render_metrics_table(fm))
    body = cilib.replace_section(body, "## Profile", cilib.render_profile(fm))
    cilib.write_note(p, fm, body)
    print(fm["content_id"], fm.get("engagement_index"))
PY
```

Then `rollup.py` again, so every later note reads indexed rows.

## The eight notes

Each is one file in `<vault>/_raw/analysis/`. Tables are pasted from script
output. Every section that links posts uses the expected-stem mapping.

### `<date>-baseline.md` — `onboard-baseline`

One section, `## Baseline <date>`, `category: baseline`, `stem: <date>`.
`**Method**`: window, posts used, whether mature-only (`posts_used`,
`used_mature_only` from `baseline.py` JSON). `**Medians**`: the markdown table
from `baseline.py --md`, verbatim. `**Summary**`: two sentences naming the
corpus size, the date span, and the posting cadence
(`posting_cadence_per_week`). No links needed.

### `<date>-pillars.md` — `onboard-pillars`

3–5 sections, `category: pillar`, `stem: <kebab pillar name>`. Derive them by
reading the top and bottom 10 raw notes plus every rollup row's `topics`,
`hook_line` and caption; group posts that share a *subject and a job for the
audience*, not a format. Each section:

- `edges: exemplifies → [[<slug>/posts/<stem>]]; …` for its 2–4 exemplars.
- `**Definition**`: what belongs in this pillar and what does not — a
  boundary a stranger could apply to a new post. `^[inferred]`
- `**Audience Job**`: what the viewer gets, in the audience's own words where
  the comment evidence supplies them. `^[inferred]`
- `**Exemplars**`: 2–4 bullets, each `[[<slug>/posts/<stem>]]` + the post's
  hook line + its `engagement_index`. `^[extracted]`
- `**Performance**`: a table built only from rollup numbers for that pillar's
  members — `| posts | median engagement_rate | median comment_rate | median
  save_rate | median engagement_index |`. State n. `^[extracted]`
- `**Open questions**` where the boundary is genuinely unclear.

Every post in the corpus is assigned to exactly one pillar or to none. Record
the assignment in `_analytics/pillar-assign.json` for the write-back below.

### `<date>-hooks.md` — `onboard-hooks`

**All 14** taxonomy values get a section (`category: hook`, `stem` = the
kebab form: `bold-claim`, `story-open`, `how-to`, `curiosity-gap`,
`pain-point`, `social-proof`, `direct-address`, `news-trend`, and the
single-word ones). A hook the client has never used still gets its atom — that
is what makes "she has never tried a demonstration hook" answerable later.
Per section: `**Definition**` and `**Pattern**` from
`${CLAUDE_PLUGIN_ROOT}/references/hook-taxonomy.md` (its wording, not a
paraphrase); `**Exemplars**` = her own posts using it, with links and hook
lines, or the literal line "No posts in this corpus use this hook.
^[extracted]"; `**Performance**` = the `hook_type` row from `report_stats.py
--window-days 30` (`save_rate`, `share_rate`, `conversion_rate`,
engagement proxy) plus the count, copied verbatim with the min-n flag kept.

### `<date>-tones.md` — `onboard-tones`

Same shape for all **8** tone values (`category: tone`, `stem` = the value).
`**Definition**` and `**Markers**` from `tone-taxonomy.md`; `**Exemplars**`
with links; `**Performance**` from the tone table (`engagement_rate`,
`retention_rate`, `hook_rate`).

### `<date>-voice-guide.md` — `onboard-voice-guide`

One section, `## Voice guide`, `category: voice-guide`, `stem: voice-guide`.
Built from the top 10 posts' captions and transcripts (rule 5 above).
`**Tone**` (dominant register + secondary, with the tone-table numbers behind
it), `**Rhythm**` (sentence length, opening and closing patterns, where she
pauses — cite two transcripts), `**Vocabulary**` (her recurring words and
phrases, verbatim, with counts where the language bank supplies them),
`**Never Says**` (words, claims and registers absent from every top post —
say explicitly that this is inferred from absence), `**Reference Captions**`
(4–6 verbatim captions or transcript openings, each with its post link and
`engagement_index`). Quotes are `^[extracted]`; characterizations are
`^[inferred]`. Transcript quotes from `transcript_status: low_confidence`
notes are `^[ambiguous]` or omitted.

### `<date>-personas.md` — `onboard-personas`

2–4 sections, `category: persona`, `stem: <kebab>`. Built from the union of
the Wave-2 audience slices plus the account snapshot's demographics — never
from a named individual, never from one commenter. Per section:
`**Signals**` (the comment behaviours and counts that make this persona
visible, `^[extracted]`), `**Wants**`, `**Objections**`, `**Language**` (their
verbatim phrasing from the language bank), `**Content They Engage With**`
(which formats/pillars, with post links and the counts behind them). If Wave 2
was skipped, write at most one persona, mark the whole section
`^[ambiguous]`, and say it rests on captions and demographics alone.

### `<date>-audience-insights.md` — `onboard-audience-insights`

One section per durable claim about the audience (`category:
audience-insight`, no decay). Floor is `**Summary**` AND `**Evidence**`; add
`**Counter-Evidence**` whenever it exists — a claim with no search for
counter-evidence is not durable. Evidence is counts plus post links. Typical:
what the audience asks for repeatedly, what they push back on, which format
they answer in, whether the stated audience matches the engaged audience.

### `<date>-state-of-account.md` — `onboard-state-of-account`

One section, `## State of the account — <date>`, `category: report`,
`stem: <date>-onboarding`, `valid_as_of: <date>`, `decay: fast`. **This is the
one note the client reads.** Plain language, no jargon: say "how often people
save your posts" before you say `save_rate`, give the number, and move on. No
paragraph longer than four sentences.

Bold labels, in order:

- `**Summary**` — 3–6 sentences: what this account is, what it posts, what is
  working, what is not. Readable standalone.
- `**What Happened**` — corpus size, date span, cadence, format mix, follower
  position, all from `baseline.py`/rollup. `^[extracted]`
- `**Hook Analysis**` — which hooks earn saves and shares here, with the
  table. `^[extracted]` + one `^[inferred]` reading of it.
- `**Pillar Mix**` — the pillar share table plus one sentence on whether the
  mix matches her stated goal.
- `**Drill-Ins**` — the three best and three worst posts by
  `engagement_index`, each with its link, hook line and number, and one
  sentence of why.
- `**Attribution To Confirm**` — a literal checkbox block, one line per post
  whose `hook_type_confidence` or `tone_confidence` is < 0.7 (and any pillar
  assignment you are unsure of), plus a final `- [ ] ALL`:

  ```
  - [ ] ig-17895695668004550 | pillar=Mindset | hook=contrarian | tone=direct | "Your morning routine is making you slower"
  - [ ] ALL
  ```

  This block is copied verbatim into the report atom's `## Attribution To
  Confirm`; the client ticks it there and the next `/ci-analyze` applies it.
- `**Flags**` — degraded gates, deferred platforms, `transcript_status`
  missing/low-confidence counts, `stale_data`, min-n caveats.
- `**Actions**` — exactly three, each naming the evidence behind it.
- `**Open questions**` — checkbox lines: the unanswered intake questions, the
  pillar boundaries you could not settle, the stated-vs-evidence gaps, and any
  attribution still uncertain after re-review.

Then append every `**Open questions**` line to `<vault>/hot.md` under
`## Open Questions`, append-only:

```bash
python3 - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}/scripts")
import cilib
hot = Path("<vault>/hot.md")
lines = ["- [ ] <question one>", "- [ ] <question two>"]
text = hot.read_text(encoding="utf-8") if hot.exists() else "# Hot\n"
body = cilib.replace_section(text, "## Open Questions",
        (cilib.get_section(text, "## Open Questions") or "").strip() + "\n" + "\n".join(lines))
hot.write_text(body, encoding="utf-8")
PY
```

## Pillar write-back

Pillars exist only after `<date>-pillars.md`, so each raw post note must now be
given its pillar and have `## Profile` and `## Attribution (inferred)`
re-rendered. Write `_analytics/pillar-assign.json` as
`{"<content_id>": "<Pillar>"}` (omit unassigned posts — never guess one), then:

```bash
python3 - <<'PY'
import sys, json
sys.path.insert(0, "${CLAUDE_PLUGIN_ROOT}/scripts")
import cilib
V = "<vault>"
assign = json.load(open(V + "/_analytics/pillar-assign.json"))
for p in cilib.raw_post_paths(V):
    fm, body = cilib.read_note(p)
    cid = fm.get("content_id")
    if cid not in assign:
        continue
    fm["pillar"] = assign[cid]
    if not fm.get("inferred_pillar"):
        fm["inferred_pillar"] = assign[cid]          # frozen: set once, never overwritten
    confirmed = fm.get("attribution") == "confirmed"
    head = "## Attribution" if confirmed else "## Attribution (inferred)"
    mark = "^[extracted]" if confirmed else "^[inferred]"
    line = (f"pillar: {fm['pillar']} · hook_type: {fm.get('hook_type')} "
            f"(confidence {fm.get('hook_type_confidence')}) · tone: {fm.get('tone')} "
            f"(confidence {fm.get('tone_confidence')}) · cta_type: {fm.get('cta_type')} {mark}")
    old = (cilib.get_section(body, head) or "").strip().splitlines()
    keep = [l for l in old if l.strip() and not l.strip().startswith("pillar:")]
    body = cilib.replace_section(body, head, "\n\n".join([line] + keep))
    body = cilib.replace_section(body, "## Profile", cilib.render_profile(fm))
    cilib.write_note(p, fm, body)
    print(cid, "->", fm["pillar"])
PY
```

Notes:

- The **body change is intended.** The `## Profile` sentence now names the
  pillar in prose (which is what qmd retrieves on) and the attribution line
  carries it. Because these notes have not been promoted yet, this is simply
  the state `/wiki-ingest` will author from — not a supersede.
- `inferred_pillar` is set once and never overwritten: it preserves what the
  model originally guessed for later accuracy review, even after the client
  confirms a different pillar.
- The same snippet carries corrected `hook_type`/`tone` values: set them in
  `fm` alongside `pillar` (and their `_confidence`) before the render lines.
- Re-run `rollup.py` and `validate_raw.py --vault <vault> --out` afterwards.
  Both must be clean before the `/wiki-ingest` handoff is printed.
