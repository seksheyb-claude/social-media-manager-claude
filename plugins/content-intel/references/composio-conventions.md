# Composio MCP conventions

The Composio MCP server (`https://connect.composio.dev/mcp`, registered in
`.mcp.json`) is a **meta-tool** server: it does not expose one MCP tool per
underlying action (no per-app tool names). It exposes a
small fixed set of meta tools that search for and execute *named, versioned*
platform actions (what Composio calls "tools" or "actions", identified by a
**slug** like `INSTAGRAM_GET_IG_USER_MEDIA`). Every `ci-*` skill goes through
these meta tools; none of them ever guesses or hardcodes a slug.

## Tool names (read this before looking for Composio)

The Composio server exposes the SAME meta-tools everywhere, but the MCP
prefix differs by host:

| host | how Composio is connected | tool name prefix |
|---|---|---|
| Claude Code (CLI, desktop Code tab) | the plugin's `.mcp.json` HTTP server, authenticated once via `/mcp` | `mcp__composio__` (may also appear as `mcp__plugin_content-intel_composio__`) |
| Cowork / claude.ai connectors | Composio added as a claude.ai connector | `mcp__<connector-uuid>__` |

Therefore skills and agents identify Composio tools by **suffix**, never by
prefix. The meta-tools, by exact suffix:

- `COMPOSIO_SEARCH_TOOLS` — natural-language discovery of app tools; returns slugs + schemas
- `COMPOSIO_GET_TOOL_SCHEMAS` — full input schema for given slugs (the doctor uses it for the publish-shape check, no execution)
- `COMPOSIO_MULTI_EXECUTE_TOOL` — execute one or more app tools by slug with arguments (one call = one execution each for budget purposes)
- `COMPOSIO_MANAGE_CONNECTIONS` / `COMPOSIO_WAIT_FOR_CONNECTIONS` — list, create and wait for connected accounts (the doctor lists connected accounts; creating a connection returns a link the CLIENT opens)
- `COMPOSIO_REMOTE_WORKBENCH` / `COMPOSIO_REMOTE_BASH_TOOL` — remote code execution; content-intel never uses them

"Is Composio available?" = "is any tool ending in `COMPOSIO_SEARCH_TOOLS`
loaded (or loadable via ToolSearch)?". `ci-doctor` records the prefix it saw
as `composio.tool_prefix` in `_state/capabilities.json`; later skills use that
prefix verbatim. If the tool is deferred, load it with ToolSearch by suffix
(`ToolSearch "COMPOSIO_SEARCH_TOOLS"`).

## Meta tools

- **Search tools** — natural-language description → ranked candidate slugs
  with schemas. Used only by `ci-doctor` (discovery), never by skills that run
  after doctor has pinned slugs.
- **Execute** — one slug + input object → one call, one result. This is what
  every non-doctor skill uses, with the pinned slug from `_state/capabilities.json`.
