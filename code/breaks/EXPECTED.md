# Expected outcomes, written before the full runs

Common to every stream: the program is live, the break starts at program time B (108 s, plus the position inside its segment), the
ad frames are counted one by one, and the longest still picture must stay at or under 1 s. "Back at" is the program time of the
first program frame after the ad, minus B. Tolerances: 0.5 s of ad per ordinary break and 1.5 s per changed break; 0.5 s for the return point, or
half a segment plus 0.3 s where the stream asks for snapping. Three runs per player and stream; a cell passes when all three do.

## Ordinary breaks (plan.py ordinary)

| Arm | Ad shown | Back at |
|---|---|---|
| Guided and stitched, one ad | 8 s | 8 s |
| Guided and stitched, two ads | 8 s + 8 s | 16 s |

## Changed breaks (plan.py changes)

| Change | Listed | Ad shown | Back at | Basis, HLS (rfc8216bis-22) | Basis, DASH (ISO/IEC 23009-1:2026) |
|---|---|---|---|---|---|
| end at 20 s of a 32 s ad | before the ad | first 20 s | 20 s | 4.4.5.1 lets a later tag add attributes; D.2 X-PLAYOUT-LIMIT (SHOULD end), X-RESUME-OFFSET | 5.16.2.2.4, update applied to the event table |
| end at 20 s of a 32 s ad | while it plays | first 20 s | 20 s | as above; the draft says nothing on an attribute that arrives while the ad plays | 5.16.2.2.4 item 2 and Note 1: applied to the running event |
| extend from 20 s to 28 s | while it plays | 28 s | 28 s | a limit already sent cannot change (4.4.5.1), so a second interstitial starts at 20 s | 5.16.2.2.4: a new @maxDuration applies to the running event |
| zero: called off | before the ad | none | 0 s | X-PLAYOUT-LIMIT=0 | Table 63: @maxDuration 0, the event is not executed |
| drop: tag or event removed | before the ad | none | 0 s | removal is allowed while no date of the range maps to a listed segment (6.2.1); no clause says what a player does with it | prohibited: an MPD update shall not remove an event whose interval is still ahead (5.10.2.4). The stream is not counted; this entry was corrected after the runs |
| swap ad_a for ad_b | before the ad | 8 s of ad_b, no ad_a | 8 s | the old tag is removed and a tag with a new ID takes its place; no clause says what a player does with the removed one | 5.16.2.2.4: a new uri applies while the event has not run; Table 63 advises against a new uri |

The stitched arm gets the same change in the playlist or MPD and has the same expected outcome. "drop" and the HLS form of "end while it
plays" rest on no explicit rule, so a miss there is reported as behavior and not as a deviation.

In the stitched DASH streams a Period is listed 4 s before it starts and the last one listed is open (ann=open). A change then never moves or
removes a Period whose start was published, which the standard allows only for a Period without a start time (5.3.2.1), and a Representation
with the same @id in the same Period keeps naming the same media (5.4.1).

## Faults (plan.py faults)

One ad, announced 10 s before the live edge reaches the break, 2 s segments, window 60 s, break on a segment boundary. In HLS the ad comes from an asset
list. A stitcher asks for the ad when the break is announced and has 10 s; a player asks when it chooses to.

| Fault | Expected, stitched | Expected, guided HLS | Expected, guided DASH |
|---|---|---|---|
| the decision takes 5 s | 8 s of ad, back at 8 s | 8 s of ad, back at 8 s | as HLS |
| the decision takes 30 s | the program runs on, no ad | the ad after a wait, or the program without it: D.5 lets a client wait up to a minute, and says that servers must answer in time to avoid disruption. A still picture over 1 s is a miss either way | the program runs on: execution fails if the ad MPD is not there at the break, and "a failed execution results in smooth continued playback" (5.16.2.2.6) |
| the decision server answers 500 | the program runs on | the program runs on: the client SHOULD cancel with a resume offset of 0 (D.5) | the program runs on (5.16.2.2.5, 5.16.2.2.6) |
| the decision is an empty list | the program runs on | the program runs on: resume offset 0 (D.5) | no counterpart |
| network gone for 8 s, from 2 s after the edge reaches the break | see below | see below | see below |
| network gone for 5 s, from 16 s after | see below | see below | see below |
| network gone for 15 s, from 16 s after | see below | see below | see below |

