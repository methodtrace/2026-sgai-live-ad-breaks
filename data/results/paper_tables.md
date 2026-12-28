## totals

| Player | Stitched HLS | Stitched DASH | Guided HLS, ordinary | Guided HLS, changed | Guided DASH, ordinary | Guided DASH, changed |
|---|---|---|---|---|---|---|
| AVPlayer, macOS 27.2.1 | 14 of 14 | - | 11 of 12 | 8 of 9 | - | - |
| Shaka Player 5.4.0 | 14 of 14 | 16 of 16 | 12 of 12 | 1 of 9 | 12 of 12 | 0 of 5 |
| Media3 1.11.2 | 14 of 14 | 15 of 16 | 8 of 12 | 5 of 9 | - | - |
| hls.js 1.7.5, in place off | - | - | 12 of 12 | 5 of 9 | - | - |
| hls.js 1.7.5, default | 14 of 14 | - | 4 of 12 | 1 of 9 | - | - |
| dash.js 5.3.0 | - | 16 of 16 | - | - | - | - |
| dash.js pull request #4868 | - | - | - | - | 3 of 12 | 4 of 5 |
| Video.js 10.10.0, its own HLS engine | 0 of 14 | - | - | - | - | - |

## faults

| Player | Decision, guided | Decision, stitched | Network, guided | Network, stitched | Still (s), guided | Still (s), stitched |
|---|---|---|---|---|---|---|
| AVPlayer, HLS | 3 of 4 | 4 of 4 | 3 of 3 | 3 of 3 | 0.1; 0.1 | 2.1; 12.2 |
| Shaka, HLS | 4 of 4 | 4 of 4 | 1 of 3 | 3 of 3 | 3.6; 14.0 | 1.4; 11.3 |
| Media3, app does not restart, HLS | 1 of 4 | 4 of 4 | 3 of 3 | 0 of 3 | 0.3; 0.2 | to end; to end |
| Media3, app prepares again, HLS | - | - | - | 0 of 3 | - | 2.0; 12.3 |
| hls.js, default, HLS | 2 of 4 | 4 of 4 | 0 of 3 | 0 of 3 | to end; to end | to end; to end |
| hls.js, in place off, HLS | 4 of 4 | - | 0 of 3 | - | to end; to end | - |
| hls.js, in place off, page restarts, HLS | - | - | 3 of 3 | 3 of 3 | 0.1; 4.4 | 1.8; 11.9 |
| Shaka, DASH | 2 of 3 | 3 of 3 | 1 of 3 | 3 of 3 | 3.1; 13.3 | 0.1; 5.6 |
| Media3, DASH | - | 3 of 3 | - | 2 of 3 | - | 0.1; to end |
| dash.js, DASH | 1 of 3 | 3 of 3 | 2 of 3 | 0 of 3 | 0.1; 0.2 | 48.2; 48.3 |

## reports

| Player | Failed on screen | Reported as a normal break | Raised an error | Exposed by the plan |
|---|---|---|---|---|
| AVPlayer, macOS 27.2.1, HLS | 2 | 2 | 0 | 1 |
| Shaka Player 5.4.0, HLS | 8 | 8 | 0 | 6 |
| Shaka Player 5.4.0, DASH | 5 | 5 | 0 | 4 |
| Media3 1.11.2, HLS | 8 | 8 | 0 | 8 |
| hls.js 1.7.5, in place off, HLS | 4 | 4 | 0 | 4 |
| hls.js 1.7.5, default, HLS | 16 | 2 | 14 | 14 |

## streams

| Stream | Segment (s) | Position in segment | Announced ahead (s) | Window (s) | Ad | Resume offset | Snap |
|---|---|---|---|---|---|---|---|
| o01 | 2 | 0.7 | 10 | 36 | list of two | absent | off |
| o02 | 6 | 0 | 40 | 60 | one address | absent | on |
| o03 | 4 | 0.3 | 0 | 36 | list of one | equal | on |
| o04 | 2 | 0 | 40 | 24 | list of one | equal | off |
| o05 | 6 | 0.7 | 0 | 24 | list of two | equal | on |
| o06 | 4 | 0.3 | 10 | 24 | one address | absent | off |
| o07 | 2 | 0.7 | 0 | 60 | one address | equal | off |
| o08 | 4 | 0 | 10 | 60 | list of two | equal | on |
| o09 | 6 | 0.3 | 10 | 60 | list of one | absent | off |
| o10 | 2 | 0.3 | 40 | 36 | list of two | equal | on |
| o11 | 6 | 0 | 0 | 36 | one address | absent | on |
| o12 | 4 | 0.7 | 40 | 36 | list of one | absent | on |

