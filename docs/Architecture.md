# Architecture and engineering notes

## Runtime

The browser runs a TypeScript React application bundled by esbuild. Custom CSS controls the responsive layouts, local Inter font and dark/light themes. Framer Motion handles route transitions. FastAPI serves the static bundle and REST API on one origin. One URL and one Python startup command keep the native installation straightforward.

The database stores project ownership, account settings, sessions, subscriptions, usage and the job queue. SQLite WAL is the default. PostgreSQL runs the same parameterized statements through psycopg with row-level locks for queue claims. See database/001.sql for tables, indexes and relationships. The core migration function applies idempotent scripts in filename order. A PostgreSQL advisory lock prevents concurrent startup migrations. Back up before changes and write future migrations to tolerate a repeated run.

Worker supervisors poll a persistent jobs table. PostgreSQL uses FOR UPDATE SKIP LOCKED and SQLite serializes the claim transaction. Jobs carry an immutable snapshot of render settings. Pro jobs have higher priority. The supervisor launches a media process, monitors cancellation, refreshes its heartbeat and aborts on a configurable timeout. Interrupted workers can be retried. Invalid media and ordinary processing errors are marked failed for manual inspection and retry. Server-sent events deliver changed job records and periodic heartbeats.

The CPU implementation uses a database queue instead of Celery. Optional Redis supplies shared rate-limit counters. Media lives on a private filesystem. Both API and workers need the same path. S3 object storage, distributed caching and automatic horizontal scaling are outside this implementation.

## Upload to gallery

1. The browser sends filename, byte count, options and a fingerprint derived from last modification time and SHA-256 of the initial 64 KiB. This is a resume hint. It does not authenticate the file. Ordered chunks are checked against the current length and declared total. Completion creates an analysis job.
2. FFprobe reads duration, rotation, dimensions, codec, audio and frame rate. FFmpeg produces a maximum 960 × 720 editing proxy at 24 fps and 16 kHz mono PCM audio. Source media stays unchanged. WAV scratch data is removed after the speech pass.
3. Faster-Whisper transcribes bounded audio windows with VAD and word timestamps. Short cue groups accumulate until punctuation or a length threshold. Missing weights or inference failure produces an explicit unavailable status. The rest of the analysis can continue. The UI also supports manual cues.
4. NumPy measures RMS loudness per 100 ms, quiet spans and transient peaks. The peaks are approximate beat candidates. OpenCV samples proxy frames, compares grayscale histograms, assesses contrast and edge sharpness, and measures motion. The system uses a Haar face cascade and a HOG people detector with motion regions as a fallback. It smooths subject positions until a hard cut. Relative mouth-region motion weighted by audio energy helps choose between faces. There is no identity recognition, lip-sync model, diarization or persistent arbitrary-object tracker.
5. The ranker forms overlapping candidates around sentence starts, pauses and visual changes. It prefers complete sentence ends near the duration target. Information density, opening cues, audio energy, motion, visible faces, scene changes and frame quality contribute to ranking. For English, the ONNX version of all-MiniLM-L6-v2 embeds four-cue groups. Topic consistency and similarity to editorial descriptions contribute 20% when available. A greedy pass suppresses near-duplicates. Scores provide a relative editorial estimate. The model has no platform reach or view-count calibration.
6. A brand kit can add opening and closing media, font, colors, watermark and transition. Each selection gets editable timeline data and a real 480p preview. An analysis rerun adds new reels and leaves earlier manual edits intact. If an export is running, wait before regenerating the source analysis.

## Editing and export

A timeline consists of ordered source intervals, source-time cues, optional independent video inserts, crop keys, one text layer, one logo layer and a music bed. Undo and redo live in the current browser editor. Edits are debounced and saved using an integer revision to detect concurrent writes. The proxy preview approximates several effects. Use Proof for the FFmpeg result. Proof and export use the same filter builder, but only export reads the full original.

The worker seeks each part, adjusts playback speed and aspect ratio, and composes a concat graph. More than 12 parts are rendered in groups and concatenated to bound concurrent decoder count. The editor accepts up to 120 sections. Subtitles are intersected with the included intervals. The start time of an included word is the sum of the preceding edited durations plus its offset inside the current interval divided by speed. The same mapping drives ASS, SRT and WebVTT. After a text edit without word timings, the renderer distributes words across the cue. ASS supports basic animation, box, outline and shadow. Script coverage depends on the chosen font. Included Noto fonts cover Bengali, Devanagari, Tamil, Telugu and Arabic. Some color emoji may need a compatible monochrome font.

Tracked framing interpolates a bounded number of crop points, clamps each crop inside the frame and scales with Lanczos. Podcast and gaming layouts use fixed stacked regions. Check them manually on your source. Manual and tracked crop settings apply to single-view layouts. The blurred-fill, split and gaming compositions use separate filters. Automatic zoom uses alternating punch-ins at cuts. Transition options are hard cut and a short fade through black or white. There is no neural super-resolution model or generative B-roll. The standard resize option is labeled as upscaling when requested dimensions exceed the source. Even a large source can need enlargement after cropping.

