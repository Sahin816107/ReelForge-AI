# Execution and verification report

Tests were run on Linux with Python 3.12, FFmpeg 7.1.6, CPU encoding, OpenCV 4.13, Faster-Whisper tiny and the quantized English MiniLM model. The test input was an original 960 × 540 narrated photo essay. These are functional checks on short controlled fixtures, not accuracy benchmarks, scalability claims or release certification.

| Check | Observed result |
| --- | --- |
| Fresh Python environment | Installed requirements, loaded cached models and passed pip check |
| HTTP integration, SQLite | 25 passing checks in one run, including two resume checks on separate uploads |
| HTTP integration, temporary PostgreSQL | Same 25 checks passed using a loopback server and isolated test cluster |
| Browser workflow | Eight groups passed in headless Chromium. Tested desktop and 390 px layouts, real file selection, generation, proxy playback, split and undo, caption edit, autosave, rendered proof, export, ZIP, social suggestions, JPEG, kit, upload, light theme and tickets |
| Software effects | Six short cases passed including blur, split, gaming, rotation, silent WebM input and a 14-part timeline. Rendered H.264, HEVC and VP9 with multiple frame rates. Cases combine music, logo, inserts, speed, color, noise filtering and ducking. |
| Authentication | Registration, login, logout, verification, reset, admin restriction and isolation of a second account passed |
| Local AI | Nonempty timed English transcription, face detections, nonconstant audio waveform, MiniLM inference and ranked highlights verified. No semantic accuracy or lip-sync benchmark was performed. |
| Delivery | Byte ranges, SRT/VTT, downloads, ZIP integrity, plan ceiling, cancellation of a queued batch item, retry after repairing a corrupt fixture and project deletion passed |
| Development billing | Local plan change and ledger tested without funds. An independent synthetic callback test passed invalid-signature rejection, valid activation, duplicate handling, cancellation and late delivery. No Razorpay API or provider sandbox transaction was exercised. |
| TypeScript and UI | Type check and production bundle completed. Desktop, mobile, upload, gallery, editor and proof screens inspected. |
| Deployment | Compose YAML parsed. Docker Engine, native Windows, SMTP delivery, Google OAuth, external storage downloads, Redis, translation, external writing providers, CUDA and NVENC were not exercised. |

## Decoded output sizes

Each test file was downloaded, inspected using FFprobe and decoded end-to-end by FFmpeg with errors treated as failures. The short 4K checks used approximately one second of video and the Draft software preset. The source was smaller than the outputs. These are ordinary resizes.

| Test | FFprobe video | Audio |
| --- | --- | --- |
| Vertical Full HD | 1080 × 1920, H.264, 24 fps | AAC |
| Vertical 4K | 2160 × 3840, H.264, 24 fps | AAC |
| Landscape 4K | 3840 × 2160, H.264, 24 fps | AAC |
| Separate sample reel | 1080 × 1920, H.264, 30 fps, 13.24 s | AAC stereo |

The 15-second target on the 25.44-second interview yielded intervals 0–13.24 and 13.98–25.438 seconds. The standalone sample uses the first selection with larger lavender karaoke captions, voice enhancement and a short audio fade. It uses synthetic narration over still photographs. A full decode of the delivered sample succeeded. The sample does not demonstrate live multi-speaker tracking.

## Reproduce

Start from the root with the virtual environment active. Cache models first. The integration suite creates disposable media, an API process and a real worker. TEST_DB, if provided, must point to an empty disposable PostgreSQL database. Leave it unset for SQLite. Tests provision accounts and change records. Do not target real user data.

```bash
python scripts/models.py
python -m tests.integration
python -m tests.effects
python -m tests.billing
```

Set REQUIRE_SEMANTICS=1 to require the ONNX inference assertion. It was enabled for the recorded integration runs. Set OFFLINE=1 to avoid network model checks after download. To verify the interface, use an isolated local installation with an empty development store, start server.py in another terminal and run the following.

```bash
python -m pip install playwright
python -m playwright install chromium
python -m tests.browser
```

Override TEST_URL for a different loopback port, or CHROMIUM for a specific H.264-capable browser executable. The browser test creates a guest project, brand, export and support ticket in that development installation.

## Limits of the results

No full-length 10 GiB upload, multi-hour render, real-world load test, penetration test, accessibility audit, native-4K detail assessment, human translation evaluation or multilingual transcription accuracy study was performed. The default local pipeline is usable without API keys. Production service configuration and further validation are required before public launch.