## perstream

| Stream | AVPlayer | Shaka, HLS | Media3 | hls.js, in place off | hls.js, default | Shaka, DASH | dash.js pull request |
|---|---|---|---|---|---|---|---|
| o01 | 7.97 + 8; 16 | 7.97 + 8; 16 | 7.77 to 7.93 + 7.83; 16 to 16.13 | 8 + 8; 16 | x 0 + 0; 0 | 7.97 + 8; 16.03 | x 7.93 + 0; no return |
| o02 | 7.97; 6.03 | 7.97; 8.03 | x 7.77 to 7.87; -28 to -27.9 | 8; 6 | x 5.9; 6 | 7.97; 8.03 | x 7.93; no return |
| o03 | 8; 6.83 | 7.97; 8.07 | 7.87; 6.9 | 8; 6.8 | x 0; 25.8 | 7.97; 8.03 | 7.63; 8 |
| o04 | 7.97; 8.03 | 7.97; 8.07 | 7.87; 8 | 8; 8 | x 0; 35 | 7.97; 8.03 | 7.67; 8 |
| o05 | x 8 + 7.97; 19.83 | 7.97 + 8; 16.13 | 7.77 to 7.9 + 7.83; 17.97 | 8 + 8; 13.8 | x 7.9 + 4; 13.8 | 8 + 8; 15.97 | x 7.93 + 0; no return |
| o06 | 7.97; 8 | 7.97; 8 | 7.7; 8.07 | 8; 8 | 8; 8 | 8; 8.03 | x 7.93; no return |
| o07 | 7.97; 8.03 | 7.97; 8.07 | 7.87 to 8; 8 to 8.13 | 8; 8 | x 6.6; 6.6 | 7.97; 8.03 | 7.67; 8 |
| o08 | 7.97 + 7.97; 16.03 | 7.97 + 8; 16.1 | x 7.67 to 7.83 + 7.8 to 7.9; 4 | 8 + 8; 16 | 7.9 + 8; 16 | 7.97 + 8; 16.03 | x 7.93 + 0; no return |
| o09 | 7.97; 8 | 7.97; 7.97 | 7.73 to 7.97; 8.17 | 8; 8 | 8; 8 | 7.97; 8.03 | x 7.93; no return |
| o10 | 7.97 + 7.97; 15.43 | 7.97 + 8; 16.1 | x 7.7 to 7.87 + 7.77 to 7.93; -24.6 to -22.6 | 8 + 8; 15.4 | x 0 + 0; no return | 8 + 8; 16.03 | x 7.93 + 0; no return |
| o11 | 7.97; 6.03 | 7.97; 8.03 | 7.8 to 7.93; 6 | 8; 6 | 8; 6 | 7.97; 8.03 | x 7.93; no return |
| o12 | 7.97; 9.23 | 7.97; 7.97 | x 7.67 to 7.8; -30.8 to -30.67 | 8; 9.2 | x 6.67; 32.2 | 8; 8.03 | x 7.93; no return |
| Cut, told before | 19.97; 20.03 | x 19.97; 23.97 | 19.4 to 19.67; 20 | 20.13; 20 | x 0; no return | x 32; 32.03 | 20.13; 20 |
| Cut, told before, short tag | 19.97; 20.03 | x 31.97; 32.03 | x 31.37 to 31.7; 32 | 20.13; 20 | x 0; no return | - | - |
| Cut, told during | 20; 20 | x 20.4; 23.97 | x 31.17 to 31.5; 32 to 32.1 | x 32; 20 | x 0; no return | x 31.97; 32.03 | 20.13; 20 |
| Cut, told during, short tag | 20; 20 | x 32; 32.03 | x 31.23 to 31.37; 32.07 | x 32; 20 | x 0; no return | - | - |
| Extend | 19.97 + 7.97; 28.03 | 20 + 8; 28.37 | 19.53 to 19.67 + 7.73; 28.07 | 20.13 + 8; 28 | x 0 + 0; no return | x 19.97; 20.03 | 28.13; 28 |
| Cancel | 0; 0 | x 0, other ad 7.97/8.0; 8.03 | 0; 0 to 0.1 | x 0, other ad 8.0; 0 | x 0, other ad 8.0; 0 | x 0, other ad 7.97/8.0; 8.03 | x 0, other ad 7.93; no return |
| Cancel, short tag | 0; 0 | x 0, other ad 7.97/8.0; 8.03 | x 0, other ad 7.8/7.9/7.93; 8 | x 0, other ad 8.0; 0 | x 0, other ad 8.0; 0 | - | - |
| Withdraw | x 0, other ad 7.97/8.0; 8 | x 0, other ad 7.97/8.0; 8.03 | 0; 0 | 0; 0 | 0; 0 | x 0, other ad 7.97; 8.03 | x 0, other ad 7.67; 8 |
| Swap | 7.97; 8 | x 8, other ad 7.97/8.0; 8.03 | 7.77; 8 | 8; 8 | x 0; no return | x 0, other ad 7.97/8.0; 8.03 | 7.67; 8 |