While the network is gone every request of the session, playlists included, has its connection closed without an answer. The ad lasts 32 s. No
clause says how a player comes through this, so a miss is behavior and not a deviation. A run passes when the ad is shown to within 1.5 s, the program is
back at 32 s to within 1.5 s, and no picture stands still for longer than the network was gone plus 1 s. The longest still picture is reported for
every stream, because the two arms differ in what they can hold: an ad file can be fetched ahead of time, and a live stitched ad only up to the live edge.
hls.js stops loading after a fatal network error and leaves the next step to the page. The page here does nothing, so the network streams also run with
in place off and a page that calls startLoad() 1 s after the error (player hlsjs:rec, data/runs/brk5-recover.plan.json). That configuration was added after
the first network runs, with the same expected outcome.
Media3 also leaves the next step to the app, so its stitched HLS network streams run a second time in an app that calls prepare() 1 s after the
error (player media3:again, added after the main runs with the same expected outcome).
These streams are counted apart from the 21 HLS and 17 DASH streams.

Media3 asks for stitched DASH segments before they are available, so its stitched DASH streams were all repeated against a server that answers 404
until then (avail=strict, streams named strict-*, data/runs/brk7-media3). The tables use the repeated runs.

## Players that need a note

The dash.js pull request #4868 reads only the draft's @url, so its streams carry @url in place of @uri. Media3 runs guided HLS through
HlsInterstitialsAdsLoader. Media3 1.12.0-rc02 parses Alternative MPD events into `Period.alternativeMpdEvents`, and its DashMediaSource does not
read that field, so its guided DASH streams are expected to play the program through with no ad; one run each records this. In Media3 a frame
counts when it is read back from the video surface (TextureView) on a display frame. No player gets an allowance of its own.

## The rule for hls.js

`live_break_rule` in plan.py gives the prediction per stream for hls.js 1.7.5 with default settings. It was fitted on the twelve ordinary streams
o01 to o12: it agrees with eleven and makes no prediction for o11. The test is a new pairwise plan, seed 101, of fourteen streams that are not in
the first plan, three runs each. It predicts 10 to fail and 2 to pass, and makes no prediction for 2. The predictions were fixed before the runs
and are listed in data/runs/brk4-seed101.plan.json. A second statement is tested on the same runs: an ad that hls.js plays in a media source of
its own is shown whole, and the program returns where it should.

## Additional browser runs (plan.py more), planned after the main runs

Browser players only, three runs each, scored by the same rules and with the same expected outcomes as the streams they repeat.

- `at6-*`: the six changes on 6 s segments, with the break 1.8 s inside a segment.
- `*-late`: a change told before the break, listed 4 s before the live edge reaches it and not 18 s.
- `hang-mid-*`: the two losses in mid-ad, with every request left unanswered until the network is back. In `drop-mid-*` the connection is closed at once.
- `n01` to `n14`: the second plan for hls.js with in place off. The second statement above, that an ad in its own media source is shown whole and the program returns where it should, is tested here.

The first DASH stitcher that the paper describes is in data/runs/brk1-diag. It listed the Periods of a break early and revised them, and Shaka and dash.js failed on them in one to three runs each. The reported server never revises a Period that has a start time.

## Stitched DASH on the dash.js pull request, planned after the main runs

data/runs/brk8-dashpr: every stitched DASH stream (ordinary, changed, faults, unanswered requests) on the build of dash.js pull request #4868, three runs each,
because the guided DASH streams of dash.js run on that build and the stitched ones on 5.3.0. Expected outcomes are those of the streams they repeat.
All 26 streams get the verdict of 5.3.0.

## Longer recordings, made after the main runs

data/runs/brk9-long (hls.js 1.7.5, default settings, 12 runs of six streams) and data/runs/brk10-long (dash.js pull request #4868, one run each of eight streams)
record 170 s, to show how long a freeze lasts. They are not scored and change no verdict. One of the six hls.js streams is the cut during the ad with a 24 s window;
the others repeat streams of the paper.
