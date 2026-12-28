# Run records

Each file is one run of one stream in one player. Labels inside the records, such as the name of the test program, were made uniform for
publication, and server times with a local offset were rewritten as the same moment in UTC. No other time, and no frame, event or request, was changed.

## Live breaks (the paper)

Names read `<stream>-<protocol>-<arm>-<player>-r<run>.json`. `job` holds the stream's parameters (explained in `code/breaks/server.py`), `F` the
frames read, `E` the player's events, `V` the version and `server` the requests with their times. A frame is
`[ms, element, visible, program or ad, frame number]`; -1 in the fourth place marks a frame that could not be decoded.
The `*.plan.json` files list the runs of a batch.

| Batch | Contents |
|---|---|
| `brk1-ordinary`, `brk1-changes` | hls.js 1.7.5 (default, and in place off), Shaka 5.4.0 and dash.js 5.3.0: twelve ordinary breaks, and breaks changed after they were announced |
| `avp-ordinary`, `avp-changes`, `avp-faults` | AVPlayer on macOS 27.2.1 |
| `avp-check` | AVPlayer runs that check the instrument (`code/breaks/avplayer/README.md`) |
| `brk2-ordinary`, `brk2-changes`, `brk4-vj10-ordinary`, `brk4-vj10-changes`, `brk2-vj10hlsjs` | dash.js pull request #4868, and the three engines of Video.js 10.10.0 |
| `brk3-1.11.2-*`, `brk3-1.12.0-rc02-*` | Media3 1.11.2 and 1.12.0-rc02 |
| `brk4-seed101` | the second plan of fourteen streams, which tests the rule for hls.js |
| `brk5-faults`, `brk5-faults-media3`, `brk5-recover` | late, failed and empty ad decisions, and network losses; `brk5-recover` with a page that restarts loading |
| `brk6-more` | 6 s segments, late changes, unanswered requests, and the second plan with in place off |
| `brk7-media3`, `brk7-avplayer` | the same for Media3 and AVPlayer; `strict-*` streams withhold a DASH segment until it is available, `again-*` streams use an app that prepares the player again |
| `brk8-dashpr` | stitched DASH on the build of dash.js pull request #4868 |
| `brk9-long`, `brk10-long` | 170 s recordings of hls.js and of the dash.js pull request |
| `brk1-diag` | the first DASH stitcher, which revised Periods that it had already announced; `seg6_*` are stitched HLS recordings with 6 s segments. None of them is scored |

## Single attributes (the companion study)

Names read `<case>-<player>-r<run>-<start>.json.gz`. A record holds requests (`net`), player events (`events`), a sample of playhead and picture about
every 0.5 s (`samples`), playlists and manifests (`bodies`) and the server's log (`server`). Browser runs use Chromium.

| Batch | Contents |
|---|---|
| `cur4` | hls.js 1.7.5 and dash.js pull request #4868, all cases; the fallback players dash.js 5.3.0 and Video.js 8.24.1; Shaka 5.3.9 without an ad container |
| `cur4-noinplace` | hls.js 1.7.5 with `interstitialAppendInPlace` set to false |
| `cur7-shaka540`, `cur7-shaka539`, `cur6-shaka5212` | Shaka 5.4.0, 5.3.9 and 5.2.12 with an ad container |
| `cur5-shaka` | Shaka 5.4.0 without an ad container |
| `cur6-variants540`, `cur6-variants539` | Shaka 5.4.0 and 5.3.9 on variants of break position, window and audio |
| `cur7-hlsjs-controls`, `cur7-shaka-controls` | late tags, failing tags with a resume offset, `X-RESTRICT=JUMP` alone |
| `cur4-phase`, `cur5-hlsjs` | hls.js 1.7.5 with the break moved inside a segment, and with other playlist windows |
| `cur5-latch`, `cur5-offset`, `cur7-hlsjs-offset`, `cur7-hlsjs-log` | changed copies of hls.js 1.7.5 from `code/harness/patch_hlsjs.py` |
| `cur4-ext`, `cur4-ext-old`, `cur6-ext`, `cur6-ext-old` | the Eyevinn live source with breaks 1.4 s into a segment; `-old` is hls.js 1.7.3 and Shaka 5.3.9 |
| `cur4-ext-phase06`, `cur6-ext-phase06`, `cur7-ext-boundary` | the same source with breaks 0.6 s into a segment, and on a boundary |
| `cur8-dashjs` | live DASH in dash.js 5.3.0 and the pull request. In `cur4` the page started playback before the player was ready, and dash.js read the live manifest once; here it reads it throughout. The verdicts are the same |
| `media3-full`, `media3-live` | Media3 1.11.1 on an Android 16 emulator; the live HLS rows use `media3-live` |
| `safari` | Safari 27.3 |
| `apple-sample` | Apple's public sample in hls.js 1.7.5 and Shaka 5.3.9, Chromium on macOS |
| `cur4-vj10`, `cur3-vj10`, `cur3-autoplay` | Video.js 10.10.0, and hls.js 1.7.5 with the `autoplay` attribute |
| `cur3` | a full first round on hls.js 1.7.5, Shaka 5.3.9 and dash.js 5.3.0, compared with `cur4` in `data/results/rounds-first-vs-second.md` |
| `cur4-old`, `cur1`, `cur2`, `oct-2` to `oct-10` | earlier releases: hls.js 1.7.3 and 1.7.4, Shaka 5.2.12, 5.2.19 and 5.3.7, dash.js 5.2.1 |
| `oct-second-machine`, `oct-second-machine-live` | the earlier releases on machine 2, macOS |

The batches `cur1` to `cur3`, `oct-*` and `media3-full` use a live HLS playlist that drops an interstitial's tag while part of its range is still listed, and
a live DASH join that starts just before the event. Compare their live rows only with each other.
