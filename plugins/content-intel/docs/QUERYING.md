# Querying the vault

After atoms are promoted via `/wiki-ingest`, ask questions via:
- **`/ci-ask <question>`** (recommended) — smart recipe selection, cites atoms
- **`/wiki-query` + qmd** (advanced) — direct hybrid search, JSON output
- **qmd CLI** (power users) — neighborhood packs, raw collection queries

## 5 recipe types

content-intel recognizes five question patterns. `/ci-ask` automatically picks the right recipe and query approach.

### 1. Content type × engagement

**Pattern:** "Which [format|type|style] gets more [engagement metric]?"

**Examples:**
- "Which content type gets more comments?"
- "Do Reels or Carousels drive more engagement?"
- "What format has the highest save rate?"
- "Does Instagram or YouTube get more views?"

**Query approach:**
- Find post atoms grouped by `format` (reel, image, carousel, video, short)
- Compute median `engagement_rate`, `comment_rate`, `save_rate` per format
- Compare formats; cite top 3 formats by metric
- Evidence: example post atoms with full metrics

**Atoms queried:** post, baseline

**Example response:**
```
Carousels get 2.1× the comment rate of Reels (4.2% vs 2.0%).
Over 28 posts (Aug–Sep), carousel median engagement is 4.2%, 
whereas Reels average 2.0%.

Top 3 formats by engagement rate:
1. Carousel: 4.2% (8 posts)
2. Image: 3.1% (5 posts)
3. Reel: 2.0% (15 posts)

Examples:
- [[acme_inc/posts/ig-2026-09-01-carousel-mindset]] (4.8% engagement)
- [[acme_inc/posts/ig-2026-08-25-carousel-habits]] (4.1% engagement)
```

### 2. Audience × content

**Pattern:** "What [audience|persona|segment] engages with [topic|tone|pillar]?"

**Examples:**
- "Who engages with educational content?"
- "What audience does direct tone resonate with?"
- "Which personas interact most with career-focused posts?"
- "What type of person comments on Reels?"

**Query approach:**
- Find audience-insight atoms + persona atoms tagged with topic/tone
- Cross-reference with post atoms (edges: exemplifies, derived_from)
- Aggregate comment themes, questions, roles
- Cite insight atoms + posts

**Atoms queried:** audience-insight, persona, post, insight

**Example response:**
```
Busy founders engage most with career-focused content.
From comments on [[acme_inc/posts/ig-2026-09-02-story]] and [[acme_inc/posts/ig-2026-08-30-carousel]],
the "busy founder" persona accounts for 35% of comments, often asking about 
scaling strategies and time management.

[[acme_inc/audience-insights/career-followers]] notes:
"This segment values actionable, time-efficient advice. Common questions:
'How do you balance X and Y?', 'Quick tip for Z?'"

Posts that resonate:
- [[acme_inc/posts/ig-2026-09-01-morning-routine]] (40% busy founder comments)
- [[acme_inc/posts/ig-2026-08-28-productivity-hack]] (38% busy founder comments)
```

### 3. Tone × engagement

**Pattern:** "[Does|Do] [tone] [format/hook] [work|drive|resonate]?"

**Examples:**
- "Does contrarian hook work on Reels?"
- "Do direct tone posts get more shares?"
- "Does storytelling engage my audience?"
- "Is inspirational tone effective on Carousels?"

**Query approach:**
- Find tone atoms + hook atoms (with confidence scores)
- Filter post atoms by tone/hook
- Compute median metrics per tone/hook combo
- Compare vs baseline; cite examples

**Atoms queried:** tone, hook, post, baseline

**Example response:**
```
Contrarian tone drives 2.1× more comments than direct (3.8% vs 1.8%).
Across 12 contrarian posts (Aug–Sep), median comment rate is 3.8%.
Direct tone averages 1.8% (baseline: 2.3%).

This data comes from [[acme_inc/tones/contrarian]] (8 posts exemplify) 
and [[acme_inc/tones/direct]] (5 posts).

Top performers with contrarian tone:
- [[acme_inc/posts/ig-2026-09-01-morning-routine]] (4.2% comments, "Your routine is wrong")
- [[acme_inc/posts/ig-2026-08-29-mindset]] (3.9% comments, "Don't do this mistake")

Note: Contrarian tone has medium confidence (0.75 avg); verify in Obsidian if needed.
```