## more

| Setting | Change | AVPlayer | Media3 | hls.js, in place off | hls.js, default | Shaka, HLS | Shaka, DASH | dash.js pull request |
|---|---|---|---|---|---|---|---|---|
| 6 s segments | Cut, told before | 19.97; 20 | 19.5; 20 | 20.13; 20 | 20.13; 20 | x 19.97; 31.97 | x 32; 32.03 | 20.13; 20 |
| 6 s segments | Cut, told during | 20; 20.03 | x 31.03 to 31.33; 32 to 32.17 | x 32; 20 | x 32; 20 | x 20; 31.97 | x 32; 32.03 | 20.13; 20 |
| 6 s segments | Extend | 19.97 + 7.97; 28 | 19.53 to 19.73 + 7.73; 28 to 28.33 | 20.13 + 8; 28 | 20.1 + 8; 28 | 19.97 + 8; 28.43 | x 19.97; 20.03 | 28.1; 28 |
| 6 s segments | Cancel | 0; 0 | 0; 0 | x 0, other ad 8.0; 0 | x 0, other ad 8.0; 0 | x 0, other ad 8.0; 7.97 | x 0, other ad 7.97/8.0; 8.03 | x 0, other ad 7.93/7.97; no return |
| 6 s segments | Withdraw | x 0, other ad 7.97/8.0; 8 | 0; 0 | 0; 0 | 0; 0 | x 0, other ad 8.0; 7.97 | - | - |
| 6 s segments | Swap | 7.97; 8 | 7.9; 8 to 8.13 | 8; 8 | 8; 8 | x 8, other ad 7.97/8.0; 7.97 | x 0, other ad 7.97/8.0; 8.03 | 7.67; 8 |
| told 4 s before | Cut | 20; 20 | x 31.07 to 31.47; 32 to 32.13 | 20.13; 20 | x 0; no return | x 20; 23.97 | x 31.97; 32.03 | 20.1; 20 |
| told 4 s before | Cancel | 0; 0 | x 0, other ad 7.7/7.8/7.83; 8.07 | x 0, other ad 8.0; 0 | x 0, other ad 8.0; 0 | x 0, other ad 7.97/8.0; 8.03 | x 0, other ad 8.0; 8.03 | x 0, other ad 7.93/7.97; no return |
| told 4 s before | Withdraw | x 0, other ad 7.97/8.0; 8 | x 0, other ad 7.67/7.77/7.9; 8.1 | 0; 0 | 0; 0 | x 0, other ad 8.0; 8.03 | - | - |
| told 4 s before | Swap | 7.97; 8 | x 7.73, other ad 7.8/7.87; 16 to 16.13 | 8; 8 | x 0; no return | x 8, other ad 8.0; 8.03 | x 0, other ad 8.0; 8.03 | x 0, other ad 7.63/7.67; 8 |

## seed

