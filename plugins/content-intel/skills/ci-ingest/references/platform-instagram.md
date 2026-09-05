# Instagram field mapping

Exact mapping from Composio Instagram responses to the `write_raw_post.py`
JSON payload (`cilib.MACHINE_KEYS` + `text`). Slugs below are the
content-intel-internal keys from `_state/capabilities.json.composio.tool_slugs`
(see `references/composio-conventions.md` for the pinning contract) — never a
literal string. `connected_account_id` = `capabilities.json.composio.connected_account_ids.instagram`.

## 1. Discovery — `ig_user_media`

Execute with `{ig_user_id: <config platforms.instagram.ig_user_id, else
capabilities.instagram.account_id>, fields: "id,caption,media_type,
media_product_type,media_url,permalink,timestamp,thumbnail_url,children{id,media_type,media_url}",
after: <cursor or omit>}`. One call per page; follow `paging.next`/cursor
until either the oldest item is older than the `--since` boundary (or
`client.json.last_ingest_at` when `--since` is absent) or `--limit` new items
have been collected. Sort the merged pages newest-first by `timestamp`.

**New vs. seen**: an item is new when no `_raw/instagram/ig-<id>.md` exists
yet. Seen items are left alone here — they are handled by the refresh path
(`references/refresh-slots.md`), never re-rendered by the discovery step.

## 2. Format mapping (`format`, `format_class`, `format_inferred`)

Apply in this order to each new item; `format_inferred: false` in every case
below (the value is read directly off explicit API fields, never guessed):

