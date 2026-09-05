# Scheduled tasks for cloud agents / cron

The `/ci-schedule` command prints these prompts with `{{WS}}` and `{{VAULT}}` substituted. Use them with:
- Claude Code cloud agents (e.g., `/schedule ci-onboard-task "prompt text"`)
- Cron jobs (e.g., `claude --schedule "Daily 06:00" "prompt text"` via the SDK)
- A third-party scheduler (GitHub Actions, n8n, Zapier) calling the Claude API with the prompt

**Note on `/wiki-ingest` Checkpoint 1:** The weekly and bi-weekly prompts include human checkpoints at Checkpoint 1 (atomization approval). In Phase 1, the automation pauses there and waits for the user to answer the checkpoint prompt in that session. Fully unattended operation would need an `--auto` mode in wiki-pipeline, which does not exist yet.

---

## One-time task (after setup)

**Trigger:** After `/ci-init` and `/ci-doctor` complete successfully

**Prompt:**
```
Working directory: {{WS}}. Run /ci-doctor --quick. If every gate is ok, run /ci-onboard --posts 100. Do not answer intake questions on my behalf. Finish with the state-of-account brief and the /wiki-ingest instruction.
```

**Expected output:**
- Capabilities report (all gates should be ok)
- Onboarding summary: backfill stats, comment analysis, synthesis summary
- State-of-account brief (open questions, pillar summary, audience profile)
- Instruction: "N raw notes ready. Run: /wiki-ingest {{VAULT}}"

**Next step:** The user manually runs `/wiki-ingest {{VAULT}}` (Checkpoint 1 interactive), approves, and then schedules the recurring tasks below.

---

## Daily task (06:00, or your preferred early morning)

**Trigger:** Cron daily at 06:00 (or similar)

**Prompt:**
```
Working directory: {{WS}}. Run /ci-ingest refresh. No subagents, no transcription. On any gate/budget/auth error print it and stop.
```

**Expected output:**
- Metrics refreshed for posts <24h and <7d old
- Frontmatter updated (body unchanged)
- Summary: "Refreshed N posts. Next /wiki-ingest not needed."

**Duration:** ≈2–5 minutes (≈5 Composio calls)

**Note:** This is lightweight and read-only; safe to run even if last week's `/wiki-ingest` is still pending.

---

## Weekly task (Monday 07:00)

**Trigger:** Cron weekly on Monday at 07:00 (or your preferred week-start)

**Prompt:**
```
Working directory: {{WS}}. Run /ci-ingest full. Then run /wiki-ingest {{VAULT}} for the new raw notes. Then run /ci-analyze, then /wiki-ingest {{VAULT}} again for the analysis notes. If the last successful ingest is >10 days old say so first. End with the report TL;DR, three actions, and the attribution lines I must tick.
```

**Expected output (step by step):**

1. **`/ci-ingest full`**
   ```
   Discovering new posts since 2026-09-02…
   Found 5 new posts, 3 due for 7d refresh.
   [... ingest details ...]
   8 raw notes ready. Run: /wiki-ingest {{VAULT}}
   ```

2. **`/wiki-ingest {{VAULT}}`**  
   (First call: new raw notes from ingest)
   ```
   Atomizing 8 raw notes…
   ✓ 5 posts, 2 stories, 1 snapshot
   → Checkpoint 1: Review and approve? [link] (pauses here)
   ```
   **User must click the link, review in Obsidian, and approve.** Then:
   ```
   ✓ Checkpoint 1 approved
   → Checkpoint 2: Promote M atoms? [link]
   ✓ Checkpoint 2 auto-approved (no flags, user already approved C1)
   ✓ M atoms promoted
   ```

3. **`/ci-analyze`**
   ```
   Analyzing last 7 days…
   Stats: carousel_engagement_rate: 4.2%, reel_engagement_rate: 2.8%
   Hook analysis: contrarian posts 2.1× comment rate of direct
   [... insights ...]
   Report: {{VAULT}}/_raw/analysis/2026-w36-report.md
   Insights: 3 discoveries
   Recommendations: 2 actions
   [... attribution block with checkboxes ...]
   ```