### 4. What to build next

**Pattern:** "What should I [build|create|post]?" or "[What|Which] [topic|format] [should|can] I [focus on|develop]?"

**Examples:**
- "What should I build next?"
- "Which topic should I focus on?"
- "What format should I try?"
- "How can I improve my content?"

**Query approach:**
- Find recommendation atoms (current week + previous 2 weeks)
- Find insight atoms (what's working, what's not)
- Cross-reference with post atoms to show evidence
- Prioritize by evidence weight + recent insights

**Atoms queried:** recommendation, insight, post

**Example response:**
```
Post more carousels with contrarian hook (2–3/week vs current 1/week).

Recommendations:
1. [[acme_inc/recommendations/2026-w36-more-carousels]]
   Carousels are your highest-engagement format (4.2% vs 2.0% Reels).
   Evidence: [[acme_inc/insights/2026-w36-carousel-comment-rate]]

2. [[acme_inc/recommendations/2026-w36-test-direct-on-carousel]]
   You've tested direct tone only on Reels; try it on Carousel.
   Evidence: [[acme_inc/insights/2026-w36-tone-reach]] (direct tone reaches 15% wider)

3. [[acme_inc/recommendations/2026-w36-reduce-reel-frequency]]
   Reels are your lowest-engagement format and take 3× longer to produce.
   Evidence: [[acme_inc/posts/*]] (Reel median 2.0% engagement, Carousel 4.2%)

Next week's focus: Carousel + contrarian + educational tone.
```

### 5. When to post (calendar)

**Pattern:** "When should I post?" or "[What|What time] [should|can] I [post|publish]?"

**Examples:**
- "When should I post?"
- "What time gets the most engagement?"
- "When is my audience most active?"

**Query approach:**
- Find brief atoms (calendar entries with evidence timestamps)
- Find account snapshot atoms (online_followers hour distribution)
- Cross-reference with post atoms to show historical best times
- Cite hour/day-of-week data

**Atoms queried:** brief, snapshot, post

**Example response:**
```
Post weekdays 09:00–10:00 AM and 6:30–7:30 PM (your peak online hours).

Calendar briefs for next week:
- [[acme_inc/briefs/b-2026-09-08-carousel]] (Mon 09:00, contrarian hook, Carousel)
- [[acme_inc/briefs/b-2026-09-09-reel]] (Tue 18:30, story hook, Reel)
- [[acme_inc/briefs/b-2026-09-10-carousel]] (Wed 09:30, educational hook, Carousel)

Peak online activity (from [[acme_inc/snapshots/2026-09-01-instagram]]):
- Weekday 09:00–10:00 AM (347 online followers avg)
- Weekday 6:30–7:30 PM (298 online followers avg)
- Weekend activity is 40% lower

Historical proof: posts published at 09:00 get 18% more views within 1h.
```

---

## Using `/ci-ask`

### Syntax

```bash
/ci-ask "Your question here"
```

### What it does

1. Analyzes your question against the 5 recipe patterns
2. Selects the closest match
3. Runs qmd queries scoped to your vault collection (`<slug>`)
4. Synthesizes an answer with citations
5. Prints atom links (e.g., `[[acme_inc/posts/…]]`)

### Examples in action

**Q: "Which content type gets more comments?"**
```bash
/ci-ask "Which content type gets more comments?"
```
→ Matched recipe: Content type × engagement  
→ Queried: post atoms grouped by format  
→ Answer: Carousels get 2.1× more comments than Reels  
→ Evidence: 8 carousel posts (median 4.2%), 15 Reel posts (median 2.0%)

**Q: "Does contrarian hook work on Reels?"**
```bash
/ci-ask "Does contrarian hook work on Reels?"
```
→ Matched recipe: Tone × engagement  
→ Queried: hook atoms (contrarian) + post atoms (format=reel)  
→ Answer: Contrarian Reels average 2.8% engagement vs 2.0% baseline  
→ Evidence: 5 contrarian Reels; top example gets 3.2% engagement

**Q: "What should I build next?"**
```bash
/ci-ask "What should I build next?"
```
→ Matched recipe: What to build next  
→ Queried: recommendation atoms (this week + 2 prior) + insight atoms  
→ Answer: Post more carousels; reduce Reel frequency  
→ Evidence: Carousel median 4.2%, Reel median 2.0%; 3 recommendations

