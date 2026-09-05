# Phase A — the intake brief

Six questions, asked once, in one message, numbered. They are the only things
in the whole onboarding run that the data cannot tell us: everything else
(what she posts, how it performs, how her audience talks) is inferred from the
account itself in Wave 3. Ask them before Wave 1 starts so the backfill and
the client's stated intent land in the vault together.

## Rules

- **One message, six numbered questions, then wait.** Do not interleave them
  with progress output and do not start Phase B until an answer comes back.
- **Never answer on the client's behalf.** No inferred goals, no guessed
  offer, no handle taken from a URL she pasted earlier in the session. A
  scheduled-task prompt that runs `/ci-onboard` unattended says explicitly
  "Do not answer intake questions on my behalf" — honour it: if there is no
  human to answer, write the brief note with `(not yet answered)` for each
  missing field, record each as an Open Question, and continue.
- **Short answers are fine.** Two words for question 5 is a complete answer.
  Push back only when an answer is self-contradictory, and only once.
- **A refusal is data.** "I don't know who my audience is" is a legitimate
  answer — record it verbatim; Wave 3's persona note then leans on comment
  evidence and says so.
- Answers are the client's *stated* intent, not truth. Wave 3 treats a stated
  audience that the comment evidence contradicts as a finding worth naming in
  the state-of-account note, never as an error to correct silently.

## The six questions

1. **Goal.** "What is this account for over the next six months — the one
   outcome that would make it a success?" (Fills `goals`.) One sentence. If
   she names several, ask which is first.
2. **Offer.** "What do you sell, or want people to do after they follow you —
   a course, a service, a booking, a mailing list, nothing yet?" (Fills
   `offer`.) "Nothing yet" is a valid, common answer and changes what
   `cta_type` distributions mean in Wave 3.
3. **Audience.** "Who do you think you're talking to — describe the person you
   picture watching?" (Fills `audience_stated`.) Free text; do not offer a
   menu. Wave 3 compares this against the personas mined from comments.
4. **No-go topics.** "What must this account never post about, or never say?"
   (Fills `no_go_topics`, a list.) Wave 3 checks the pillar set against it and
   flags any pillar that grazes a no-go.
5. **Success metric.** "Which number do you actually watch — followers, saves,
   comments, DMs, bookings?" (Fills `success_metric`.) One value. This decides
   which ratio leads the state-of-account note and which column the weekly
   report orders by later.
6. **Capacity.** "How many posts a week can you realistically shoot and
   publish, and what days do you film?" (Fills `posting_capacity`, free text
   including the filming days.) `/ci-calendar` reads this; a calendar built
   over a capacity the client cannot meet is worse than no calendar.

## client.json merge

Merge into `<vault>/_state/client.json`, preserving every existing key
(`client_slug`, `client_name`, handles, `timezone`, `created`, `onboarded`,
`last_*`):

```json
{
  "goals": "<answer 1>",
  "offer": "<answer 2>",
  "audience_stated": "<answer 3>",
  "no_go_topics": ["<answer 4 item>", "..."],
  "success_metric": "<answer 5>",
  "posting_capacity": "<answer 6>",
  "brief_captured_at": "<ISO datetime>"
}
```

Write with `json.dumps(obj, indent=1)` so the file keeps the shape
`init_vault.py` created. An unanswered question is stored as `null`, never as
an empty string and never as a guess.

## `<date>-client-brief.md`

One analysis note, one `##` section, category `account`. The section becomes
(or extends — `account` is an identity category) the account atom at
`<slug>/accounts/<handle>-overview.md`, so its title must be the account's
canonical title and its `stem` must be the handle-based one the account atom
already uses.

```markdown
---
source_path: "analysis:<date>-client-brief"
file_name: "<date>-client-brief.md"
extracted_at: "<ISO datetime>"
analysis_date: "<date>"
analysis_kind: "onboard-brief"
stale_data: false
produced_by: "ci-onboard"
---
# Client brief — <Client name> (<date>)

## <Client name> (@<ig_handle>)
category: account
stem: overview

**Profile**: <Client name> posts on Instagram as `@<ig_handle>` and on YouTube
as `<yt_handle>`, in the <timezone> timezone. ^[extracted]

**Goals**: <answer 1, quoted or closely paraphrased — her words, not a
rewrite>. ^[inferred]

**Offer**: <answer 2>. ^[inferred]

**Stated audience**: <answer 3>. This is what the client believes; the
personas in `<date>-personas.md` are what the comment evidence shows.
^[inferred]

**Constraints**: never posts about <answer 4 items>. Capacity: <answer 6>.
^[inferred]

**Success metric**: <answer 5> — the number this account is steered by.
^[inferred]

**Open questions**
- [ ] <any of the six left unanswered, one line each>
```

Notes on this layout:

- The `**Profile**` bold label promotes to the account atom's `## Profile`
  section; `**Goals**` to `## Goals`; the rest fold into `## Profile` /
  `## Open Questions` at the author's discretion per
  `contract/atoms.md` (account floor is `## Summary` AND `## Profile`).
- Client answers are `^[inferred]` — they are stated intent, not measured
  fact. Only the handles/timezone line, which comes from `client.json`, is
  `^[extracted]`.
- No `###` headings, no second `##` — one section, one atom.
- Every unanswered question also goes to `hot.md ## Open Questions` in the
  Wave-3 Open Questions append step, not here (one append, one place).