| Stream | Segment (s) | Position | Ahead (s) | Window (s) | Ad | Resume offset | Snap | Predicted | Result | Ad shown (s) | Longest still (s) | In place off |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n01 | 4 | 0.3 | 0 | 60 | list1 | absent | on | fail | fail | 0 | 42.13 to 42.23 | 8; 6.8 |
| n02 | 6 | 0 | 10 | 36 | list1 | equal | off | none | pass | 8 | 0.07 | 8; 8 |
| n03 | 2 | 0.7 | 40 | 24 | list2 | absent | off | fail | fail | 0 + 0 | 10.79 to 10.94 | 8 + 8; 16 |
| n04 | 6 | 0.3 | 40 | 24 | uri | equal | on | fail | fail | 0 | 32.85 | x 8; 4.2 |
| n05 | 4 | 0.7 | 0 | 36 | uri | equal | off | fail | fail | 5.2 | 0.05 | 8; 8 |
| n06 | 2 | 0 | 10 | 60 | uri | absent | on | pass | pass | 7.9 | 0.12 | 8; 8 |
| n07 | 6 | 0.7 | 0 | 60 | list2 | equal | on | fail | fail | 7.9 + 3.97 | 0.23 | x 8 + 8; 19.8 |
| n08 | 4 | 0.3 | 10 | 36 | list2 | absent | on | fail | fail | 0 + 0 | 42.23 | 8 + 8; 14.8 |
| n09 | 4 | 0 | 40 | 24 | list1 | equal | off | fail | fail | 0 | 31.85 | 8; 8 |
| n10 | 2 | 0.3 | 0 | 24 | list1 | equal | off | pass | pass | 8 | 0.08 | 8; 8 |
| n11 | 6 | 0 | 0 | 60 | list2 | absent | off | fail | fail | 8 + 8 | 2.85 to 3.06 | 8 + 8; 16 |
| n12 | 4 | 0.7 | 10 | 24 | list1 | absent | off | none | fail | 0 | 38.23 | 8; 8 |
| n13 | 2 | 0 | 40 | 36 | list2 | absent | off | fail | fail | 0 + 0 | 50.23 | 8 + 8; 16 |
| n14 | 4 | 0.7 | 40 | 60 | uri | equal | on | fail | fail | 6.63 | 31.41 to 31.58 | 8; 9.2 |

## faults_all