| condition | `format` | notes |
|---|---|---|
| `media_product_type == "STORY"` | `story` | also reachable via `ig_user_stories` directly (§5) — same mapping either way |
| `media_product_type == "REELS"` | `reel` | |
| `media_type == "CAROUSEL_ALBUM"` | `carousel` | `carousel_slides = len(children.data)` |
| `media_type == "IMAGE"` (product `FEED`) | `image` | |
| `media_type == "VIDEO"` (product `FEED`, not Reels) | `video` | rare (a feed video that isn't a Reel) |

`format_class` is not set by the skill — `write_raw_post.py` derives it from
`format` via `cilib.FORMAT_CLASS`.

## 3. Identity fields

| API field | payload key | conversion |
|---|---|---|
| `id` | `content_id` | prefix: `f"ig-{id}"` |
| `id` (again) | `source_path` native part | handled by `write_raw_post.py`, not set directly |
| `permalink` | `permalink` | verbatim |
| `media_url` | `media_url` | verbatim; may expire — see composio-conventions.md's expired-URL rule before a transcript/download attempt |
| `thumbnail_url` | `thumbnail_url` | verbatim (absent on images/carousels) |
| `timestamp` (`"2026-08-28T14:03:11+0000"`) | `published` | pass through unchanged — Python 3.12's `fromisoformat` (used by `cilib.parse_dt`) accepts the bare `+0000` offset natively |
| — | `account_handle` | `content-intel.config.yaml platforms.instagram.handle` |
| — | `account_id` | `content-intel.config.yaml platforms.instagram.ig_user_id` |
| — | `platform` | literal `"instagram"` |
| `caption` first line | `title` | leave `null` — `write_raw_post.py` derives it from the caption when absent |
| `duration_sec` | — | **not available**: the pinned `ig_user_media` field set has no duration field for Reels/videos. Leave `null`. `retention_rate` then falls back to `null` (only `hook_rate` from `skip_rate` is available for IG). If `ci-doctor` later pins a field that exposes it, this note should be revisited — do not guess a duration. |

## 4. Metrics — `ig_media_insights`

One Execute call per item, `{media_id: id, metric: "<comma-joined pinned group for this item's media_product_type>"}`.
Groups (per `composio-conventions.md`, deprecated names `impressions`/`plays`
never requested):

| product type | requested metrics |
|---|---|
| `FEED` (image/carousel) | `views,reach,likes,comments,saved,shares,total_interactions,profile_visits,profile_activity,follows` |
| `REELS` | `views,reach,likes,comments,saved,shares,total_interactions,ig_reels_avg_watch_time,ig_reels_video_view_total_time,reels_skip_rate` |
| `STORY` | `views,reach,replies,shares,follows,link_clicks,navigation,profile_visits` |

Build `by_name = {row["name"]: row["values"][0]["value"] for row in response["data"]}`,
then map:

| `by_name` key | payload key | conversion |
|---|---|---|
| `views` | `views` | as-is |
| `reach` | `reach` | as-is |
| `likes` | `likes` | as-is |
| `comments` | `comments` | as-is |
| `saved` | `saves` | as-is |
| `shares` | `shares` | as-is |
| `total_interactions` | `total_interactions` | as-is |
| `profile_visits` | `profile_visits` | as-is |
| `profile_activity` | `profile_activity` | as-is |
| `follows` | `follows` | as-is |
| `replies` | `replies` | story only |
| `link_clicks` | `link_clicks` | story only |
| `ig_reels_avg_watch_time` | `avg_watch_time_sec` | **ms → s**: `value / 1000.0` |
| `ig_reels_video_view_total_time` | `total_watch_time_sec` | **ms → s**: `value / 1000.0` |
| `reels_skip_rate` | `skip_rate` | as-is (already a 0–1 fraction) |
| `navigation` | `story_taps_forward`/`story_taps_back`/`story_exits`/`story_swipes_forward` | `navigation`'s value is itself a dict, e.g. `{"taps_forward": N, "taps_back": N, "exits": N, "swipe_forward": N}`; map each sub-key to its `story_*` counterpart. **No fixture exists for this metric yet** — confirm the exact sub-key spelling the first time a real Story insights call returns, and treat any mismatch as a `ci-doctor` follow-up, not a guess here. |

`metrics_fetched_at` = the call time (`cilib.now_iso()`); do not set it from
any API field. Never request `impressions`/`plays`. Never request
`follows`/`profile_visits` for `REELS` (expected `400`; if it drifts back to
allowed, that is a `ci-doctor` re-pin, not something to special-case here).

**Error handling** (per `composio-conventions.md`): a `400` "unsupported
metric" response is a top-level `error` object, not a per-metric flag — on
this response, drop the metric that changed (cross-check against the table
above) and retry the same group once without it; a `403` nulls only the
missing metric and continues; a `429` stops Instagram calls for the rest of
this run.

## 5. Stories — `ig_user_stories`

Separate Execute call, `{ig_user_id: ...}`, returns currently-active (≤24h)
stories with the same media fields as §3. Fetch insights (§4, `STORY` group)
immediately for each — stories expire in 24h, there is no refresh cycle.
`expires_at` and `metrics_final: true` are set by `write_raw_post.py`
automatically once `format: "story"` and metrics are present; the skill does
not need to set either.

## 6. Comments — `ig_media_comments`

One Execute call per item, `{media_id: id}` (pinned page size, ≤50, one page
only — never paginate deeper). Map each row:

```json
{"text": row["text"], "likes": row["like_count"], "owner": <bool>}
```

`owner` = `true` only when `row["username"]` (case-insensitive, `@` stripped)
equals `content-intel.config.yaml platforms.instagram.handle`. **Never** put
`row["username"]` itself into the payload — `write_raw_post.py` never sees a
name beyond the `owner` boolean, and it further scrubs any `@mention` inside
`text` to `@user` on render. `comments_truncated: true` when the response's
`paging` carries a `next`/`after` cursor (more comments exist beyond this one
page).

## 7. Account-level (weekly snapshot) — `ig_user_insights`

One Execute call, `{ig_user_id: ..., metric: "reach,views,accounts_engaged,
total_interactions,follows_and_unfollows", period: "day"}` plus a second call
for the lifetime/demographics group `{metric: "online_followers,
engaged_audience_demographics,follower_demographics"}` (only request the
demographics metrics when the account clears Meta's ≥100-follower threshold —
if a demographics metric 400s, treat per the composio-conventions error
taxonomy and set `demographics_ok: false`, not a crash). Field mapping into
`cilib.ACCOUNT_KEYS` (see `SKILL.md`'s "Weekly account snapshot" step for the
full recipe):

| `by_name` key | ACCOUNT_KEYS field | conversion |
|---|---|---|
| `reach` | `reach` | as-is |
| `views` | `views` | as-is |
| `accounts_engaged` | `accounts_engaged` | as-is |
| `total_interactions` | `total_interactions` | as-is |
| `follows_and_unfollows` | `net_follows` | `value["follows"] - value["unfollows"]` |
| `online_followers` | `online_peak_hours` | the 3 hour-keys with the highest counts, as `int`s |
| `follower_demographics.value.city` | `top_cities` | top 5 keys by count |
| `follower_demographics.value.country` | `top_countries` | top 5 keys by count |
| `follower_demographics.value.gender_age` | `age_buckets` / `gender_split` | split each `"F.18-24"`-style key on `.`; sum by age bucket into `age_buckets`, by gender letter into `gender_split` |
| `engaged_audience_demographics` | — | used only for `engaged_rate` sanity checks; not stored verbatim (follower demographics is the record of truth for `## Audience`) |

`followers` and `video_count` are **not** in this response — `followers` and
`followers_at_ingest` for Instagram currently have no pinned source field
(leave `null`; `views_per_follower`/`conversion_rate` stay `null` for IG until
`ci-doctor` pins a profile/follower-count field). `online_peak_days` has no
day-of-week breakdown in `online_followers` either — leave `null` unless a
follow-up doctor pin adds it.