Audio options include filtering, compression, dynamic normalization, fades and sidechain ducking. The music comes from user media. Silent videos get a silent track for reliable concatenation. Delivery uses H.264 or HEVC in MP4, or VP9 and Opus in WebM. Software encoding supports quality or bitrate presets. NVENC is optional for H.264 and HEVC. FFprobe verifies expected dimensions before a completed export is exposed. ZIP files use disk scratch space. Rendering is bounded by the worker's time and memory configuration.

## Provider configuration

Use environment variables, never client-side secrets. All providers below are optional for local clipping.

| Provider | Configure and check |
| --- | --- |
| Models | Run scripts/models.py to populate the local Hugging Face cache. Default Whisper tiny is multilingual. MiniLM is English only. |
| Writing | Local suggestions extract sentences, topic terms and platform-specific prompts. For model-written alternatives, set WRITER_URL to a trusted OpenAI-compatible API root ending in /v1, plus WRITER_MODEL and optional WRITER_KEY. Transcript excerpts are sent to that server. If it fails, local suggestions remain available. |
| Translation | Set TRANSLATE_URL to a LibreTranslate-compatible /translate endpoint and optional TRANSLATE_KEY. The Captions panel then offers translation. Confirm the language pair on that server. Save and review cues before translating. |
| Cloud links | IMPORT_HOSTS contains comma-separated, exact trusted HTTPS hosts. Signed storage URLs need a supported filename extension, direct HTTP 200 response and no redirect. Restrict hosts and outbound traffic to the storage domains you operate. There is no Drive/Dropbox picker or social-site downloader. The importer does not forward browser cookies. A signed URL is sensitive and is stored in job configuration until import succeeds. |
| Google | Configure GOOGLE_ID and GOOGLE_SECRET and register PUBLIC_URL followed by /api/google/callback as the redirect URI. The code uses state validation, code exchange and verified Google userinfo. |
| Email | Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and MAIL_FROM. Requires STARTTLS. In local mode without SMTP, links are printed to the terminal. Set ADMIN_EMAIL before registering, then verify the account. |
| Razorpay | Default local BILLING=development updates a test ledger only. For provider tests use a separate deployment and authenticated test account, BILLING=provider, RAZORPAY_KEY, RAZORPAY_SECRET, RAZORPAY_WEBHOOK_SECRET and provider monthly plan IDs RAZORPAY_PREMIUM and RAZORPAY_PRO. Configure the HTTPS webhook at /api/billing/webhook. Use monthly INR plans matching ₹499 and ₹999. The server opens a hosted subscription link, grants access on a signed subscription.charged event with a captured matching payment and handles cancelled, halted, expired and completed events. Payment IDs prevent duplicate ledger entries. A printed receipt and provider invoice reference are available. Tax invoice generation and failed-payment reconciliation require additional operational work. |

## Operating boundaries

- Local mode is for a trusted machine. Guest sessions have Pro access for testing. For a private server set APP_MODE=server, PUBLIC_URL to the exact HTTPS origin, a random SECRET_KEY of at least 32 characters, SMTP credentials and ADMIN_EMAIL. Replace the loopback gateway with proper TLS ingress. Do not enable an external provider on a shared installation without notice and authorization.
- Passwords use per-user salted scrypt. Session and email tokens are stored as HMAC digests with expiry. File delivery checks both a time-limited signature and an active owner session. Same-origin writes require a custom header. Requests use parameterized queries. Limit ingress and rate-limit per user/IP at the reverse proxy. Keep private storage out of the static directory and do not log signed query strings.
- Compose applies non-root execution, dropped capabilities, read-only image layers and resource limits to app services. The local process supervisor separates jobs for cancellation. It is not a strong security sandbox. Some media validation and thumbnail/asset probing occur in the API process. Separate privileged data, scan uploads, isolate individual decoders, restrict worker egress and avoid placing provider secrets in media containers before accepting untrusted public uploads.
- Account deletion removes its relational records and managed media. Project deletion removes its clips and exports. Monthly processing usage survives project deletion until account removal. The worker periodically prunes expired sessions and inactive projects if retention is set. The admin can discard incomplete uploads older than 48 hours. Monitor disk growth and orphaned files after crashes. Inactive guest data also needs a retention policy. No training pipeline consumes uploads.
- The browser's search operates on the loaded project page. Project pagination uses offset and limit. Workspace job history is capped at 200 rows and the streaming snapshot at 100. Support is an internal ticket queue. The starter legal pages describe application behavior and require operator-specific review.

## Upstream references

- [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)
- [Sentence Transformers MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [Google identity flow](https://developers.google.com/identity/openid-connect/openid-connect)
- [Razorpay subscriptions](https://razorpay.com/docs/payments/subscriptions/integration-guide/) and [webhook verification](https://razorpay.com/docs/webhooks/validate-test/)
- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html)

The four original sample cover images were generated for this project. The sample builder uses FFmpeg’s flite source and original text. Frontend and font notices are included in docs. Models are fetched from their upstream repositories and are not redistributed in the ZIP.
