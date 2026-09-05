# `--dry-run` / `CI_DRY_RUN` semantics

`dry_run` is true when `content-intel.config.yaml dry_run: true` **or** the
environment variable `CI_DRY_RUN=1` is set (either is sufficient — see
`references/guards.md` step 0). Once true for this run, it holds for every
step below, including inside a fanned-out `ci-raw-worker` (`--backfill` +
`--dry-run` together — the worker's own procedure has the identical check as
its first step).

## The substitution rule

Everywhere this skill (or `ci-raw-worker`) would call an a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names)
tool, call this instead:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/dryrun_fixture.py --tool <SLUG> --args '<json args>'
```

`<SLUG>` is the **same pinned slug string** you would have passed to the real
Execute call (from `_state/capabilities.json.composio.tool_slugs`, looked up
by the same content-intel-internal key as always) — dry-run does not change
which slug you resolve, only what actually executes. `<json args>` is the
same input object you would have sent to Execute.

**When `_state/capabilities.json` does not exist yet** (a fresh dry-run test
workspace, e.g. `tests/fixtures/workspace` — no `ci-doctor` has run there):
use the literal Composio slug strings from
`references/composio-conventions.md`'s "Slug pinning" example block directly
as `--tool` (`INSTAGRAM_GET_IG_USER_MEDIA`, `INSTAGRAM_GET_IG_MEDIA_INSIGHTS`,
etc.) — these are exactly the `tool` values the fixture manifest matches on,
so a capabilities-less dry run still resolves fixtures correctly. This
fallback exists only for the golden dry-run test; a real client workspace
always has `capabilities.json` by the time `ci-ingest` can run (guards.md
step 3 refuses otherwise).

## Zero-call guarantee

A dry run must produce **zero** a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) invocations — this is
exactly what `tests/run_dryrun.sh` asserts. Every fetch path in this skill's
procedure (discovery, insights, comments, transcription, account snapshot)
must route through the substitution rule above when `dry_run` is true; there
is no partial dry-run. If you find yourself about to call
a Composio tool (any tool whose name ends in `COMPOSIO_…`; see `references/composio-conventions.md` §Tool names) directly, that is a bug in the skill, not an exception to
carve out.

## Budget interaction

`budget.py --reserve` still runs for real (it's a local filesystem check, not
Composio) — guards.md step 6 applies unchanged. `budget.py --log-call` is
**never** called for dry-run fixture responses — they are not real Composio
usage. The `ci-raw-worker` contract's `"calls"` field should be `0` for an
all-dry-run batch.

## `CI_NOW`

`cilib.now_iso()` (and therefore every timestamp `write_raw_post.py`,
`refresh_raw.py`, and `due_refresh.py` compute) honors the `CI_NOW`
environment variable when set, so a golden test can pin a fixed "today" and
get deterministic `metrics_age`/`next_refresh_at` output across repeated
runs. `ci-ingest` itself never sets or unsets `CI_NOW` — that is the test
harness's job (`tests/run_dryrun.sh` exports it before invoking the skill);
just don't touch it if it's already in the environment.

## Fixture coverage (what a dry run can and cannot exercise)

Covered, under `tests/fixtures/composio/`: Instagram user-media list page 1,
Reel/feed media insights, an "unsupported metric" 400, media comments, user
(account) insights, a `429` (triggered when the discovery call's `cursor`
arg contains the substring `429` — i.e. a paginated dry run that keeps
requesting pages will eventually hit it, per `manifest.json`'s match rule);
YouTube playlist items page 1, video details batch, channel statistics,
caption listing, a caption-download `403`, a caption-download success
(`.vtt`), comment threads; Deepgram success and a bad-URL failure.

**Not covered**: Instagram Story insights (no fixture exists for the
`STORY` metric group yet — a dry run that reaches this fetch gets
`dryrun_fixture.py`'s exit 4 "no fixture matched"). Treat that exit 4 exactly
like any other unmatched-fixture failure: log `ingest_status: partial` with
the script's stderr message and continue — it is a test-fixture gap, not a
real 400/403/429, so do not apply the Composio error taxonomy's 400/403/429
branches to it.

## Interaction with `--backfill`

The wave/concurrency mechanics in `backfill-fanout.md` are unchanged under
`--dry-run` — the orchestration (chunking into 6, ≤4 concurrent workers, the
429-pause rule) still runs exactly the same; only the leaf-level Composio
calls inside each dispatched `ci-raw-worker` become `dryrun_fixture.py`
calls. A dry-run backfill still produces real raw notes on disk (rendered by
the real `write_raw_post.py` from fixture-shaped data) — only the network
calls are faked.
