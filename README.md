# A Hidden Cost of Server-Guided Ad Insertion in Live Video Streaming: reproducibility artifact

Code, test streams, run records and results behind the paper "A Hidden Cost of Server-Guided Ad Insertion in Live Video Streaming" by Prashant Chaudhary.

With server-guided ad insertion the video player switches between program and ad, through HLS Interstitials or the Alternative MPD
events of MPEG-DASH. With server stitching the server puts the ad into the stream. This artifact plays the same live breaks both ways
in AVPlayer, Shaka Player, Media3, hls.js and dash.js, and records which ad frames reached the screen, when the program came back,
and what the player reported.

## Identifiers

| | |
|---|---|
| This version (1.0.0) | https://doi.org/10.5281/zenodo.23520097 |
| All versions | https://doi.org/10.5281/zenodo.23520096 |
| Repository | https://github.com/methodtrace/2026-sgai-live-ad-breaks, tag `v1.0.0` |

## Check the results

```bash
python3 run_all.py
```

This needs Python 3.11 or later and bash, with no packages and no network. It checks every file against `MANIFEST.sha256`, recomputes
every result in `data/results` from the run records in `data/runs`, and compares the output byte for byte. It takes under a minute on a
multi-core machine. The last line is `ALL PASSED`.

`data/results/coverage.csv` (a reading of the two specifications) and `data/results/screencheck.json` (a filmed page, see below) are
inputs, so the program checks their hashes and does not recompute them.

## Where each result is

| In the paper or its supplement | File |
|---|---|
| Tables 2, 4 and 6; Tables S1 to S6 | `data/results/paper_tables.md`, built by `code/breaks/paper_tables.py` from `avp.csv` and `brk1.csv` to `brk7.csv` |
| Stitched DASH on the dash.js pull request | `brk8.csv` |
| Time that the ad server has for its decision | `timing.csv` |
| Player events against the plan of the break | `events_vs_plan.csv` |
| Order of the ads shown | `creative_order.txt` |
| Length of the freezes | `data/runs/brk9-long` and `data/runs/brk10-long`, 170 s recordings that are not scored |
| Companion study | `docs/companion-study.md`; its tables come from `headline-hls`, `headline-dash`, `events_vs_frames.csv` in the batch directories, `event_oracle.csv`, `counting_rules.csv` and `coverage.csv` |

File names without a directory are in `data/results`. In `avp.csv` and `brk*.csv` a row is one stream in one player, with the number of
runs, the number that passed, the seconds of each ad shown, the return point and the longest still picture.

The figures need matplotlib: `python3 code/breaks/figures.py <dir>` draws those of the paper, `python3 code/analysis/figures.py <dir>`
those of the companion study.

## Layout

| Path | Contents |
|---|---|
| `code/breaks/` | the live breaks of the paper: stream server (`server.py`), run plans (`plan.py`), coded media (`make_coded.py`), browser page and runner, scoring (`score.py`, `table.py`), expected outcomes (`EXPECTED.md`), and the AVPlayer program (`avplayer/`) |
| `code/media3probe/` | Android app for Media3 and its two runners |
| `code/hlsgen/`, `code/content/` | stream generator and test media of the companion study |
| `code/harness/` | browser harness of the companion study; `patch_hlsjs.py` makes the changed copies of hls.js; `vendor/` holds the build of dash.js pull request #4868 |
| `code/analysis/` | evaluator and tables of the companion study |
| `code/external/` | setup of the independent live source, Eyevinn's sgai-ad-proxy |
| `data/runs/` | one JSON file per run; `data/runs/README.md` lists the batches and the record format |
| `data/content/` | the media files of the companion study |
| `data/results/` | every result |
| `docs/` | the companion study, and `RUNNING.md` on how to play the streams again |

## Run the streams again

`docs/RUNNING.md` has the steps. Players and browsers move on, so use the versions named there to repeat the measurements.

## Licenses

Code is under Apache-2.0 (`LICENSE`), and `data/` and `docs/` under CC BY 4.0 (`LICENSE-DATA`). The dash.js build in
`code/harness/vendor/` keeps its own license.
