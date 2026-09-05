---
name: ci-doctor
description: >-
  Verifies every Composio-backed capability content-intel depends on for one
  client workspace — Instagram media/insights/comments/stories, Deepgram
  transcription (judged live on the newest Reel), YouTube Data API v3, IG
  publish-tool schema (never called), IG DMs (only with consent), and the
  vault/contract/qmd wiring — then writes _state/capabilities.json and
  CAPABILITIES.md so every other ci-* skill knows what it can trust. Trigger:
  "/ci-doctor", the line ci-init prints after a restart, and the quarterly
  scheduled-task prompt ("/ci-doctor --quick").
model: sonnet
---

# ci-doctor

content-intel's health check: it discovers and pins the Composio tool slugs
this client's account actually exposes, probes each one for real (except
publish, which is schema-only), asks the two things only a human can answer
(transcript quality, account balances/plan), and turns all of that into the
six operational gates (`ingest, onboard, analyze, transcription, publish,
inbox`) every other skill's Step-0 reads. It never writes raw notes, never
calls `/wiki-ingest`, and never touches the governed root.

## Step 0 — guards

Run `references/guards.md` verbatim, steps 0–2 and 4–6, in order. **Step 3
(capabilities gate) does not stop this skill** — `ci-doctor` is one of the
two skills explicitly allowed to proceed with no `_state/capabilities.json`
(the first-ever run has nothing to read yet). Step 5 (staleness): a
first-ever doctor run will see `staleness.py` exit `3` ("no ingest has ever
run", per guards.md §5) — `ci-doctor` treats exit `3` the same as exit `0`
here (not stale, just new) since it exists precisely to run before any
ingest has happened, and does not print the stale banner. Step 6 (budget
reservation) — see §2 below for the actual estimate to pass.

## 1. Composio reachability (before anything else)

Check whether any a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) tool is available to you right now. If
none is: stop and print exactly:

```
Composio is not connected. Run: claude mcp add --transport http composio https://connect.composio.dev/mcp
then /mcp to authorize, then re-run /ci-doctor.
```

Write `_state/capabilities.json` with everything `not_verified`/`null`,
`composio.status: "blocked"`, all six gates `"blocked"` (see
`references/gates.md` — Global Stops), and render `CAPABILITIES.md` from it
before stopping, so the user has a record even of "nothing is connected yet".

If Composio tools ARE available, make the first discovery call
(`references/checklist.md` row 1). A `401` here (or at any later call this
run) means: stop the entire run immediately, print:

```
Composio auth expired — run /mcp to re-authorize, then re-run /ci-doctor.
```

write capabilities.json with whatever was gathered before the 401 plus the
Global-Stop gate values from `references/gates.md`, render CAPABILITIES.md,
and stop. Never retry a 401.

