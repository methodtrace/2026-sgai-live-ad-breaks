# Playing the streams again

The stored records are enough to check the results (`python3 run_all.py`). These steps record new runs, on Linux or macOS. Run them from the repository root.

Needed: Python 3.11 or later with numpy, Node 20 or later, and ffmpeg 6 or later. The companion study also needs Go 1.24 or later.

## Players and browser

```bash
( cd code/harness && npm ci && npx playwright install chromium && ln -sfn ../vendor/dashjs-pr4868 node_modules/dashjs-pr4868 )
export NODE_PATH="$PWD/code/harness/node_modules"
```

This installs hls.js 1.7.5, Shaka Player 5.4.0, dash.js 5.3.0, Video.js 8.24.1 and 10.10.0, and the earlier releases, at the versions of `package-lock.json`.

## Live breaks (the paper)

```bash
mkdir -p local && python3 code/breaks/make_coded.py local/coded
python3 code/breaks/server.py local/coded code/harness/node_modules 8347 &
node code/breaks/run.js data/runs/brk1-ordinary.plan.json local/runs/brk1-ordinary 2 8347
python3 code/breaks/table.py local/brk1.csv local/runs/brk1-ordinary
```

A run takes about 100 s and is skipped when its record exists. The other plans are `data/runs/*.plan.json`; `code/breaks/plan.py` writes them.

- **AVPlayer** (macOS 27, Swift 6.4): `code/breaks/avplayer/README.md`.
- **Media3**: build the app with Gradle 9.3.1, JDK 17 and an Android SDK (`gradle -p code/media3probe -Pmedia3=1.11.2 :app:assembleDebug`), start an emulator with
  Android 16 (API 36), then run `python3 code/media3probe/run_breaks.py <plan.json> <out dir> 8347 --apk <app-debug.apk>`.
- **Filmed page**: `code/breaks/screencheck.js` films the page while Shaka plays a guided ad and decodes the filmed pictures.

## Single attributes (the companion study)

```bash
mkdir -p .local-data/vod .local-data/hlsgen && tar -xzf data/content/vodroot.tar.gz -C .local-data/vod
( cd .local-data && git clone https://github.com/Dash-Industry-Forum/livesim2 && cd livesim2 && git checkout 66d9730 && go build -o ../livesim2-bin ./cmd/livesim2 )
( cd .local-data && ./livesim2-bin --vodroot ./vod --port 8888 --logformat json > livesim2.log 2>&1 ) &
python3 code/hlsgen/hlsgen.py --vodroot .local-data/vod --logdir .local-data/hlsgen --port 8090 &
( cd code/harness && node server.js ) &
python3 code/harness/matrix.py --out local/runs/new --reps 3
python3 code/analysis/evaluate.py --out local/results/new local/runs/new
```

Live cases follow the clock, with breaks on every full UTC minute, so a full plan takes about 100 minutes.

| Variable | Effect |
|---|---|
| `SGAIC_NOINPLACE=1` | adds hls.js with `interstitialAppendInPlace: false` |
| `SGAIC_LIB_HLSJS`, `SGAIC_LIB_SHAKA` | another installed copy, by folder name under `node_modules`: `hls.js-1.7.3`, `hls.js-1.7.4`, `shaka-player-5.2.12`, `shaka-player-5.3.9`, or `hls.js-latch`, `hls.js-offset` and `hls.js-log` after `python3 code/harness/patch_hlsjs.py code/harness/node_modules` |
| `SGAIC_SHAKA_SINGLE=1` | Shaka without an ad container |
| `SGAIC_VJ10=1` | the media elements of Video.js 10 |
| `SGAIC_AUTOPLAY=1` | the `autoplay` attribute on the video element |
| `SGAIC_BROWSER` | `chromium` (default), `chrome`, `msedge`, `webkit`, `firefox` or `safari` |
| `PW_EXEC` | path of another Chromium |

- **Independent live source**: `code/external/external_source.sh start`, then `matrix.py --only ext-live --ext-url http://localhost:3333/origin/master.m3u8`.
- **Safari**: `sudo safaridriver --enable`, `pip install selenium==4.27.1`, then `matrix.py` with `SGAIC_BROWSER=safari`.
- **Media3**: `python3 code/media3probe/run_media3.py --out <dir> --apk <app-debug.apk>` with an emulator running.
