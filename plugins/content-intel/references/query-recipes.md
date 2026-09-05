# Query recipes

`ci-ask <question>` picks one of these recipes; `ci-calendar` uses the
"build my calendar" recipe directly. Every recipe is **read-only**: it queries
qmd and reads atom files, never writes atoms, never writes raw notes on its
own (a recipe that needs data that doesn't exist yet says so and points at the
producing skill instead of inventing an answer).

## General rules

- The qmd MCP tool used throughout is `query` (also `get`/`multi_get` to read
  a specific atom by path once qmd's `query` has surfaced its path). Every
  query call sets `collections: ["<qmd_collection>"]` from
  `content-intel.config.yaml.qmd_collection` (== `_state/extract-pairs.json
  qmd_collection` == the vault slug) — never query across collections/clients.
- Every `query` call supplies **both** a lexical (`lex`) and a vector (`vec`)
  sub-query, plus an `intent` string describing what kind of answer is
  wanted (qmd blends BM25 lexical matching with embedding similarity; a
  lex-only or vec-only query misses one axis of recall). Use short, literal
  phrases for `lex` (words that would appear verbatim in a `## Profile` line
  or an atom title) and a fuller natural-language question for `vec`.
- After qmd returns candidate atom paths, **read the full atom file** for
  every category listed in the recipe below — never answer from qmd's
  snippet/summary alone. qmd's chunking can truncate a table or a `##`
  section; the full file is the only reliable source for numbers.
- **Citations**: every claim in the answer cites the atom(s) it came from as
  `[[<slug>/<plural>/<stem>]]` wikilinks (or the vault-relative path if the
  answering context can't render wikilinks) — never state a number or finding
  without naming the atom it came from. Prefer citing an `insight` or
  `recommendation` atom (it already states the finding with evidence) over
  re-deriving the same claim from raw `post` atoms yourself.
- **When no insight atom exists yet** for the question's topic (qmd returns
  nothing in `insights`/`recommendations` after both sub-queries, or what it
  returns is stale — `decay: fast` past its window and not yet superseded):
  say so plainly ("no analysis has run on this yet") and point at
  `/ci-analyze` (weekly insights/recommendations) or `/ci-onboard` (if
  onboarding analysis — pillars/hooks/tones/personas — hasn't run at all) as
  the way to produce it. Do not synthesize a fresh insight yourself from raw
  `post` atoms as a substitute — that's `ci-analyze`'s job, with its own
  min-n and baseline rules; an ad hoc answer here would use different math.

## 1. Which content type/format gets more comments or engagement

**qmd query**:
- `lex`: `"format engagement rate comment rate"` (or the specific format
  names mentioned in the question, e.g. `"carousel reel comment rate"`)
- `vec`: `"which content format or post type gets more comments or higher engagement"`
- `intent`: `"comparative metric finding across content formats"`

**Read in full**: `insights` (format×engagement/comment findings are exactly
what `ci-analyze`'s `report_stats.py --week` output becomes), `recommendations`
(if a format shift was already proposed), `posts` only for the specific
top/bottom exemplar posts an insight cites as evidence (not a fresh scan of
all posts).

**Cite**: the `insight` atom(s) plus each exemplar `post` atom it links.

**No insight yet**: point at `/ci-analyze` — this is its core weekly output
(`format × comment_rate/engagement_rate`).

## 2. Which audience/persona engages with which content

**qmd query**:
- `lex`: `"persona audience content they engage with"`
- `vec`: `"what kind of audience or persona engages with which type of content"`
- `intent`: `"persona-to-content-type mapping"`

**Read in full**: `personas` (the `## Content They Engage With` section is
built exactly for this), `audience-insight` (durable claims about the
audience, e.g. recurring objections tied to a content type), `insight`
(persona/comment-theme × content type is one of `ci-analyze`'s weekly cuts).

**Cite**: the `persona` atom(s) and any `insight`/`audience-insight` atom
that ties a persona to a content type.

**No insight yet**: personas are onboarding output — if `personas/` is empty
entirely, point at `/ci-onboard`; if personas exist but no *insight* ties them
to a content type yet, point at `/ci-analyze`.

## 3. Which tone works best

**qmd query**:
- `lex`: `"tone engagement retention"` (or the specific tone names in the
  question, e.g. `"direct playful tone engagement"`)
- `vec`: `"which tone of voice performs best for engagement or retention"`
- `intent`: `"tone performance comparison"`

**Read in full**: `tones` (each tone atom's own `## Performance` section,
maintained as tone-level medians), `insight` (tone×engagement/retention
weekly cuts), `voice-guide` (context on what the tone actually sounds like in
this client's voice, useful when the answer needs to say *how* to write in
that tone, not just that it performs well).

**Cite**: the `tone` atom(s) and any supporting `insight`.

**No insight yet**: point at `/ci-analyze` (tone × engagement/retention is
one of its weekly cuts) or `/ci-onboard` if `tones/` doesn't exist at all yet.

## 4. What to build next

**qmd query**:
- `lex`: `"recommendation what to build next"`
- `vec`: `"what content should be created next based on what has worked"`
- `intent`: `"actionable content recommendation with evidence"`

**Read in full**: `recommendations` (status: proposed/accepted/rejected/
testing/validated — read `## Status` and prefer surfacing `proposed`/
`testing` ones as "next" rather than `rejected`), `insight` (the evidence a
recommendation's `## Evidence` section is built from), `pillars` (a
recommendation that's really "post more in pillar X" cites the pillar atom).

**Cite**: the `recommendation` atom(s), plus the `insight`/`pillar` atoms
they cite as evidence.

**No insight yet**: point at `/ci-analyze` for weekly recommendations, or
`/ci-onboard` if no pillars/hooks/tones baseline exists yet to recommend
from.

## 5. Build my daily/weekly calendar

This is `ci-calendar`'s own job, not a read-only `ci-ask` recipe answered
inline — but when a question asks for it via `ci-ask`, or `ci-calendar`
itself needs to gather context before writing the brief note, the read
pattern is:

**qmd query**:
- `lex`: `"pillar hook tone recommendation calendar"` plus, when checking a
  specific candidate topic hasn't run recently, the literal topic words
  (e.g. `"morning routine reel"`)
- `vec`: `"what should the next post be about, in what format, tone, and when"`
- `intent`: `"calendar brief construction: topic, format, timing"`

**Read in full**: `pillars`, `hooks`, `tones` (identity atoms — what
categories exist and their `## Performance`), `insight` and `recommendation`
(what's working and what's proposed next), and the latest `snapshot`/`account`
atom's `## Best Times` for posting-time evidence. Also read `hot.md`'s "Open
Questions" section directly (not via qmd — it's a root file, not an atom) for
anything the client still needs to weigh in on before scheduling around it.

**Additional check**: before proposing a topic, run one more qmd `query`
scoped to `<slug>` with `lex`/`vec` naming that exact topic/pillar to confirm
it wasn't covered in the last ~2 weeks of `posts` — if it was, either pick a
different angle/hook or note explicitly why repeating it now is deliberate.

**Cite**: every calendar slot's "why the data supports it" line cites the
specific `post`, `insight`, `pillar`, `hook`, and/or `snapshot` atom(s) behind
the choice — a brief with no citation is a guess, not a brief.

**No insight yet**: a calendar can still be built from pillars/hooks/tones
alone (they don't decay), but say plainly when a slot's timing or topic choice
has no supporting `insight`/`recommendation` yet, rather than inventing an
evidentiary link that isn't there.

## Generic recipe for ad-hoc questions

For a question that doesn't fit the five shapes above:

1. Restate the question as one `lex` phrase (literal keywords) and one `vec`
   phrase (a natural-language restatement), with an `intent` describing the
   kind of answer wanted (comparison, single-fact lookup, trend-over-time,
   list, etc.).
2. `query` scoped to `qmd_collection`, no category filter.
3. Look at what categories the results actually came from and read those
   atoms in full (not a fixed category list — let the results tell you where
   the answer lives).
4. If results lean on `post`/`snapshot`/`baseline` atoms only (raw performance
   data, no synthesis), treat the answer as descriptive-only and say so; if
   the question asked for a judgment ("best", "should I") with no `insight`/
   `recommendation` atom backing it, apply the same "no insight yet → point at
   `/ci-analyze` or `/ci-onboard`" rule as above rather than inventing a
   verdict from raw numbers.
5. Same citation and read-only rules as every recipe above: cite every atom
   used, never write anything, never call Composio (`ci-ask` has no Composio
   gate in `guards.md` because it makes no Composio calls at all).