- **Multi-execute** — a batch of `{slug, input}` pairs in one MCP round trip
  (e.g. a YouTube 50-video-id `Video Details Batch` call, or fetching insights
  for several IG media ids that don't have their own batch endpoint). Prefer
  multi-execute whenever the same slug is called more than once in a row with
  different inputs and the tool schema supports an id-array input — it saves
  round trips even though it still counts per inner execution (see below).

Skills never call "Search tools" themselves — if a pinned slug in
`_state/capabilities.json` is missing or the execute call 404s/"unknown tool"s,
that is a capabilities-file problem, not something to patch ad hoc: stop and
tell the user to re-run `/ci-doctor`.

## Slug pinning

`ci-doctor` is the only skill that discovers slugs. It writes them to
`_state/capabilities.json` under `composio.tool_slugs`, e.g.:

```json
{
  "composio": {
    "tool_slugs": {
      "ig_user_media": "INSTAGRAM_GET_IG_USER_MEDIA",
      "ig_media_insights": "INSTAGRAM_GET_IG_MEDIA_INSIGHTS",
      "ig_user_insights": "INSTAGRAM_GET_USER_INSIGHTS",
      "ig_media_comments": "INSTAGRAM_GET_IG_MEDIA_COMMENTS",
      "ig_comment_replies": "INSTAGRAM_GET_IG_COMMENT_REPLIES",
      "ig_user_stories": "INSTAGRAM_GET_IG_USER_STORIES",
      "ig_post_media": "INSTAGRAM_POST_IG_USER_MEDIA",
      "ig_publish_media": "INSTAGRAM_PUBLISH_IG_USER_MEDIA",
      "ig_conversations": "INSTAGRAM_LIST_ALL_CONVERSATIONS",
      "yt_channel_stats": "YOUTUBE_GET_CHANNEL_STATISTICS",
      "yt_playlist_items": "YOUTUBE_LIST_PLAYLIST_ITEMS",
      "yt_video_details_batch": "YOUTUBE_VIDEO_DETAILS_BATCH",
      "yt_captions_list": "YOUTUBE_LIST_CAPTIONS",
      "yt_caption_download": "YOUTUBE_DOWNLOAD_CAPTION_TRACK",
      "yt_comment_threads": "YOUTUBE_LIST_COMMENT_THREADS",
      "deepgram_transcribe": "DEEPGRAM_TRANSCRIBE_PRERECORDED_AUDIO"
    },
    "connected_account_ids": {"instagram": "<id>", "youtube": "<id>", "deepgram": "<id>"}
  }
}
```

(Exact key names above are the content-intel-internal names; the slug values
are whatever `ci-doctor`'s "Search tools" call actually returns for this
Composio account — they may differ in exact casing/prefix from the display
names in the table below. Every skill after doctor reads slugs by the
content-intel-internal key, never by re-deriving a slug string itself.)

Any skill that calls Composio: read `_state/capabilities.json`, look up the
key it needs, and pass that literal slug string to Execute/Multi-execute.
If the key is absent (doctor never discovered it, or it was dropped as
unsupported), the skill treats that capability as unavailable for this run —
it does not fall back to guessing a slug.

## Connected-account ids

Each platform toolkit call also needs the `connected_account_id` Composio
issued when the user authorized that account (from `/mcp` OAuth). These are
stored alongside slugs in `_state/capabilities.json.composio.connected_account_ids`
and are passed as part of the Execute input the same way slugs are looked up,
never re-resolved per call.

## Batching rules

- **List calls**: request every field the skill will ever need for that media
  item in the *one* list call (e.g. IG user media: id, caption, media_type,
  media_url, permalink, timestamp — not a separate call per field).
- **YouTube video/caption batches**: always batch by 50 ids per
  `Video Details Batch`/list call — never issue one call per video id.
- **Comments**: fetch exactly one comment page per post per run (the pinned
  page size, currently up to 50 top-level comments); do not paginate deeper
  automatically. If a deeper page is genuinely needed for a specific analysis
  task, that is a deliberate one-off call the skill's own doc calls out, not a
  default.
- **Transcription**: never re-transcribe. Before calling Deepgram or YouTube
  captions for a `content_id`, check the existing raw note's
  `transcript_source`/`transcript_status` — if it is already `ok` or
  `low_confidence` (not `missing`), skip transcription entirely for that item.
  `transcript_source: none` with fewer than 2 prior retry attempts is the only
  case that re-attempts (see error taxonomy below).

## Call counting

Every Execute call = 1 call against the budget. A Multi-execute call with N
inner executions = N calls (count per inner execution, not per MCP round
trip) — batching multi-execute saves round trips and rate-limit exposure, not
budget. Log every real call (not dry-run fixture calls) immediately after it
returns:

```
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/budget.py --vault <vault> --log-call <skill-name> <count>
```

Use one call per platform, folding that platform's calls into a single skill
name (e.g. `ci-ingest-instagram`, `ci-ingest-youtube`) so per-platform totals
stay distinguishable in the log even though `budget.py` itself only tracks
`{ts, skill, calls}` (no `--platform` flag exists). Batch the log-call at the
end of a tight loop (one call per platform) rather than one process spawn
per Composio call. `ci-status` reads the running total
`budget.py` maintains to report month-to-date usage.

## Error taxonomy

| condition | response |
|---|---|
| `401` unauthorized | stop the whole skill run immediately; print "Composio auth expired — run `/mcp` to re-authorize, then re-run this skill." Do not retry. |
| `403` scope missing | do not stop the run; record that field/endpoint as unavailable for this item (e.g. set the metric to `null`, or the raw frontmatter field the note tracks it under to `not_verified` when the concept is coarser than one metric — e.g. demographics access) and continue with the rest of the batch. |
| `429` rate limited | stop calling **that platform** for the remainder of this run (other platforms continue); mark the remaining planned items for that platform `deferred` in the run summary; they are picked up automatically on the next scheduled run of the same skill — do not busy-retry within this run. |
| `400` "unsupported metric" (or equivalent metric-not-available-for-this-product-type error) | drop only the offending metric name from the request and retry the same group of metrics once without it; never drop the whole insights call for one bad metric name. |
| expired/expired-looking `media_url` (download 403/404 on a URL that was valid at list time) | refetch the media row once (one extra list/get call) to obtain a fresh URL, then retry the download once; if it fails again, record the item `ingest_status: partial` with the error and move on — do not loop. |
| any other 4xx/5xx not covered above | treat like the closest row above by shape (auth-like → stop; scope-like → null and continue; rate-like → defer; validation-like → retry once without the bad field); when genuinely ambiguous, record `ingest_status: partial` with the raw error message in `ingest_errors` and continue the batch. |

## Backoff

There is no automatic exponential-retry loop for Composio calls in this
plugin: the error taxonomy above (stop / null-and-continue / defer / retry-
once) is the entire backoff policy. The one exception is the documented
`429` cooldown used by `ci-onboard` Wave 1 (pause 15 minutes then resume) —
that is a deliberate scheduled pause, not a retry loop, and only applies to
that fan-out path (see `skills/ci-onboard/SKILL.md`).

## Tool display names ci-doctor searches for

`ci-doctor` uses "Search Composio Tools" with these natural-language queries
(display names as they appear in Composio's catalog; the returned slug is what
gets pinned, not this string):

**Instagram**
- Get IG User Media
- Get Instagram Media
- Get IG Media Insights
- Get User Insights
- Get IG Media Comments
- Get IG Comment Replies
- Get IG User Stories
- Post IG User Media
- Publish IG User Media
- List All Conversations

**YouTube**
- Get Channel Statistics
- (list playlist items / uploads) — the uploads-playlist items listing
- Video Details Batch
- List captions
- Download YouTube caption track
- List Comment Threads

**Deepgram**
- Transcribe Pre-recorded Audio

## Current Instagram metric names by media product type

Deprecated everywhere: `impressions`, `plays` (replaced by unified `views`).

| product type | metrics |
|---|---|
| feed (image/carousel) | views, reach, likes, comments, saved, shares, total_interactions, profile_visits, profile_activity, follows |
| reels | views, reach, likes, comments, saved, shares, total_interactions, ig_reels_avg_watch_time, ig_reels_video_view_total_time, reels_skip_rate |
| story | views, reach, replies, shares, follows, link_clicks, navigation, profile_visits |

Notes: Reels carry no `follows`/`profile_visits` in the insights response even
though they are valid metric names elsewhere — do not request them for Reels
(a `400` on a Reels group asking for `follows` is expected; drop it per the
error taxonomy, don't treat it as a doctor mis-pin). Stories are 24h-only —
fetch once, `metrics_final: true`.

## Unit rule

`ig_reels_avg_watch_time` and `ig_reels_video_view_total_time` (and any other
IG watch-time metric) arrive in **milliseconds**; `write_raw_post.py`/
`refresh_raw.py` convert to seconds before writing `avg_watch_time_sec` /
`total_watch_time_sec` in raw frontmatter. Never store a raw ms value under a
`_sec` key — convert at ingestion time, once, and never again downstream.
