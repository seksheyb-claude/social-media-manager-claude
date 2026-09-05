# Metric candidates — what to probe, by group

The exact metric-name groups `checklist.md` rows 15–19 send to
`ig_media_insights`/`ig_user_insights`, and the field groups the YouTube rows
request. Grouping matters because a `400` "unsupported metric" error names
metrics, not groups — dropping the whole group on one bad name would hide
metrics that are actually fine (per `composio-conventions.md`'s error
taxonomy: drop only the offending metric, retry the rest of that group once).
These groups mirror the current (2026-09) Meta Graph API metric set restated
in `composio-conventions.md`; this file exists so a doctor run has literal
metric strings to send rather than re-deriving them from prose each time.

## Instagram — deprecated everywhere

Never request `impressions` or `plays` — both are retired in favor of the
unified `views` metric. If a probe response's error text mentions either
name as "deprecated" rather than "unsupported", treat it exactly like a 400
(drop that name, retry once) — it is the same underlying condition under a
different message.

## Instagram media insights groups (`ig_media_insights`, per media item)

| group | metrics | valid product types | expected on Reels? | expected on feed (image/carousel)? |
|---|---|---|---|---|
| `core` | `views, reach, likes, comments, saved, shares, total_interactions` | all | yes | yes |
| `reels_watch` | `ig_reels_avg_watch_time, ig_reels_video_view_total_time, reels_skip_rate` | REELS only | yes | **no — a 400 here on a feed post is expected, not a doctor mis-pin; do not probe this group against a feed item** |
| `feed_profile` | `profile_visits, profile_activity, follows` | feed (image/carousel) only | **no — a 400 here on a Reel is expected** (IG Reels insights carry no `follows`/`profile_visits`; see `composio-conventions.md`) | yes |

Row 15/17 (`core`) is safe to send to either product type unchanged. Rows 16
and 18 are product-type-specific by design — `checklist.md` sends `16` only
to the Reel and `18` only to the feed post, so a 400 on either should be rare;
if one still occurs, it means the account's Meta API tier genuinely lacks
that metric (record it dropped, not a probe-targeting bug).

## Instagram story insights (reference only — not separately probed at doctor time)

`views, reach, replies, shares, follows, link_clicks, navigation,
profile_visits` — stories are 24h-only and `checklist.md` row 22 only checks
that the stories *list* call works, not per-metric insights on a story (a
real story may not exist at doctor time; `ci-ingest` probes story insights
for real when a story is actually posted).

## Instagram account/user insights (`ig_user_insights`, row 19)

Doctor probes only `reach, accounts_engaged` — the two cheapest, always-valid
account-level metrics — as a connectivity check. It does **not** probe
demographics (`audience_gender_age`, `follower_demographics`,
`engaged_audience_demographics` and similar) — those require ≥100 followers
and are a data-availability question `ci-ingest`'s weekly account-snapshot
step handles on its own (`demographics_ok: false` when the account is under
threshold), not a doctor pass/fail.

## YouTube fields (Data API v3 — no Analytics API in Phase 1)

| call | `part` requested | fields the pass criteria checks for |
|---|---|---|
| Channel Statistics (row 29) | `statistics,contentDetails` | `statistics.subscriberCount`, `statistics.viewCount`, `statistics.videoCount`, `contentDetails.relatedPlaylists.uploads` |
| Video Details Batch (row 31) | `snippet,contentDetails,statistics` | `snippet.title`, `contentDetails.duration`, `statistics.viewCount`, `statistics.likeCount`, `statistics.commentCount` |
| Captions List (row 32) | n/a (caption-track listing, not a `part`) | `id`, `snippet.language`, `snippet.trackKind` (`standard` = manual, `asr` = auto-generated — this distinguishes `youtube_captions_manual` from `youtube_captions_asr` at ingest time) |

There is no YouTube Analytics probe: `yt_impressions`, `yt_impressions_ctr`,
`yt_avg_view_pct`, `yt_retention_30s`, `yt_subs_gained` are **manual-entry
only** in Phase 1 (`yt_analytics_source: manual`) — doctor does not attempt
to verify Analytics API access because none is requested; if a future
Composio search for an Analytics-API tool ever succeeds, that is a scope
change for a later plan revision, not something this doctor checks for.

## Dropped-metric bookkeeping

When rows 15–18 drop a metric after a 400, add one line per dropped metric to
`issues` (severity `warning`, not `error` — a degraded, not blocked, finding):

```json
{"gate": "ingest", "severity": "warning", "message": "IG media insights: metric 'follows' unsupported for product type REELS on media <id> — dropped, ingest will record follows: null for all Reels"}
```

This is exactly the note `ci-ingest`/`refresh_raw.py` need to explain a
persistently-null column in the raw metrics table without re-deriving it —
copy the dropped-metric list from `capabilities.json.issues` into a skill's
own run summary rather than re-probing the same metric on every ingest.