## 2. Budget reservation

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> --reserve 25
```

(`--reserve 8` for `--quick`.) On refusal (non-zero exit / `ok: false`),
print the reason verbatim plus the budget-exhaustion line from guards.md §6
and stop — do not proceed to any Composio call.

## 3–12. Run the checklist

Work through `references/checklist.md` top to bottom (or, for `--quick`,
only the rows marked ✓ in its "quick" column — and refuse with "Run the full
`/ci-doctor` at least once first — no pinned tool_slugs found" if
`_state/capabilities.json.composio.tool_slugs` doesn't exist yet). For each
row: make the call (or ask the user, for the two 0-call rows), record the
result at the JSON path shown, and apply `composio-conventions.md`'s error
taxonomy for anything that isn't a clean pass (400 → drop-and-retry-once;
403 → null-and-continue; 429 → stop that platform for the rest of this run,
mark the remaining rows for it `not_verified`). Use `references/
metric-candidates.md` for the literal metric-group strings rows 15–18 send.
Follow the identity-mismatch hard-stop rule under checklist.md's "Identity +
media probes" section exactly — it skips rows 15–19, 21, 23–24 for IG only,
YouTube and vault checks still run.

**Deepgram (checklist row 23) happens immediately, inline** — do not defer
it to the end of the run. The moment the Execute returns, print the raw
transcript text verbatim in a fenced code block (no editing, no
summarizing), then ask in plain chat: *"How's that Deepgram transcript —
good, usable, or poor?"* and wait for the answer before continuing to the
next row. Then ask the two user-reported questions (rows 24–25) the same
way, in plain chat, whenever convenient in the run (they don't have to be
back-to-back with row 23).

**DMs (rows 27–28)**: always ask consent first, verbatim, before touching
any conversations tool. A "no" is a complete, valid answer — move on, gate
stays `not_verified`, no error.

## 13. `--record` (developer flag — sanitizes and captures fixtures)

When `--record` is passed: for every Execute call this run actually makes,
save the **raw** response first to
`${CLAUDE_PLUGIN_ROOT}/tests/scratch-workspace/doctor-record/<run_id>/<row-number>-<tool_slug>.raw.json`
(scratch, never committed). Then produce a **sanitized** copy — strip
`connected_account_id`, any OAuth/bearer token, every commenter/participant
username or handle other than the client's own account (per `templates/
vault/CLAUDE.md` §2's hard exclusions), DM thread contents (row 28 already
only records a count, so there's nothing to strip there), and exact
geolocation/demographic breakdowns finer than the account-level buckets — and
write it to `${CLAUDE_PLUGIN_ROOT}/tests/fixtures/composio/<instagram|
youtube|deepgram>/<tool_slug_snake>.recorded.json`, then append one entry to
that directory's `manifest.json` (`{"tool": "<SLUG>", "match": {}, "file":
"<platform>/<file>.json"}` — tighten `match` by hand afterward if the new
fixture would shadow an existing one for the same tool). Never write a raw
(unsanitized) file anywhere under `tests/fixtures/`. `--record` does not
change any pass/fail logic or gate computation — it only adds this side
capture.

## 14. Gate computation

Apply `references/gates.md` top to bottom: Global Stops first, then each
platform section, letting a later row only ever move a gate to a worse
value, never better. Compute all six gates even when some rows were skipped
(identity mismatch, DM consent declined, `--quick`) — a skipped row simply
leaves its gate at whatever the earlier rows already set, or `not_verified`
if nothing touched it yet.

## 15. Write outputs

**`_state/capabilities.json`** — construct the object per
`schema/capabilities.schema.json` exactly (top-level `additionalProperties:
false`, so no keys beyond `verified_at, composio, instagram, youtube,
transcription, vault, gates, user_reported, issues`). Use the shape in
`composio-conventions.md`'s slug-pinning example for `composio.tool_slugs` /
`composio.connected_account_ids`. Set `verified_at` to `cilib.now_iso()`
(shell out to `python3 -c "import sys; sys.path.insert(0,'${CLAUDE_PLUGIN_ROOT}/scripts'); import cilib; print(cilib.now_iso())"`
rather than guessing the timestamp format). Write with the Write tool —
there is no dedicated doctor script; this file's construction is the skill's
own job.

**`CAPABILITIES.md`** — human-readable render of the same data, at the
vault root (never an atom, never read by `/wiki-ingest`). Structure:

```markdown
# Capabilities — <client_name>

Last verified: <verified_at> (<full|quick> run)