| Player | Decision takes 5 s | Decision takes 30 s | Decision fails | Decision is empty | Network gone 8 s at the start | Network gone 5 s in the ad | Network gone 15 s in the ad |
|---|---|---|---|---|---|---|---|
| AVPlayer, macOS 27.2.1, guided HLS | 8; 8; 0.13 | x 8; 8; 16.03 | 0; 0; 0.04 | 0; 0; 0.13 | 31.97; 32; 7.15 | 31.97; 32; 0.13 | 31.97; 32; 0.13 |
| Shaka Player 5.4.0, guided HLS | 7.97; 8.03; 0.12 | 0; 0; 0.05 | 0; 0; 0.05 | 0; 0; 0.06 | 31.97; 32.03; 4.27 to 5.27 | x 29 to 30.07; 32.03; 2.71 to 3.62 | x 28.67 to 29.83; 32.03; 13.67 to 14.01 |
| Media3 1.11.2, guided HLS | 7.73 to 7.9; 8; 0.13 to 0.27 | x 0; 0; 2.20 | x 0; 8; 4.90 | x 0; 8; 3.90 to 4.83 | 31.37; 32.1; 0.30 | 30.97 to 31.5; 32 to 32.13; 0.13 to 0.27 | 31.1 to 31.7; 32; 0.17 |
| hls.js 1.7.5, in place off, guided HLS | 8; 8; 0.08 | 0; 0; 0.05 | 0; 0; 0.05 | 0; 0; 0.06 | x 0; no return; 75.24 | x 25.97; no return; 49.03 to 49.15 | x 25.97; no return; 49.18 |
| hls.js 1.7.5, default, guided HLS | x 0; 71; 72.73 to 72.87 | 0; 0; 0.05 | 0; 0; 0.05 | x 0; 0; 54.79 to 54.91 | x 0; no return; 75.22 | x 0; no return; 75.04 to 75.23 | x 0; no return; 75.21 |
| hls.js 1.7.5, in place off, page restarts loading, guided HLS | - | - | - | - | 32; 32; 3.72 to 3.94 | 32; 32; 0.07 | 32; 32; 4.10 to 4.40 |
| Shaka Player 5.4.0, guided DASH | 7.97; 8.03; 0.12 | x 0; 0; 1.60 to 1.98 | 0; 0; 0.08 | - | 31.97; 32.03; 0.12 | x 3.93 to 4.63; 11.97; 2.89 to 3.11 | x 4.23; 11.97; 12.77 to 13.35 |
| dash.js pull request, guided DASH | 7.67; 8; 0.08 | x 0; 0; 68.22 to 68.89 | x 0; 0; 68.29 to 69.12 | - | x 22.2 to 22.4; no return; 48.34 | 31.57; 31.97; 0.15 | 31.57; 31.97; 0.16 |
| AVPlayer, macOS 27.2.1, stitched HLS | 8; 8; 0.04 | 0; 0; 0.04 | 0; 0; 0.04 | 0; 0; 0.04 | 32; 32; 7.16 | 32; 32; 2.15 | 32; 32; 12.19 |
| Shaka Player 5.4.0, stitched HLS | 8; 8; 0.05 | 0; 0; 0.05 | 0; 0; 0.06 | 0; 0; 0.07 | 32; 32; 4.30 to 5.35 | 31.13 to 32; 32; 1.24 to 1.35 | 31.13 to 32; 32; 11.30 |
| Media3 1.11.2, stitched HLS | 7.8 to 7.9; 8; 0.08 | 0; 0; 0.07 | 0; 0; 0.07 | 0; 0; 0.07 | x 0; no return; 75.21 | x 13.6; no return; 61.24 | x 13.73 to 13.87; no return; 61.25 |
| hls.js 1.7.5, default, stitched HLS | 8; 8; 0.05 | 0; 0; 0.05 | 0; 0; 0.09 | 0; 0; 0.09 | x 0; no return; 75.20 | x 13.97; no return; 61.11 to 61.21 | x 13.97; no return; 61.25 |
| hls.js 1.7.5, in place off, page restarts loading, stitched HLS | - | - | - | - | 32; 32; 3.65 to 3.90 | 32; 32; 1.10 to 1.83 | 31.97; 32; 10.83 to 11.92 |
| Media3 1.11.2, app prepares again, stitched HLS | - | - | - | - | x 21.5 to 21.63; 32; 4.20 | x 25.23 to 25.5; 32; 1.97 | x 13.67 to 13.83; 32; 12.30 |
| Shaka Player 5.4.0, stitched DASH | 8; 8; 0.06 | 0; 0; 0.06 | 0; 0; 0.06 | - | 32; 32; 0.06 | 32; 32; 0.06 | 31.17 to 32; 32; 5.14 to 5.55 |
| Media3 1.11.2, stitched DASH | 7.8 to 7.9; 8; 0.07 | 0; 0; 0.07 | 0; 0; 0.07 | - | 31.07 to 31.53; 32; 0.07 | 31.17 to 31.37; 32; 0.07 | x 13.47 to 13.67; no return; 55.32 |
| dash.js 5.3.0, stitched DASH | 8; 8; 0.05 | 0; 0; 0.06 | 0; 0; 0.06 | - | x 0; no return; 69.33 | x 22.67; no return; 48.21 | x 22.57 to 22.7; no return; 48.28 |

## hang

| Player | Version | 5 s, refused | 5 s, unanswered | 15 s, refused | 15 s, unanswered |
|---|---|---|---|---|---|
| AVPlayer, HLS | guided | 0.13 | 0.09 | 0.13 | 0.08 |
| AVPlayer, HLS | stitched | 2.15 | 1.14 | 12.19 | 11.18 |
| Media3, HLS | guided | 0.13 to 0.27 | 0.24 | 0.17 | - |
| Media3, HLS | stitched | x to end | 0.90 | x to end | - |
| hls.js, in place off, HLS | guided | x to end | 0.13 | x to end | 0.12 |
| hls.js, HLS | stitched | x to end | 0.65 to 0.80 | x to end | 10.79 |
| Shaka, HLS | guided | x 2.71 to 3.62 | 0.12 | x 13.67 to 14.01 | 4.53 to 4.65 |
| Shaka, HLS | stitched | 1.24 to 1.35 | 1.41 | 11.30 | 11.35 to 11.55 |
| Shaka, DASH | guided | x 2.89 to 3.11 | 0.13 | x 12.77 to 13.35 | x 4.89 to 8.79 |
| Shaka, DASH | stitched | 0.06 | 0.08 | 5.14 to 5.55 | 4.93 |
| dash.js pull request, DASH | guided | 0.15 | 0.08 | 0.16 | 0.07 |
| dash.js, DASH | stitched | x 48.21 | 0.07 | x 48.28 | 4.81 to 4.91 |