4. **`/wiki-ingest {{VAULT}}`**  
   (Second call: analysis notes)
   ```
   Atomizing 3 analysis notes (report, insights, recommendations)…
   ✓ 3 analysis atoms
   → Checkpoint 1: Review? [link]
   [pauses for user approval]
   ```

5. **Output summary** (when both `/wiki-ingest` calls complete)
   ```
   TL;DR: Carousels are your highest-engagement format this week (4.2% vs 2.8%). Contrarian tone drives 2.1× more comments. Post more carousels with contrarian hook.

   Three actions for next week:
   1. Publish 2–3 carousel posts (contrarian angle)
   2. Reduce Reel frequency (lowest engagement)
   3. Test educational tone on carousel (currently only storytelling)

   Attribution to confirm (tick in {{VAULT}}/hot.md or report atom):
   - [✓ or [ ]] ig-2026-09-05-123 | pillar=Mindset | hook=contrarian | tone=direct | "Your morning routine"
   - [✓ or [ ]] ig-2026-09-04-456 | pillar=Habits | hook=story | tone=storytelling | "Day in my life"
   ```

**Duration:** ≈15–30 minutes wall-clock (parallel agents + pauses at Checkpoint 1)

**Important:** This task pauses at `/wiki-ingest` Checkpoint 1. The user must approve before the second `/wiki-ingest` starts. This is by design (human-in-the-loop gates).

---

## Bi-weekly task (Thursday 18:00, 3.5 days before next week's ingest)

**Trigger:** Cron bi-weekly on Thursday (or your preferred planning day, 3–4 days before the weekly ingest)

**Prompt:**
```
Working directory: {{WS}}. Run /ci-calendar --days 14, then /wiki-ingest {{VAULT}}. Print the calendar.
```

**Expected output:**

```
Generating 14-day calendar…
[Using pillars, hooks, tones, insights, and recent baseline]

2026-09-08 (Mon):
  Format: Carousel
  Pillar: Mindset
  Hook: Contrarian
  Tone: Direct
  CTA: Save + comment
  Suggested time: 09:00 (peak online activity)
  Evidence: Contrarian posts get 2.1× comments; 09:00 is when your founder audience is most active.

2026-09-09 (Tue):
  Format: Reel
  Pillar: Habits
  Hook: Story
  Tone: Storytelling
  CTA: DM for more
  Suggested time: 18:30 (secondary peak)
  Evidence: Habit stories average 15-sec view, storytelling tone drives follows. Evening audience also engages.

[... 12 more briefs ...]

14 calendar briefs ready. Run: /wiki-ingest {{VAULT}}
```

Then `/wiki-ingest {{VAULT}}`:
```
Atomizing 14 brief atoms…
✓ 14 briefs
→ Checkpoint 1: Review? [link]
[pauses for user approval]
```

**Output:** 14 draft brief atoms (one per day/slot). User reviews in Obsidian, then shoots the creative on their own schedule.

**Duration:** ≈5–10 minutes

**Note:** Briefs are drafting aids only. Posting is manual in Phase 1. The user keeps the briefs in Obsidian for reference while creating content.

---

## Quarterly task (every 90 days)

**Trigger:** Cron quarterly (e.g., Sept 5, Dec 5, Mar 5)

**Prompt:**
```
Working directory: {{WS}}. Run /ci-doctor --quick and report changed gates.
```

**Expected output:**
```
Probing Composio capabilities…
✓ Instagram user media: available
✓ Instagram insights: available
✓ Instagram comments: available
✓ YouTube channel stats: available
⚠ Deepgram transcription: low balance (<$5 remaining)
✓ All other gates: ok

Changed gates since last check (2026-06-05):
  - transcription: ok → degraded (balance check added)

Recommendations:
  - Deepgram balance is low; consider upgrading or budget adjustment.

Next check: 2026-12-05 (90 days)
```

