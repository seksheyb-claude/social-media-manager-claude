# Hook taxonomy (closed, 14 values)

`hook_type` names how the first ~15 spoken words (or the first caption line
for static posts) grab attention. Pick exactly one. Values are kebab-case in
atom stems and snake_case in raw frontmatter (`bold_claim` ↔ `hooks/bold-claim`).

| value | definition | typical opener |
|---|---|---|
| question | opens with a direct question to the viewer | "Do you actually rest on Sundays?" |
| contrarian | disagrees with a common belief | "Your morning routine is making you slower." |
| bold_claim | asserts a strong, specific outcome or fact | "This one habit doubled my energy." |
| story_open | starts mid-story, personal anecdote | "Last Tuesday I almost quit." |
| how_to | promises a method or steps | "Here's how I plan my week in 12 minutes." |
| listicle | promises a numbered list | "3 things nobody tells you about…" |
| curiosity_gap | withholds the key fact deliberately | "Nobody talks about the real reason…" |
| pain_point | names the viewer's problem first | "If you're exhausted by 3 pm…" |
| social_proof | leads with results, clients, numbers | "After 200 clients I noticed…" |
| direct_address | addresses a specific audience segment | "Solo founders, this is for you." |
| demonstration | shows the thing immediately, minimal words | on-screen action, hook line ≤5 words |
| humor | joke, exaggeration, self-deprecation | "Me pretending my to-do list is optional." |
| news_trend | rides a current event or trend sound | "Everyone's doing X this week…" |
| other | none of the above fits | — |

## Decision table

1. Take `hook_line` (transcript first; else caption first line; else title).
2. If it ends with `?` → `question` (unless it is rhetorical setup for a
   contrarian claim in the next sentence → `contrarian`).
3. If it negates a common belief ("isn't", "stop", "wrong", "myth") → `contrarian`.
4. If it contains a number + noun list promise ("3 ways", "5 things") → `listicle`.
5. If it starts with "how", "here's how", "the way I" → `how_to`.
6. If it names the viewer's state or struggle ("if you…", "when you…", "tired of") → `pain_point`.
7. If it names a segment ("founders", "moms", "designers") in the first 5 words → `direct_address`.
8. If it cites results/clients/numbers about the creator → `social_proof` (or `bold_claim` when no evidence is offered).
9. If it withholds ("the real reason", "nobody tells you", "what they don't say") → `curiosity_gap`.
10. If it is a first-person past-tense anecdote → `story_open`.
11. If hook_line ≤5 words and the format is a reel with on-screen action → `demonstration`.
12. Jokes/irony → `humor`; trend/sound/news references → `news_trend`.
13. Else `other`.

## Confidence

`hook_type_confidence`: 0.9 when one rule fires unambiguously on a transcript
hook; 0.7 when two rules compete or the source is the caption; 0.5 when the
source is the title only or the transcript is `low_confidence`. Below 0.7 the
weekly report asks the client to confirm.