| Area | Status | Detail | What this means for you |
|---|---|---|---|
| Instagram | PASS | media list, insights (core), comments, stories all ok | Full IG ingest available. |
| Instagram — profile-action metrics | DEGRADED | `follows` unsupported on 1 feed post | Some posts will show `follows: null` in reports; not fixable from this end. |
| YouTube | PASS | channel stats, uploads, video details, comments ok | Full YT ingest available. |
| YouTube captions | DEGRADED | list ok, download 403 on tested video | Some videos won't have a transcript; expected, not a bug. |
| Transcription (Deepgram) | PASS | user rated sample "usable" | IG Reels will get transcripts; review low-confidence ones before trusting hook_line. |
| Publish | PASS (schema only) | create+publish container tools found | Not used in Phase 1 — recorded for later. |
| Inbox / DMs | NOT VERIFIED | consent declined | Ask again next full doctor run if you change your mind. |
| Vault | PASS | contract pinned, qmd collection wired | — |
| **Gate: ingest** | DEGRADED | | `/ci-ingest` will run but some metrics come back null. |
| **Gate: onboard** | OK | | `/ci-onboard` ready. |
| **Gate: analyze** | OK | | `/ci-analyze` ready. |
| **Gate: transcription** | OK | | |
| **Gate: publish** | OK | | Phase 2 only — no effect today. |
| **Gate: inbox** | NOT VERIFIED | | |
```

One row per finding worth surfacing (not one row per `checklist.md` line —
collapse clean passes into a single "Instagram: PASS" row, and give a
dedicated row to every `degraded`/`blocked`/`not_verified` finding plus every
gate). PASS/DEGRADED/FAIL/NOT VERIFIED map 1:1 to ok/degraded/blocked/
not_verified — always use these four words, uppercase, so a human scanning
the table (or a future `ci-status` reading it) can grep them.

## 16. `--quick`

Requires a prior full run (see §3–12). Runs only `checklist.md`'s ✓ rows
(≈8 calls: IG media list+identity, IG core insights on one Reel, IG
comments, YT channel stats, uploads playlist, one video-details batch,
captions list, YT comment threads) plus the same vault checks (rows 35–38,
0 calls). Skips: discovery/re-pinning (reuses existing `tool_slugs`),
Deepgram, stories, comment replies, publish re-check, DMs, the two
user-reported questions (carries forward the previous run's
`user_reported` block unchanged). Recomputes gates from whatever this
quick pass found, leaving any gate this pass didn't touch at its **previous**
value rather than resetting it to `not_verified` (a quick run should narrow
information, never erase it) — annotate `verified_at` and note "quick" in
CAPABILITIES.md's header so the reader knows Deepgram/stories/etc. weren't
re-checked this time.

## Output format (every run, full or quick)

End the run's final message with:
1. The same PASS/DEGRADED/FAIL/NOT VERIFIED table from CAPABILITIES.md
   (compact — gates only, one line each, is enough for chat).
2. Total Composio calls made this run, logged via
   `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault_path> --log-call ci-doctor <n>`.
3. Exactly one next-step line, chosen by the worst gate:
   - all gates ok/not_verified → `Capabilities look good. Run /ci-ingest full --limit 5 to try a real ingest.`
   - any gate degraded, none blocked → `Some capabilities are degraded (see the table above) but /ci-ingest full will still work — just expect the caveats noted.`
   - any gate blocked → `Fix the blocked item(s) above, then re-run /ci-doctor before running /ci-ingest or /ci-onboard.`

## Failure handling summary

| condition | this skill's response |
|---|---|
| Composio absent | write capabilities.json (all blocked) + CAPABILITIES.md, print the `claude mcp add`/`/mcp` line, stop. |
| Composio `401` (any call) | stop immediately, write partial capabilities.json + CAPABILITIES.md with Global-Stop gate values, print re-auth line. |
| Composio `429` on one platform | stop calling that platform for the rest of this run, mark its remaining rows `not_verified`, continue the other platform and the vault checks, note the deferral in `issues`. |
| IG identity mismatch | skip the rest of the IG-specific rows (per checklist.md), continue YouTube + vault, set gates per `gates.md`. |
| Vault contract drifted (guards.md §4) | the guard itself stops the whole skill before step 1 — no capabilities.json is written or touched this run. |
| `--quick` with no prior full run | refuse with the one-line message in §16, do not fabricate a capabilities.json. |
| `budget.py --reserve` refuses | stop before any Composio call, per guards.md §6. |

## References map

| file | holds |
|---|---|
| `references/guards.md` | Step-0 preamble every skill shares (not duplicated here). |
| `references/composio-conventions.md` | meta-tool usage, slug-pinning shape, error taxonomy, call counting, current IG metric names, ms→s unit rule. |
| `references/checklist.md` | the exact numbered rows this skill runs — tool display names, args, pass criteria, json paths, per-row call counts, `--quick` membership. |
| `references/metric-candidates.md` | the literal metric-group strings for IG insights probes and the YouTube `part`/field names, plus why groups are split the way they are. |
| `references/gates.md` | the finding → gate → effect table that turns checklist results into the six gate values. |
| `schema/capabilities.schema.json` | the exact JSON Schema `_state/capabilities.json` must validate against. |
| `templates/vault/CLAUDE.md` §2 | hard exclusions (no commenter usernames, no DM text) that also govern what `--record` may keep in a fixture. |

Next step for the user is always the one line printed at the end of the run
(see "Output format" above) — never phrase it differently.
