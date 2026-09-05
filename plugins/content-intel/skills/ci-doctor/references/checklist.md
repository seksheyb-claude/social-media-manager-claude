# ci-doctor checklist

Numbered, ordered checks. **calls** counts Composio MCP round trips: a
"Search Composio Tools" query is a discovery call (does not touch a
client's connected platform account, does not get logged to `budget.py`);
an "Execute"/"Multi-execute" row is a platform call (logged to `budget.py`
after the run, see `SKILL.md` §12). "quick" column marks rows the `--quick`
subset keeps — everything unmarked is skipped in `--quick` (it reuses the
slugs and connected-account ids already pinned in `_state/capabilities.json`
from a prior full run; `--quick` refuses if that file has no
`composio.tool_slugs` yet — run the full doctor once first).

All args below use content-intel-internal placeholders:
`<ig_user_id>` = `client.json.ig_handle`'s resolved account id (row 9);
`<connected_account_id>` = the id from `composio.connected_account_ids`
(discovered the first time any IG/YT/Deepgram tool is used, from the
Execute result's connection metadata — Composio associates every Execute
with the connected account it ran against; record it off the first
successful Execute per platform); `<channel_id>` = row 20's result.
Field/parameter names shown are the current Meta Graph API / YouTube Data
API v3 names Composio's slugs are expected to mirror — **always defer to
the actual input schema returned by the Search call**, never hardcode a
field name schema disagrees with.

## Discovery — tool search, slug pinning (§3 of SKILL.md)

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 1 | IG media list tool | "Get IG User Media" (fallback "Get Instagram Media") | `{"query": "Get IG User Media"}` | ≥1 candidate slug returned | `composio.tool_slugs.ig_user_media` | 1 | |
| 2 | IG media insights tool | "Get IG Media Insights" | `{"query": "Get IG Media Insights"}` | ≥1 candidate slug, schema has a `metric`/`metrics` input field | `composio.tool_slugs.ig_media_insights` | 1 | |
| 3 | IG user/account insights tool | "Get User Insights" | `{"query": "Get User Insights"}` | ≥1 candidate slug | `composio.tool_slugs.ig_user_insights` | 1 | |
| 4 | IG comments + replies tools | "Get IG Media Comments and Replies" | `{"query": "Get IG Media Comments and Replies"}` | candidates cover both a media-comments list and a comment-replies list | `composio.tool_slugs.ig_media_comments`, `composio.tool_slugs.ig_comment_replies` | 1 | |
| 5 | IG stories tool | "Get IG User Stories" | `{"query": "Get IG User Stories"}` | ≥1 candidate slug (0 candidates is not a failure — stories may not exist as a distinct tool; record `null` and mark `instagram.stories_ok: null`) | `composio.tool_slugs.ig_user_stories` | 1 | |
| 6 | IG publish tools | "Publish Instagram Media (create + publish container)" | `{"query": "Publish Instagram Media (create + publish container)"}` | candidates cover a create-container step and a publish step (may be 1 or 2 slugs) | `composio.tool_slugs.ig_post_media`, `composio.tool_slugs.ig_publish_media` | 1 | |
| 7 | YT channel stats tool | "Get Channel Statistics" | `{"query": "Get Channel Statistics"}` | ≥1 candidate slug | `composio.tool_slugs.yt_channel_stats` | 1 | |
| 8 | YT uploads-playlist tool | "List YouTube Playlist Items" | `{"query": "List YouTube Playlist Items"}` | ≥1 candidate slug | `composio.tool_slugs.yt_playlist_items` | 1 | |
| 9 | YT video details tool | "Video Details Batch" (or "List Videos" with an `id` array input) | `{"query": "YouTube Video Details Batch"}` | schema's id input accepts an array (batch-capable) | `composio.tool_slugs.yt_video_details_batch` | 1 | |
| 10 | YT captions tools | "List and Download YouTube Captions" | `{"query": "List and Download YouTube Captions"}` | candidates cover both a captions-list and a caption-track-download call | `composio.tool_slugs.yt_captions_list`, `composio.tool_slugs.yt_caption_download` | 1 | |
| 11 | YT comment threads tool | "List Comment Threads" | `{"query": "List YouTube Comment Threads"}` | ≥1 candidate slug | `composio.tool_slugs.yt_comment_threads` | 1 | |
| 12 | Deepgram transcribe tool | "Transcribe Pre-recorded Audio" | `{"query": "Transcribe Pre-recorded Audio"}` | ≥1 candidate slug, schema accepts a `url` input | `composio.tool_slugs.deepgram_transcribe` | 1 | |

Discovery subtotal: **12 calls** (skipped entirely in `--quick`).

## Identity + media probes

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 13 | IG media list + identity | (execute row 1's slug) | `{"limit": 10, "fields": "id,caption,media_type,media_product_type,media_url,permalink,timestamp,thumbnail_url"}` | call succeeds; response's account username/id (or the connected-account metadata) matches `client.json.ig_handle` | `instagram.media_list_ok`, `instagram.account_id`, `instagram.handle`, `instagram.tested_with_media_id` (newest item's id) | 1 | ✓ |
| 14 | Reel `media_url` format | — (inspect row 13's response) | n/a | newest `media_type=VIDEO`/`media_product_type=REELS` item's `media_url` resolves to an `.mp4`/video content-type | `instagram.media_url_format` | 0 | ✓ |

**On identity mismatch at row 13** (returned account ≠ configured handle): stop
the entire IG portion of the run right here — do not attempt rows 15–19, 21,
23–24. Set `instagram.status: "blocked"`, add an `issues` entry
(`{"gate":"instagram","severity":"error","message":"connected IG account @<returned> does not match configured handle @<configured>"}`),
and continue on to the YouTube section (independent platform) and the vault
checks. This is the one hard stop inside the doctor's own body (distinct
from the guards.md Step-0 stops, which abort before doctor logic starts).

## Insights probes — metric groups (see `metric-candidates.md` for full group definitions)

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 15 | Reel insights, core group | (execute row 2's slug) | `{"ig_user_id": "<ig_user_id>", "media_id": "<newest_reel_id>", "metric": "views,reach,likes,comments,saved,shares,total_interactions"}` | 200 with all requested metrics present, OR a `400` naming specific unsupported metrics — on `400`, drop only the named metrics and retry this same call once (2nd attempt still counts as this row's 1 call for the ≈25 estimate; log the extra retry call separately to `budget.py`) | `instagram.media_insights_ok`; surviving metric names appended to `metric-candidates.md`-shaped notes in `issues` if any were dropped | 1 (+1 if retried) | ✓ |
| 16 | Reel insights, reels-watch group | (execute row 2's slug) | `{"ig_user_id": "<ig_user_id>", "media_id": "<newest_reel_id>", "metric": "ig_reels_avg_watch_time,ig_reels_video_view_total_time,reels_skip_rate"}` | same 400-drop-and-retry-once rule as row 15 | same as row 15 | 1 (+1 if retried) | |
| 17 | Feed post insights, core group | (execute row 2's slug) | `{"ig_user_id": "<ig_user_id>", "media_id": "<newest_feed_id>", "metric": "views,reach,likes,comments,saved,shares,total_interactions"}` | same 400-drop-and-retry-once rule | same as row 15 | 1 (+1 if retried) | |
| 18 | Feed post insights, profile-action group | (execute row 2's slug) | `{"ig_user_id": "<ig_user_id>", "media_id": "<newest_feed_id>", "metric": "profile_visits,profile_activity,follows"}` | same 400-drop-and-retry-once rule; a `400` on `follows`/`profile_visits`/`profile_activity` for the **Reel** would be expected-and-benign per `composio-conventions.md` — this row only targets the feed post, where these metrics are normally valid | same as row 15 | 1 (+1 if retried) | |
| 19 | Account/user insights | (execute row 3's slug) | `{"ig_user_id": "<ig_user_id>", "metric": "reach,accounts_engaged"}` | 200 with at least one metric present | `instagram.user_insights_ok` | 1 | |

## Comments, replies, stories

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 20 | Reel comments | (execute row 4's `ig_media_comments` slug) | `{"ig_user_id": "<ig_user_id>", "media_id": "<newest_reel_id>", "limit": 50}` | 200; note per `templates/vault/CLAUDE.md` §2 — never record a commenter's username, only counts/text | `instagram.comments_ok` | 1 | ✓ |
| 21 | Comment replies | (execute row 4's `ig_comment_replies` slug) | `{"comment_id": "<first comment from row 20 with reply_count > 0>"}` | 200 (skip this row entirely — 0 calls — if no comment in row 20 has replies; record that as the reason, not a failure) | `instagram.comments_ok` (unchanged if skipped) | 0–1 | |
| 22 | Stories | (execute row 5's slug, if a slug was found at row 5) | `{"ig_user_id": "<ig_user_id>"}` | 200 with zero-or-more stories (an empty list is a pass — "no active stories to test", not a failure); skip entirely (0 calls) if row 5 found no slug | `instagram.stories_ok` | 0–1 | |

## Deepgram — immediate, on the newest Reel

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 23 | Transcribe newest Reel | (execute row 12's slug) | `{"url": "<newest_reel media_url from row 13>"}` | 200 with a non-empty transcript string; skip (0 calls) if row 14 found the `media_url` is not a playable video URL — record `transcription.deepgram.can_transcribe: false` with the reason instead | `transcription.deepgram.can_transcribe`, `transcription.deepgram.status` | 1 | |

Immediately after row 23 returns: print the **raw transcript text verbatim**
inside a fenced block (no summarizing, no cleanup, no truncation beyond
Claude's own message-length limits — if it is genuinely too long, say so and
show the first ~2000 characters plus the total character count rather than
silently cutting it), then ask the user in plain chat: *"How's that Deepgram
transcript — good, usable, or poor?"* Store the literal answer (normalized to
`good`/`usable`/`poor`) at `user_reported.transcript_quality`. This is a
conversational ask, not a script call — 0 additional Composio calls.

## User-reported (0 calls each — plain chat questions)

| # | check | what to ask | what to record (json path) |
|---|---|---|---|
| 24 | Deepgram balance | "What's your current Deepgram account balance, and in what unit (minutes, dollars, credits)?" | `user_reported.deepgram_balance`, `user_reported.deepgram_balance_unit` |
| 25 | Composio plan | "What Composio plan are you on — free, pro, or enterprise?" | `user_reported.composio_plan` |

## Publish — schema only, never a call

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 26 | Publish tool input schema | (reuse row 6's search result — do not re-search) | n/a — read the schema already returned at row 6 | schema exists and names at least one media-URL-shaped input field | `issues` entry listing the field names if the schema looks incomplete; gate computed in `gates.md` | 0 | |

## DMs — consent-gated, optional

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 27 | Ask consent | n/a | n/a | ask verbatim: *"May I test read-only access to your Instagram DMs? This lists conversation threads only — no message content is stored, and nothing is sent."* | — | 0 | |
| 28 | List conversations (only if row 27 = yes) | "List All Conversations" | `{"ig_user_id": "<ig_user_id>", "limit": 5}` | 200; record thread **count** only — never message text, never participant names/handles, per `templates/vault/CLAUDE.md` §2 | `instagram.dms_ok` | 0–1 | |

## YouTube

| # | check | tool display name to search | args | pass criteria | what to record (json path) | calls | quick |
|---|---|---|---|---|---|---|---|
| 29 | Channel statistics + uploads playlist id | (execute row 7's slug) | `{"channel_handle": "<config yt handle>", "part": "statistics,contentDetails"}` | 200; response includes `contentDetails.relatedPlaylists.uploads` | `youtube.channel_stats_ok`, `youtube.channel_id` | 1 | ✓ |
| 30 | Uploads playlist items | (execute row 8's slug) | `{"playlist_id": "<uploads playlist id from row 29>", "max_results": 5}` | 200 with ≥1 item | `youtube.uploads_playlist_ok` | 1 | ✓ |
| 31 | Video details (batch of 1, proves batch shape works) | (execute row 9's slug) | `{"id": ["<newest video id from row 30>"], "part": "snippet,contentDetails,statistics"}` | 200 with duration + view/like/comment counts present | `youtube.video_details_ok`, `youtube.tested_with_video_id` | 1 | ✓ |
| 32 | Captions list | (execute row 10's `yt_captions_list` slug) | `{"video_id": "<row 31 video id>"}` | 200, list may be empty (still a pass — record `captions_list_ok: true`, note zero tracks) | `youtube.captions_list_ok` | 1 | ✓ |
| 33 | Caption download | (execute row 10's `yt_caption_download` slug, only if row 32 returned ≥1 track) | `{"caption_id": "<first track id from row 32>"}` | 200 with body text **or** a `403` (record as expected-and-common per `composio-conventions.md` plan item 3 — many creators disable caption download; this is `captions_download_ok: false`, not an error to chase) | `youtube.captions_download_ok` | 0–1 | ✓ |
| 34 | Comment threads | (execute row 11's slug) | `{"video_id": "<row 31 video id>", "max_results": 20}` | 200 (empty list is a pass) | `youtube.comment_threads_ok` | 1 | ✓ |

YouTube subtotal: **6 calls** (all kept in `--quick`).

## Vault checks (0 calls — filesystem only)

| # | check | how | pass criteria | what to record (json path) |
|---|---|---|---|---|
| 35 | Vault initialized | `<vault>/_state/`, `<vault>/CLAUDE.md`, `<vault>/hot.md` exist | all present | `vault.vault_initialized`, `vault.vault_path` |
| 36 | Contract pinned | `_state/contract.json` `fingerprint` is non-null (guards.md §4 already ran the drift check this run — this row just records the outcome, it does not re-run it) | fingerprint present, guards.md §4 reported "ok" | `vault.contract_valid`, `vault.contract_version` (the manifest's own version field, if present) |
| 37 | qmd collection wired | `_state/extract-pairs.json.qmd_collection` equals `content-intel.config.yaml.qmd_collection` | equal | `vault.qmd_collection` |
| 38 | qmd reachable | `which qmd` (Bash) **and** check whether a tool named `mcp__qmd__query` is available in this session's own tool list | either signals "yes" → true; neither → false (not a gate-blocking finding — see `gates.md`) | `vault.qmd_available` |

## Call budget summary (full run)

Discovery 12 + identity/media 1 + insights 4 (+ up to 4 retries) + user
insights 1 + comments/replies/stories 1–3 + Deepgram 1 + DMs 0–1 + YouTube 6
= **≈25** Composio calls (search + execute combined), matching the plan's
estimate; the exact number moves by ±2–3 depending on how many 400-retries,
comment-replies, and stories/DM probes actually fire. `--quick` keeps only
the rows marked ✓ in the "quick" column above = **8 calls**, all Execute
(no Search/discovery, no Deepgram, no stories, no replies, no publish
re-check, no DMs) — it re-validates previously pinned slugs rather than
re-discovering them.