**Duration:** ≈1–2 minutes (≈8 Composio calls)

**Purpose:** Catch credential expiry, API changes, Deepgram balance issues before they break scheduled tasks.

---

## How to schedule (examples)

### Claude Code cloud agents

```
/schedule ci-ingest-daily "Working directory: {{WS}}. Run /ci-ingest refresh. No subagents, no transcription. On any gate/budget/auth error print it and stop." --cron "0 6 * * *"

/schedule ci-weekly-full "Working directory: {{WS}}. Run /ci-ingest full. Then run /wiki-ingest {{VAULT}} for the new raw notes. Then run /ci-analyze, then /wiki-ingest {{VAULT}} again for the analysis notes. If the last successful ingest is >10 days old say so first. End with the report TL;DR, three actions, and the attribution lines I must tick." --cron "0 7 * * 1"
```

### Via `mcp__scheduled-tasks__create_scheduled_task`

Call in Claude Code:
```
create_scheduled_task(
  name="ci-ingest-daily",
  description="Daily metrics refresh at 06:00",
  cron_expression="0 6 * * *",
  prompt="Working directory: /path/to/workspace. Run /ci-ingest refresh…",
  workspace_path="/path/to/workspace"
)
```

### Via cron + claude CLI

```bash
# In ~/.config/cron (or your system crontab):
0 6 * * * cd /path/to/workspace && claude --schedule "Daily 06:00" "Working directory: $(pwd). Run /ci-ingest refresh…"
```

---

## Checkpoint 1 approval flow

**Why pauses?** `/wiki-ingest` Checkpoint 1 requires human review before atomization. Phase 1 philosophy: never auto-promote unconfirmed raw notes.

**How to approve:**
1. When the scheduled task pauses, a link is printed: `[Review: vault_path/_raw/instagram/](obsidian://open-vault?vault=VaultName&file=_raw/instagram)`
2. Click to open Obsidian, review the raw notes in context
3. Answer the Checkpoint 1 prompt in the session (there is no approval flag; the pipeline asks and waits)
4. The automation resumes and completes atomization + Checkpoint 2 (which auto-approves if no flags)

**If changes are needed:** Edit the raw note in Obsidian, save, then re-run `/wiki-ingest {{VAULT}}` from scratch.

**Checkpoint 2 auto-approval:** Once Checkpoint 1 is approved and there are no validation flags (gates.py + validate_atom.py pass), Checkpoint 2 auto-approves and atoms are written.

---

## Staleness warnings

Every `/ci-ingest` and `/ci-analyze` prints:

```
⚠ WARNING: Last ingest was 11 days ago. Run /ci-ingest full to refresh.
```

If >21 days since last ingest, analysis is refused:

```
✗ STOPPED: Last ingest was 35 days old. Metrics are stale. Run /ci-ingest full first.
```

## Budget alerts

Before any Composio-heavy operation (`/ci-ingest full`, `/ci-onboard`), a `budget.py --reserve` check runs:

```
Composio budget check:
  Monthly cap: 20,000 calls
  Used this month: 8,500
  This run (est): 350
  After: 8,850 (44% of monthly cap)
  ✓ OK to proceed
```

If approaching 90% (`>18,000`):
```
⚠ WARNING: Near budget cap (18,200 / 20,000). Operations are allowed but use cautiously.
```

If at 90%+, the skill stops:
```
✗ STOPPED: Budget cap exceeded (19,800 / 20,000). No Composio calls permitted. Upgrade your plan or wait for the next billing period.
```

---

## See also

- `docs/BUDGET.md` — model costs, call estimates per operation
- `references/guards.md` — Step-0 preamble (includes staleness + budget checks)
- `references/wiki-handoff.md` — detailed `/wiki-ingest` flow diagram