---

## Querying qmd directly (power users)

There is no `/wiki-query --collection --query` command and no `qmd`
CLI/`neighborhood` subcommand in this stack — every skill (and any manual
query) goes through the `mcp__qmd__query` MCP tool (plus `get`/`multi_get` to
read a specific atom by path once `query` has surfaced it). See
`references/query-recipes.md` for the full convention and worked recipes;
summary:

- Every `query` call sets `collections: ["<qmd_collection>"]` (from
  `content-intel.config.yaml`'s `qmd_collection`, == the vault slug) — never
  query across collections/clients.
- Every `query` call supplies both a lexical sub-query (`lex`, short literal
  keywords) and a vector sub-query (`vec`, a fuller natural-language
  question), plus an `intent` string describing the kind of answer wanted.
- After `query` returns candidate atom paths, read the full atom file for
  each one — never answer from qmd's snippet/summary alone.

### Example

```
mcp__qmd__query({
  "collections": ["acme_inc"],
  "lex": "format engagement rate comment rate",
  "vec": "which content format or post type gets more comments or higher engagement",
  "intent": "comparative metric finding across content formats"
})
```
→ Returns candidate atom paths (posts, insights, recommendations); read each
full file, then cite findings as `[[acme_inc/<plural>/<stem>]]` wikilinks.

```
mcp__qmd__get({"path": "acme_inc/posts/ig-2026-09-01-carousel"})
```
→ Returns that single atom's full content.

---

## Common queries by goal

### Goal: Understand format performance

| Question | Recipe | Atoms |
|----------|--------|-------|
| "Which format gets most engagement?" | Content type × engagement | post, baseline |
| "What's the difference between Reel and Carousel?" | Content type × engagement | post, baseline |
| "Do Carousels drive more saves?" | Content type × engagement | post, baseline |

### Goal: Understand audience

| Question | Recipe | Atoms |
|----------|--------|-------|
| "Who comments on my posts?" | Audience × content | audience-insight, post |
| "What questions does my audience ask?" | Audience × content | audience-insight, post |
| "What tone resonates with my audience?" | Tone × engagement | tone, audience-insight, post |

### Goal: Content strategy

| Question | Recipe | Atoms |
|----------|--------|-------|
| "What should I build next?" | What to build next | recommendation, insight, post |
| "What topic should I focus on?" | What to build next | recommendation, pillar, insight |
| "Am I repeating topics?" | Audience × content (cross-pillar) | pillar, post, insight |

### Goal: Scheduling & timing

| Question | Recipe | Atoms |
|----------|--------|-------|
| "When should I post?" | Calendar | brief, snapshot, post |
| "What time gets most views?" | Calendar | snapshot, post |
| "What day should I post?" | Calendar | brief, snapshot, post |

---

## Limitation

- **Questions about closed items** — If you haven't run `/ci-onboard` yet, there's no baseline, no insights, no recommendations. Run `/ci-onboard --posts 100` first.
- **Real-time metrics** — Queries return last-refreshed metrics (24h/7d/30d old). For live metrics, check `/ci-status`.
- **Personal data** — Comments are never attributed to individuals; roles/personas only (e.g., "busy founder", not "@john_doe").
- **Future predictions** — Atoms are historical analysis, not forecasts. Calendar briefs are data-grounded suggestions, not guarantees.

---

## Tips

1. **Be specific** — "Does contrarian work?" (ok) vs "Hooks?" (too vague)
2. **Ask about recent data** — "Last week's performance" → insights from Mon report
3. **Compare formats, not posts** — "Carousel vs Reel engagement?" (good) vs "Why did post X underperform?" (requires deep-dive)
4. **Cite atoms back** — If an answer links to `[[acme_inc/posts/abc]]`, open it in Obsidian to see raw data
5. **Verify confidence** — Post atoms carry `hook_type_confidence`, etc.; low confidence (<0.65) means the inference is uncertain

---

## See also

- `docs/ARCHITECTURE.md` — query layer, data flow
- `references/query-recipes.md` — full recipe definitions + qmd sub-query templates
- `references/raw-note-spec.md` — frontmatter fields you can query
