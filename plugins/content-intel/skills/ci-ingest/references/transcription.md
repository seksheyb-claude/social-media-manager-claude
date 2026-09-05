# Transcription procedure

Governs `transcript_source`, `transcript_confidence` (both passed in the
`write_raw_post.py` payload — the rest of the transcript machine keys are
derived by that script) and the raw text that goes in `text.transcript`.
Read `references/composio-conventions.md`'s "never re-transcribe" rule first:
**before attempting anything below**, read the existing raw note (if any) for
this `content_id` and skip straight to "already done" when
`transcript_source` is already `youtube_captions_manual`,
`youtube_captions_asr`, `deepgram`, or `manual` **and** `transcript_status` is
not `missing`.

`content-intel.config.yaml ingest.transcription` selects the strategy per
platform: `yt: captions` (only mode implemented — no YT ASR fallback via
Deepgram in Phase 1) and `ig_reels: deepgram` (the only other value is
`none`, which skips Reel transcription entirely — leave `transcript_source:
"none"`, no ingest note, this is a client/workspace choice, not an error).

## Static formats

`image`/`carousel` never get a transcript call — `write_raw_post.py` forces
`transcript_source: not_applicable` regardless of what is passed, so skip
this whole procedure for those formats. `story` is skipped by default in
Phase 1 (no config slot for story transcription) — its `transcript_status`
ends up `missing`, which is expected, not a partial-ingest flag.

## YouTube — captions

1. `yt_captions_list` Execute `{videoId: id}` → `items[]`, each with
   `snippet.{language, trackKind, isAutoSynced, status}` and top-level `id`
   (the caption track id).
2. **Track selection**: prefer a track where `trackKind == "standard"` and
   `isAutoSynced == false` (a human-authored caption). Among multiple such
   tracks, prefer `language` matching `content-intel.config.yaml timezone`'s
   implied locale or literal `"en"`, in that order. If none qualifies, fall
   back to any `trackKind == "asr"` (or `isAutoSynced == true`) track in the
   same language preference order. No qualifying track at all → `transcript_source: "none"`, done.
3. `transcript_source` = `"youtube_captions_manual"` when the selected track
   is the human one, else `"youtube_captions_asr"`.
4. `yt_caption_download` Execute `{captionId: <selected id>}` → a raw `.vtt`
   text body (see the fixture at
   `tests/fixtures/composio/youtube/caption_track.vtt` for the exact shape).
   **Parse**: drop the leading `WEBVTT` line and any blank lines; drop every
   line that is a cue-timing line (matches `HH:MM:SS.mmm --> HH:MM:SS.mmm`);
   join every remaining line with a single space to form `text.transcript`.
   A one-shot parse (no dedicated script — this is text reshaping, not a
   metric):
   ```
   python3 -c "
   import re, sys
   lines = sys.stdin.read().splitlines()
   out = [l for l in lines if l.strip() and l.strip() != 'WEBVTT'
          and '-->' not in l]
   print(' '.join(out))
   " < caption.vtt
   ```
5. `transcript_confidence`: leave `null` for a manual track (write_raw_post.py
   defaults `youtube_captions_manual` to 0.98); for an ASR track, `0.75`
   unless the response carries its own confidence signal (it does not, in the
   Data API — use the default).
6. `403` on download (the video owner hasn't authorized this app for that
   track — see the `caption_download_403.json` fixture): this is the
   "scope missing" bucket in `composio-conventions.md` — null the transcript
   for this run (`transcript_source: "none"`), do **not** count it against
   the retry budget below (a 403 is a permissions wall, not a transient
   failure — retrying does not help), and add
   `"captions_403: owner has not authorized caption downloads"` to
   `ingest_errors`.

## Instagram Reels — Deepgram

1. `deepgram_transcribe` Execute `{url: <media_url>}` — no separate
   captions-list step; Deepgram transcribes the raw media file directly.
2. **Before calling**, check the media URL is still fresh: if a prior attempt
   this run already 403/404'd on this same `media_url` when downloading, or
   the URL is older than a few hours from a cached list response, refetch it
   once via `ig_user_media` (a single-item `get`, not a full re-list) and
   retry the Deepgram call once with the fresh URL — this is the
   composio-conventions "expired media_url" rule, applied here because
   Deepgram fetches the URL server-side and reports the same failure shape.
3. On success, `results.channels[0].alternatives[0]`:
   - `.transcript` → `text.transcript`
   - `.confidence` → `transcript_confidence` (already 0–1, no conversion)
   - `transcript_source` = `"deepgram"`.
4. **Bad URL** (`err_code: "INVALID_URL"`, see
   `tests/fixtures/composio/deepgram/transcribe.badurl.json`): apply the
   refetch-once rule from step 2; if it fails again, this is a Deepgram
   failure — go to the retry-budget rule below.

## Retry budget (max 2 attempts per `content_id`, both Deepgram and captions-403 share it)

There is no dedicated counter field in `cilib.MACHINE_KEYS` for this, so track
it through `ingest_errors` on the existing note: before attempting, read the
existing raw note's frontmatter `ingest_errors` list. If it already contains
an entry starting with `"transcript_attempt_1:"`, this run's attempt is
attempt 2 — on a second failure, stop trying for this `content_id` entirely
this run (do not schedule further automatic retries): set
`transcript_source: "none"` and write
`ingest_errors: ["transcript_exhausted: <last error message>"]` in the
payload (replacing, not appending — `write_raw_post.py` does not merge lists
across runs). On a first failure, write
`ingest_errors: ["transcript_attempt_1: <error message>"]` so the next
scheduled run knows to try attempt 2. A success at either attempt clears
this bookkeeping (the payload just carries the real `transcript_source` and
no `transcript_exhausted`/`transcript_attempt_1` entry).

This retry budget applies **only** to Deepgram failures and Instagram Reels
(YouTube caption `403`s are permission walls, not retried — see above); a
YouTube video with no qualifying caption track at all is also not retried
(there is nothing that a second attempt would find differently).
