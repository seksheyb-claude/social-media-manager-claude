# YouTube field mapping

Exact mapping from Composio YouTube Data API v3 responses to the
`write_raw_post.py` JSON payload. Slugs are the content-intel-internal keys
from `_state/capabilities.json.composio.tool_slugs`
(`yt_channel_stats`, `yt_playlist_items`, `yt_video_details_batch`,
`yt_captions_list`, `yt_caption_download`, `yt_comment_threads`; see
`references/composio-conventions.md`). No YouTube Analytics API access in
Phase 1 — anything below marked "manual only" stays `null`/`none` until a
human enters it (that entry path belongs to `ci-analyze`'s report `##
Manual Entry` section, not `ci-ingest`).

## 0. Channel stats — `yt_channel_stats` (once per run, not per video)

Execute `{channel_id: <config platforms.youtube.channel_id, else
capabilities.youtube.channel_id>}`. From `items[0]`:

- `contentDetails.relatedPlaylists.uploads` → the uploads-playlist id used by
  §1. Cache it in `_state/client.json` as `yt_uploads_playlist_id` (a
  content-intel-owned field, not part of `cilib.ACCOUNT_KEYS` — writing extra
  keys to `client.json` is fine, see `wiki-handoff.md`'s write-surface rule)
  so subsequent runs skip this lookup... actually still call it every run
  (it is one cheap call and channels can change playlists); just reuse the
  cached value only if this call somehow fails and a cache exists.
- `statistics.subscriberCount` → `followers_at_ingest` for every YouTube post
  processed this run (account-level, not per-video; the same number is
  attached to every video's payload this run).
- `statistics.subscriberCount`, `.viewCount`, `.videoCount` → also feed the
  weekly YouTube account-snapshot note (`cilib.ACCOUNT_KEYS.followers`,
  `video_count`; see `SKILL.md`'s "Weekly account snapshot" step).
- `snippet.title` → cache as the channel's display name; used in §4 to detect
  the client's own comments (YouTube comment authorship has no boolean flag).

## 1. Discovery — `yt_playlist_items`

Execute `{playlistId: <yt_uploads_playlist_id>, maxResults: 50, pageToken:
<cursor or omit>}`. Page via `nextPageToken` until either the oldest item's
`contentDetails.videoPublishedAt` is older than the `--since` boundary (or
`client.json.last_ingest_at`) or `--limit` new items are collected. Collect
`videoId`s into batches of ≤50 for §2 (never one call per video — see
composio-conventions.md's YouTube batching rule).

**New vs. seen**: an item is new when no `_raw/youtube/yt-<videoId>.md`
exists yet, exactly as the Instagram discovery rule.

## 2. Video details — `yt_video_details_batch`

Execute `{id: "<up to 50 comma-joined videoIds>"}` (one call per ≤50 ids).
For each item in `items[]`:

| API field | payload key | conversion |
|---|---|---|
| `id` | `content_id` | prefix: `f"yt-{id}"` |
| `snippet.title` | `title` | verbatim |
| `snippet.publishedAt` | `published` | verbatim (already `...Z`; `cilib.parse_dt` handles the trailing `Z`) |
| `snippet.tags` | `topics` | verbatim list (falls back to `[]` when absent) |
| `contentDetails.duration` | `duration_sec` | **ISO 8601 duration → seconds**, see §3 below |
| `statistics.viewCount` | `views` | `int(...)` (arrives as a numeric string) |
| `statistics.likeCount` | `likes` | `int(...)` |
| `statistics.commentCount` | `comments` | `int(...)` |
| — | `permalink` | `f"https://www.youtube.com/watch?v={id}"` |
| — | `thumbnail_url` | from the matching `yt_playlist_items` item's `snippet.thumbnails.high.url` (not repeated in the batch response) |
| — | `account_handle` | `content-intel.config.yaml platforms.youtube.handle` |
| — | `account_id` | `content-intel.config.yaml platforms.youtube.channel_id` |
| — | `platform` | literal `"youtube"` |
| — | `followers_at_ingest` | from §0's `subscriberCount` |
| — | `reach`, `saves`, `shares` | **not exposed by the YouTube Data API at all** — leave `null` permanently, never zero |
| — | `yt_analytics_source` | literal `"none"` (manual only in Phase 1; `write_raw_post.py` already defaults this) |

## 3. Format mapping (`format`, `format_class`, `format_inferred`)

`format_inferred: true` in both cases — the Data API v3 has no explicit
Shorts flag, so this is a guess from duration:

| condition | `format` |
|---|---|
| `duration_sec <= 60` | `short` |
| `duration_sec > 60` (or `duration_sec is None`) | `video` |

## 3a. ISO 8601 duration parsing

`contentDetails.duration` looks like `"PT12M34S"` or `"PT0M52S"`. This is a
deterministic parse, not a model estimate — do it once per batch via a single
script invocation, never per-video and never by eyeballing the string:

```
python3 -c "
import json, re, sys
durations = json.loads(sys.argv[1])  # {videoId: 'PT12M34S', ...}
pat = re.compile(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$')
out = {}
for vid, d in durations.items():
    m = pat.match(d or '')
    h, mi, s = (m.group(1) or 0, m.group(2) or 0, m.group(3) or 0) if m else (0, 0, 0)
    out[vid] = int(float(h)) * 3600 + int(float(mi)) * 60 + float(s)
print(json.dumps(out))
" '<json object of videoId -> duration string, from this batch>'
```

Feed the whole ≤50-video batch through in one call; use the returned
`{videoId: seconds}` map to fill `duration_sec` for every video before
computing the format-mapping table above (duration must be known before
short/video can be decided).

## 4. Comments — `yt_comment_threads`

One Execute call per video, `{videoId: id, maxResults: 50}` (one page only).
Map each `items[].snippet.topLevelComment.snippet`:

```json
{"text": row["textOriginal"], "likes": row["likeCount"], "owner": <bool>}
```

`owner` = `true` only when `authorDisplayName` (case-insensitive, leading `@`
stripped) equals either `content-intel.config.yaml platforms.youtube.handle`
or the channel title cached in §0 — YouTube's own comment author for the
channel owner is often the plain channel display name, not an `@handle`.
When neither matches, `owner: false` — never guess a third party is the
owner. **Never** put `authorDisplayName` itself into the payload.

## 5. Captions and transcript

See `references/transcription.md` for the full YouTube captions procedure
(`yt_captions_list` → `yt_caption_download`, manual-vs-ASR track selection,
VTT parsing, `transcript_source` values). Not repeated here.

## 6. Weekly account snapshot — the write step

`SKILL.md`'s "Weekly account snapshot" step sources IG fields from
`platform-instagram.md` §7 and YT fields (`followers`, `video_count`) from
§0 above, assembles one `cilib.ACCOUNT_KEYS`-shaped JSON payload per
platform, then writes each with this recipe (no dedicated script exists for
account notes — this is the same `cilib.write_note` primitive
`write_raw_post.py` itself calls):

```
python3 -c "
import sys, json
sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/scripts')
import cilib
payload = json.loads(sys.argv[1])
fm = {k: None for k in cilib.ACCOUNT_KEYS}
fm.update(payload)
if fm.get('accounts_engaged') and fm.get('reach'):
    fm['engaged_rate'] = round(fm['accounts_engaged'] / fm['reach'], 4)
if fm.get('net_follows') is not None and fm.get('followers'):
    fm['follower_growth_rate'] = round(fm['net_follows'] / fm['followers'], 4)
def tbl(rows, cols):
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    out += ['| ' + ' | '.join(str(r.get(c, '')) for c in cols) + ' |' for r in rows]
    return '\n'.join(out)
age = [{'bucket': k, 'share': v} for k, v in (fm.get('age_buckets') or {}).items()]
gender = [{'gender': k, 'share': v} for k, v in (fm.get('gender_split') or {}).items()]
delta = fm.get('net_follows')
sign = '+' if isinstance(delta, (int, float)) and delta >= 0 else ''
audience = tbl(age, ['bucket', 'share']) if age else '(demographics_ok: false — below the follower threshold)'
body = (f\"# {fm['platform'].title()} account snapshot — {fm['snapshot_date']}\n\n\"
        f\"## Summary\n{fm.get('followers')} followers ({sign}{delta} this period). ^[extracted]\n\n\"
        f\"## Audience\n{audience}\n\" + (('\n' + tbl(gender, ['gender', 'share']) + '\n') if gender else '') + ' ^[extracted]\n\n'
        f\"## Best Times\nPeak hours (local): {fm.get('online_peak_hours')}. Peak days: {fm.get('online_peak_days')}. ^[extracted]\n\")
path = f\"{sys.argv[2]}/_raw/account/{fm['snapshot_date']}-{fm['platform']}.md\"
cilib.write_note(path, fm, body)
print(json.dumps({'path': path, 'snapshot_id': fm['snapshot_id']}))
" '<ACCOUNT_KEYS json payload>' '<vault_path>'
```

Verified against `cilib.write_note`/`cilib.ACCOUNT_KEYS` directly (run it
with a sample payload and confirm the rendered frontmatter carries every
`ACCOUNT_KEYS` field and the body has `## Summary`/`## Audience`/`## Best
Times`) before relying on it in a live run.
