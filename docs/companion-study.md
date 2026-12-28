# Companion study: single attributes of guided ad breaks

A study of single attributes and error paths of HLS Interstitials and DASH Alternative MPD events, on demand and live, in the players that "A Hidden Cost of Server-Guided Ad Insertion in Live Video Streaming" compares. It has its own streams, tables and reference numbers. The paper draws on it in Sections 5 and 7, and the supplement summarizes it. Appendix A lists the test cases, Appendix B is the full conformance matrix, and Appendix C holds the list of faults (Table C1), the release history and the event counts.

`python3 code/analysis/companion_tables.py` fills the tables from `data/results`.

## 1. Method

![Figure 1. The harness. Every run leaves three records, and the checks compare them.](figures/harness.png)

### 1.1 Media and sources

All runs use generated media: a 120-second primary in dark grey and three ads (A, red, 8 s; B, blue, 8 s; Long, green, 32 s), each with its name and media time burnt in, packaged as CMAF with 2-second segments (H.264 640x360 at 30 fps, AAC 48 kHz stereo). The same files serve both protocols. The color of the picture tells which program is on screen, and the burnt-in time makes every frame different, so a picture that repeats is a picture that stands still. Neither relies on the player's own reporting.

For DASH, DASH-IF Livesim2 [34] (commit 66d9730) serves the primary as a live stream with Alternative MPD replace events every full UTC minute (16-second breaks), an ad decision endpoint that returns a List MPD of two 8-second ads, and callback events at each ad's start, quartiles and end, recorded per session. During a break the primary itself carries a black countdown slate. Static MPDs with one event each cover the attributes that Livesim2 does not set.

For HLS I wrote a generator. It serves VOD primaries over the same segments and live primaries over Livesim2's live segments, with breaks every full UTC minute and a playlist window of 15 segments, 30 s. A tag stays in the live playlist until its whole range has left the window, as the draft requires (6.2.1). The generator logs every request with its query parameters and its session and range headers.

Because one author wrote these streams, two independent sources check them. Eyevinn's open-source ad proxy [35], in front of an ffmpeg live origin with muxed audio, inserts one 10-second ad every 30 seconds. Apple's public interstitial sample [36] runs directly and through a local mirror that rewrites its playlists, so that every playlist and asset-list request reaches the server log.

### 1.2 Test cases

The main plan has 47 cases. Three are primaries without an ad, and each of the others adds one to three interstitials or events that isolate one attribute, one navigation step or one error path. Thirteen more cases vary the break position, the playlist window and the lead of the tag, change one detail of a main case, or use the independent sources. Appendix A lists all 60. Controls accompany the cases that need one: a START-DATE inside a segment with and without X-SNAP, a seek back with and without CUE=ONCE or executeOnce, a seek across a break with and without X-RESTRICT="SKIP,JUMP" or noJump, and each primary without any ad. The draft places X-RESTRICT at the player's user interface. My seeks come from a script, so those two rows test the guard inside the player library and carry no verdict.

### 1.3 Players and harness

I chose the open-source players that a web or Android service can ship today, and Safari because Apple originated HLS Interstitials. The results use the releases that were current on 24 December 2026: hls.js 1.7.5 [37], Shaka Player 5.4.0 [38], dash.js 5.3.0 [39], Media3 1.11.1 [40] and Safari 27.3. Shaka 5.4.0 was one day old, so 5.3.9 has a column of its own in Appendix B. Video.js [41] is tested as 8.24.1 and as the rewritten 10.10.0. For DASH I also built the open dash.js pull request for Alternative MPD events (#4868, head 1ef1b905). Each player runs in its default configuration, with interstitial support enabled where it is an option. hls.js runs a second time with interstitialAppendInPlace set to false. By default that option is true, and hls.js then appends an ad to the primary's own buffer when it can; with false it always plays ads in a separate media source. Shaka plays ads in a video element of their own when the page hands it an ad container, as its documentation asks, and in the content's element when the page doesn't. My page hands it one.

The web players run in headless Chromium on Linux, driven by Playwright [42]: version 158 for the matrix runs of hls.js and dash.js, version 159 for Shaka and for the experiments of Section 2.3. Each run loads one player on one stream for a fixed time (30 to 120 seconds) and applies scripted seeks where the case needs them. The harness records every network request and the player's events (Figure 1). About every half second it also takes the playhead and a screenshot of the player, from which it stores the color and a fingerprint of the whole picture. Over the runs behind Appendix B the gap between samples has a median of 0.55 s, a 99th percentile of 0.64 s and a maximum of 1.17 s. Two equal fingerprints in a row are one frame seen twice, and a run of them that lasts more than 2 s counts as a frozen picture. Every element plays muted, and no check reads the sound. Each pair of case and player runs three times.

Two players run outside Chromium, on macOS 27.2.1 and 27.3. Media3 runs in a small Android app (code/media3probe) on an Android 16 (API 36) emulator, with HLS Interstitials through Media3's HlsInterstitialsAdsLoader. Safari plays each stream in an HTML video element, driven through safaridriver. Media3 exposes no buffered range to the harness, so the time an ad is loaded is compared with the primary segments requested by then. The Media3 runs store the color of the picture and no fingerprint. A still picture there is read from the player's reported position, by date in a live stream. The Eyevinn source shows plain colors, so its still pictures are read from the position as well. Applied to the hls.js runs, a rule on the reported position finds every live freeze and misses two of six post-roll freezes. For hls.js and Shaka, Apple's sample runs in headless Chromium 156 on macOS.

### 1.4 Checks and verdicts

Each check states one behavior and the observation that decides it. The evaluator (code/analysis/evaluate.py) holds the full list. The tables name the clause and how strongly it speaks: the requirement word where there is one, "defined" where the text or a table fixes the outcome without a requirement word, "implied" where it follows from another sentence, and "expected" where the standard describes what a client is expected to do. I assigned these labels by reading each clause, and the package lists the clause for every row. Where no clause settles a behavior, the row says so and its cells read yes or no. DASH checks cite the published ISO/IEC 23009-1:2026. A dash means that the behavior could not be observed, usually because an earlier step failed or the player never asked for the ad. An ad that never played has no return point, for example, so its failure is counted once.

The picture gives the moment of each transition. The position at that moment is the one the player reports: the playhead at the last sample before the first ad frame and, extrapolated, at the first sample after the last one, with a tolerance of 0.75 seconds. For X-SNAP the two samples around the transition are averaged and the tolerance is 0.3 seconds, half a sampling interval. The harness doesn't read the time burnt into the frames, so a playhead that disagreed with the frame on screen would go unnoticed. The length of an ad has a sampled transition at both ends, so its tolerance is 1 second. A behavior counts as conforming, or as deviating, only when all runs agree.

Table 1 says what the matrix covers. I listed the client requirements of both texts and marked each as tested, tested in part or not tested; the list with reasons is in the package (data/results/coverage.csv). The counts are of behaviors as I grouped them, and another reader could split them differently. Four untested requirements carry MUST or shall: ignoring an interstitial scheduled inside another, X-RESTRICT=SKIP, clip set to false, and noJump set to 2.

Table 1. Client requirements and their coverage.

<!-- table:coverage -->
| Specification | Requirements listed | Tested | Tested in part | Not tested |
|---|---|---|---|---|
| HLS draft, Appendix D and 4.4.5.1 | 39 | 15 | 13 | 11 |
| DASH sixth edition, 5.16 and related clauses | 29 | 11 | 8 | 10 |
<!-- /table -->

### 1.5 How far the checks can be trusted

Of the 407 scored cells in Appendix B, 406 are unanimous over their runs. Two full rounds on 21 December, on hls.js 1.7.5, Shaka 5.3.9 and the dash.js builds, give the same verdict in 431 of 438 shared cells. The other seven are hls.js cells that a screenshot decides, and the first round took none. Three identical runs show that a verdict repeats under these conditions. They do not estimate how often it would occur in the field. The 438 cells include checks that have no row in Appendix B.

I also tested the checks themselves, by putting known faults into stored runs that pass: a return point moved by 8 s, a picture that freezes 3 s into the ad, an ad replaced by the primary, an ad that loses its last 3 s, two ads swapped, a session identifier removed. The checks caught 249 of 252 altered runs. In the three misses the altered 3 s were already a still picture: the dash.js pull request holds the last ad frame until the run ends. The faults I put in are large, and smaller ones pass. A return point off by half a second, a freeze under two seconds and an ad that loses less than a second at either end all lie inside the tolerances, and so would an ad shown with the program's sound. This test shows whether a check notices a fault. It does not show whether a check fails correct behavior.

## 2. Results

### 2.1 Overview

Table 2 condenses the matrix; Appendix B has every row. The rows are test cases with no weights, so the counts describe where players deviate and do not rank them. Every player that implements a mechanism plays its basic on-demand case. hls.js, Shaka and Media3 play single assets and asset lists, keep the order of a list, honor X-RESUME-OFFSET of 0 and 10 seconds, stop at X-PLAYOUT-LIMIT, start an interstitial inside a segment, play CUE=PRE first and CUE=ONCE once, skip a failing list item, carry on past an empty list, and wait to fetch an ad until the primary is buffered to the break. They play a 1280x720 ad in a 640x360 primary and a silent ad in a primary with audio.

Most of what the matrix tests is advisory. In Appendix D, one MUST binds a playing client in my cases: an interstitial without a playout limit ends at the end of its assets. The on-demand cases all meet it. The draft's other client MUSTs concern X-RESTRICT, which it places at the user interface, and interstitials inside interstitials, which I did not test. Of the 25 DASH rows, 2 cite a shall. The failures in Table 2 are departures from SHOULDs and from outcomes that the text defines, and Table 2 gives the split.

Table 2. Failing rows by class of behavior, of the rows that carry a verdict (n.o., not observed).

<!-- table:class -->
| Spec. | Behavior | hls.js 1.7.5 | hls.js, in place off | Shaka 5.4.0 | Media3 1.11.1 |
|---|---|---|---|---|---|
| HLS | On-demand playback | 3 of 16 | 2 of 16 | 1 of 16 | 0 of 16 |
| HLS | Return to the primary | 0 of 6 (1 n.o.) | 0 of 6 | 0 of 6 | 0 of 6 |
| HLS | Seeks and state | 0 of 3 | 0 of 3 | 2 of 3 | 0 of 3 |
| HLS | Failed or empty ads | 0 of 4 (2 n.o.) | 0 of 4 | 0 of 4 | 2 of 4 |
| HLS | Session identifiers, preload | 2 of 4 | 2 of 4 | 2 of 4 | 4 of 4 |
| HLS | Live breaks | 4 of 8 (1 n.o.) | 0 of 8 | 0 of 8 | 1 of 8 (2 n.o.) |
| HLS | All rows with a verdict | 9 of 41 (4 n.o.) | 4 of 41 | 5 of 41 | 7 of 41 (2 n.o.) |
| HLS | The failing rows by requirement | 5 SHOULD, 3 defined, 1 implied | 2 SHOULD, 2 defined | 4 SHOULD, 1 defined | 6 SHOULD, 1 implied |
| DASH | Execution | - | - | 0 of 4 | - |
| DASH | Resolution, callbacks | - | - | 2 of 5 | - |
| DASH | Late entry | - | - | 0 of 4 | - |
| DASH | Ad length, return point | - | - | 4 of 7 | - |
| DASH | Seeks and state | - | - | 0 of 5 | - |
| DASH | All rows with a verdict | - | - | 6 of 25 | - |
| DASH | The failing rows by requirement | - | - | 1 shall, 4 defined, 1 expected | - |
<!-- /table -->

### 2.2 Reported and shown

Table 3 sets the players' own events beside the picture. In an ordinary on-demand break they agree: one start, one completion, about 8 s of ad on screen for an 8 s ad, in every run and for all three players. In the other rows they part, or the picture itself goes wrong. Table C2 has the rest.

Table 3. Ad events and picture per run (three runs each, range where runs differ). The first five numbers count the player's start, impression, playing, completion and error events. "Full" counts ads shown to their end; an ad still playing when a run stops is not among them. "Ad" is the time with a moving ad picture, and "Still" the time in which the picture stood still for more than 2 s or was missing. hls.js and Media3 have no separate impression or playing event for these ads. A live run lasts 90 s and spans two breaks, and the end of the run cuts the second, so a faultless live row shows two starts, one completion and more than 8 s of ad. The CUE=PRE stream should show one start and one ad.

<!-- table:events -->
| Case | Player | Start | Impr. | Play | End | Err. | Full | Ad (s) | Still (s) |
|---|---|---|---|---|---|---|---|---|---|
| On demand, one 8 s ad | hls.js | 1 | - | - | 1 | 0 | 1 | 7.7 to 8.3 | 0.0 |
| Live, one 8 s ad a minute | hls.js | 2 | - | - | 1 | 4 | 0 | 0.0 | 36.5 to 38.6 |
| Live, one 8 s ad a minute | hls.js, in place off | 2 | - | - | 1 | 0 | 1 | 10.4 to 11.4 | 0.0 |
| Live, one 8 s ad a minute | Shaka | 2 | 2 | 2 | 1 | 0 | 1 | 10.8 to 11.3 | 0.0 |
| Live, one 8 s ad a minute | Media3 | 2 | - | - | 1 | 0 | 1 | 11.0 to 11.7 | 0.0 |
| Live, joined 12 s into the minute, two 8 s ads | hls.js | 2 | - | - | 2 | 0 | 1 | 9.9 to 10.2 | 49.4 to 49.7 |
| Post-roll, one 8 s ad | hls.js | 1 | - | - | 0 | 0 | 0 | 0.0 | 16.9 to 18.5 |
| Ad address returns 404 | hls.js, in place off | 1 | - | - | 0 | 1 | 0 | 0.0 | 0.0 |
| Ad address returns 404 | Shaka | 1 | 1 | 0 | 0 | 1 | 0 | 0.0 | 0.0 |
| Ad address returns 404 | Media3 | 0 | - | - | 0 | 1 | 0 | 0.0 | 0.0 |
| Seek into the replaced range | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 3.8 to 4.3 | 0.0 |
| Seek into the replaced range | Media3 | 2 | - | - | 1 | 0 | 1 | 8.1 | 0.0 |
| DASH ad decision returns 404 | Shaka | 2 | 2 | 0 | 0 | 2 | 0 | 0.0 | 0.0 |
| DASH, maxDuration 12 s on a 32 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 8.1 | 0.0 |
| DASH, returnOffset 4 s, one 8 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 3.8 to 4.3 | 0.0 |
| Live, CUE=PRE each minute, one 8 s ad | hls.js | 1 | - | - | 1 | 2 | 1 | 8.2 to 8.6 | 54.3 to 56.3 |
| Live, CUE=PRE each minute, one 8 s ad | Media3 | 2 to 3 | - | - | 2 to 3 | 0 | 2 to 3 | 16.7 to 24.8 | 0.0 to 9.5 |
<!-- /table -->

![Figure 2. One live break with one 8 s ad in four players, first of three runs each. Markers show the players' events, bars what was on screen. The break starts on a segment boundary, and its tag was in the playlist before the segment it points to.](figures/timeline.png)

On my live stream, hls.js 1.7.5 in its default configuration shows none of the ads that start on a segment boundary. It dispatches interstitial-started and asset-started, the picture freezes on the last frame of content, and the ended events follow 31.6 to 32.7 s later for one 8 s ad (Figure 2) and 39.5 to 39.7 s later for a list of two, of which it announces and requests only the first. Playback then jumps to the live edge, so the viewer also loses about 33 s of program with one ad and 41 s with two. The ad events describe a normal, if long, ad. The error channel says no more. hls.js raises a non-fatal bufferStalledError and a bufferSeekOverHole in the 13 ms before each start event, and nothing between that event and the end event. The two errors say that the program's buffer ran out just short of the break. The patched copy that shows the ad (Section 2.3) raises them as well.

Shaka dispatches ad-impression and ad-started before the ad has loaded. When the ad address returns 404, or its segment fails, or the DASH ad decision fails, the application receives both events for an ad that never appears. ad-playing does not fire in those cases, and Shaka's documentation gives that event, not ad-started, as the proof that an ad renders. With append in place turned off, hls.js does the same for the 404 ad, and reports the error 6 to 42 ms later. Media3 announces an ad twice when a seek leads into it.

When an ad does appear, the start event is accurate to the resolution of the harness: the first ad frame follows it by a median of 0.47 s in hls.js, 0.21 s in Shaka and 0.26 s in Media3, and by at most 0.91 s. The wrong reports concern ads that were absent or cut short. I saw no ad that was reported on time and shown late.

### 2.3 Which live ads hls.js loses, and why

Section 4.3 of the paper gives the full rule for live breaks, which also covers snapping and breaks whose end is off a boundary. This section holds the experiments that isolate its first part, the offset lost between two decisions.

One option explains most of the hls.js failures. With interstitialAppendInPlace set to false, hls.js plays the scheduled live ads, returns after a live join, plays an interstitial without a resume offset, and resumes after a failed asset or list. The option is on by default, and hls.js then appends an ad to the primary's own buffer when the ad's START-DATE and return point both lie on segment boundaries. Its test for START-DATE rounds to the nearer boundary and accepts any time less than 0.1 s after it. A START-DATE before the boundary passes too, however far away, so every break in the second half of a segment counts as aligned. Appendix C.1 has the details of the test.

![Figure 3. (a) Share of each ad shown by hls.js 1.7.5 against the position of the break in its segment; the shaded positions count as aligned. Each point is one ad that began after the first 3 s of its run and had finished when the run stopped. A late tag is listed only once the playlist covers the break; the proxy adds its tags in this way too. (b) How long hls.js reports a lost 8 s ad, and how long the picture stands still, against the length of the playlist window.](figures/position_window.png)

That rule predicts which ads fail, and I tested the prediction (Figure 3a). I moved START-DATE in my live stream to 0.5 s into a 2-second segment, and hls.js played the ad in full in three of three runs. At 1.5 s it showed no ad frame in three of three runs. It reported the ad ended 0.3 to 0.5 s after it had started and froze for more than a minute.

Breaks in the second half of a segment fail outside my generator as well, in a different way. The Eyevinn proxy counts its breaks from the moment it starts, so the start time fixes where they fall in a segment. With breaks 0.6 s into a segment hls.js showed every ad for about 10 s. With breaks 1.4 s into a segment it cut 11 of 12 ads to between 6.3 and 6.8 s and the other to 8.4 s, and still reported each one complete. It also dispatched a non-fatal asset error (bufferAppendNoProgress) for 11 of the 12, and for none at 0.6 s. Shaka showed each ad in full at both positions, apart from those already under way when a run joined.

The cause of the lost ads is a decision taken twice. When the tag is announced ahead of its segment, hls.js creates the ad's player while START-DATE still lies beyond the end of the live playlist. At that point its alignment test compares START-DATE with the wrong segment and finds the break unaligned, so the ad's player gets no time offset. When the playlist reaches START-DATE, the same test finds the break aligned, and hls.js appends the ad to the primary's buffer. Without the offset, the media lands at its own time of 0 to 8 s, and the playhead waits at START-DATE, where nothing is buffered.

I logged these steps in a copy of hls.js 1.7.5 that changes no behavior (code/harness/patch_hlsjs.py). In a run with the break on a boundary, the ad's player was made 14 s before the break, at a moment when the playlist ended 8 s short of it, with the answer "separate" and no offset. At the break the ad was attached "in place" with an offset of 0, where it needed 50 s. All three runs logged the same steps.

Two more copies each change one thing. The first keeps the first decision, so the ad plays in a media source of its own. In nine of nine runs its first break plays in full with no freeze. The second gives the ad's player its time offset from the start and leaves both decisions alone. The ads then appear in full at the right moment in six of six runs with the break on a boundary, and after the last ad the picture stands still for about 24 s. So the missing offset is why the ad is not shown. The change of plan does harm of its own after the ad, which the offset does not cure.

The account makes a prediction that could have failed: an ad whose tag arrives together with its segment should not be lost this way, because the first decision already sees the right segment. I changed the generator to list the tag only once the playlist covers START-DATE. The log then shows one decision, "in place", with the right offset, and the ad appears. It is not whole. In five of six runs with a single ad the screen showed 6 s of its 8 s, and hls.js reported it complete. The Eyevinn proxy adds its tags in this way, which is why the ads behind it are cut and not lost. With its breaks moved onto a segment boundary, hls.js showed six of eight ads for 7.6 to 8.1 s of their 10 s and reported all eight complete. With append in place off, all nine ads played in full. What decides how much of a late ad is cut is open.

For a break on a segment boundary the freeze ends about 2 s after the interstitial's tag leaves the playlist, so its length is a property of the stream. With a window of 20 s hls.js reported the lost ad for 21.8 s, with 30 s for 31.8 s and with 44 s for 45.8 s (Figure 3b). In this generator a longer window makes a longer freeze.

Four more faults of hls.js end in a still picture: a join inside a live break, a post-roll, a live stream with CUE=PRE tags, and an on-demand ad that replaces content. They have other causes, and Appendix C.1 describes them.

### 2.4 Ads cut short, ads added and content skipped

Shaka's and Media3's faults are quieter. The picture keeps moving through most of them, so a viewer who doesn't know the plan sees nothing wrong.

Shaka cuts a DASH ad to the length of the content it replaces. When maxDuration allows 12 s of a 32 s ad and the event's own duration says 8 s, Shaka plays 8 s and resumes at 28 s, where the standard gives 12 s and 32 s. When returnOffset is 4 s, Shaka returns at the right point, 24 s, but shows only 4 s of the 8 s ad. In Table 57 returnOffset moves the return point and leaves the ad's length alone. Both cuts come from one place in the source, which sets the ad player's playRangeEnd to the length of the replaced interval. Shaka 5.2.12 played both ads to their proper length, though it too returned at 28 s after the 12 s ad. Shaka also executes an event whose maxDuration is 0, which the standard says is not executed; its parser tests the attribute for truth, and 0 counts as absent.

On HLS, a seek into the range that an interstitial replaces makes Shaka start the ad 4 s in, show its second half and report it complete. D.5 says that the client begins the interstitial from its start, as hls.js and Media3 do.

Media3 adds ads. In a live stream with a CUE=PRE tag every minute, two such tags fall due in each run after the pre-roll. Over three runs Media3 played five of the six as mid-rolls, and at the sixth the primary froze for the last 10 s of the run. Section 4.4.5.1 of the draft defines PRE as before primary playback begins, which leaves no trigger point for a later tag.

Media3 also skips content when an ad fails. After a 404 on the asset it cancels the interstitial and continues 8 s later in the primary, and after a 404 on the list 16 s later, which is the content the ads would have replaced. D.5 asks it to resume with an offset of 0. Shaka, and hls.js with append in place off, lose nothing.

Appendix C has the remaining deviations, on late entry, seeks, requests and identifiers, and lists all the faults with their causes (Table C1). Appendix C.8 compares earlier releases.

### 2.5 Players that fall back

dash.js 5.3.0 and Video.js 8.24.1 implement neither mechanism, and Media3 implements no Alternative MPD events. In these cases all three keep playing the primary through every scheduled break without extra requests or stalls, which is the fallback that HLS D.1 asks for.

Safari 27.3 on macOS belongs in the same group when it plays the stream in an HTML video element. In 99 runs (31 HLS cases and both forms of Apple's sample, three runs each) it played the primary to the end of the run without a stall and no ad appeared, not even from Apple's own sample. Safari did parse the tags: the video element delivered each date range's attributes as metadata cues, from which a page could schedule the ads itself. Apple's AVFoundation interface for native apps, which does schedule interstitials, is outside this test. Appendix C.6 covers Safari's requests, Video.js 10 and the unreleased dash.js build.

## 3. How much a player's own reports can carry

### 3.1 Judging a run without the screen

A conformance test needs something to decide whether a run passed, and a player's events are the easiest thing to read. I used the stored runs to ask what a test would conclude if it had only those. I took the cases in which the specification settles which ads appear and for how long: 42 cases, 125 pairs of case and configuration with three runs each. They cover on-demand and live breaks, seeks, broken ads and, for Shaka, DASH. I left out the cases that no clause settles, and the live DASH join, where the ads due depend on the moment of joining. Each of the 375 runs is judged twice (code/analysis/event_oracle.py). The screen passes a run when it showed as many ads as were due, each for the time due within a second, and no picture stood still or was missing for more than 2 s. A live run that spans further breaks may show more ads. This test counts the ads and does not identify them, so I checked that separately in the 312 runs that pass. The right ads came in the right order in all 306 where the stream fixes the order. In the other six, live DASH, the stream leaves the order open, and the two ads alternate (code/analysis/creative_order.py). The other tests see no picture:

- *Requests* passes a run when every video segment due of each requested ad was fetched. My HLS generator keeps such a log, so this test judges 102 pairs.
- *Events* passes a run when the player announced at least one ad and reported every announced ad complete, or, where no ad is due, when it reported none complete.
- The remaining tests add a condition to the events: that the requests pass too, that the player reported no error, that each completion follows its start by the time due, or that as many ads were completed as were due.

Where no ad is due, the first test asks that no ad was fetched and the second that none was reported complete. An ad announced too late to finish before the run stops is not judged. Table 4 counts where each test disagrees with the screen.

Table 4. Tests without a picture against the screen, in pairs of case and configuration. A missed pair fails on screen and passes the test in all three runs. The three columns after it give the missed pairs of those that fail for each player, with hls.js in both configurations. A false alarm passes on screen and fails the test.

<!-- table:oracle -->
| What the test reads | Pairs judged | Fail on screen | Missed | hls.js | Shaka | Media3 | False alarms |
|---|---|---|---|---|---|---|---|
| Segment requests at the server | 102 | 16 | 10 | 8 of 14 | 1 of 1 | 1 of 1 | 0 |
| Start and completion events | 125 | 21 | 15 | 11 of 16 | 3 of 4 | 1 of 1 | 3 |
| Events and requests | 102 | 16 | 6 | 4 of 14 | 1 of 1 | 1 of 1 | 3 |
| Events, no error between start and end | 125 | 21 | 13 | 9 of 16 | 3 of 4 | 1 of 1 | 6 |
| Events, no error in the whole recording | 125 | 21 | 5 | 1 of 16 | 3 of 4 | 1 of 1 | 11 |
| Events, completion on time | 125 | 21 | 7 | 6 of 16 | 0 of 4 | 1 of 1 | 3 |
| Events, on time and as many as due | 125 | 21 | 6 | 6 of 16 | 0 of 4 | 0 of 1 | 3 |
| The same, no error in the whole recording | 125 | 21 | 0 | 0 of 16 | 0 of 4 | 0 of 1 | 11 |
<!-- /table -->

Twenty-one of the 125 pairs fail on the screen, 16 with hls.js, four with Shaka and one with Media3. They go back to ten faults, six in hls.js, three in Shaka and one in Media3, and at least one case of eight of the ten gets past the events. The fractions describe my list of cases. They are no estimate of how often a test fails in the field.

The events pass 15 of the 21, for different reasons:

- In nine, the player reports an ad complete that was never shown or was cut short. Four are the live ads that hls.js loses, two are the ads it cuts behind the proxy, and three are Shaka's: the two DASH ads cut to the length of the content and the ad entered in the middle.
- In three, the ads due were shown and hls.js then left the picture standing, after a live join and at the later CUE=PRE tags.
- In two, no ad was due and none was reported, and hls.js stalled in front of a broken ad.
- In one, Media3 played pre-rolls in mid-stream and reported them correctly.

So the false reports come from two players. Media3 never reported complete an ad that it had not shown. Its events err the other way, with a second start for an ad that a seek leads into, and those are two of the three false alarms. The third is Shaka's start event for a list item that never loads.

The request log does no better. It passes ten of the 16 failing pairs it can judge, among them the post-rolls, whose media arrived and then stood still on its first frame, and Shaka's half ad, whose skipped half was fetched as well. Requiring both the log and the events still passes six.

What helps most is knowing the plan. A test that knows how many ads are due and how long each should run catches every failure of Shaka and Media3 and still passes six pairs of hls.js. In four of them the ads are as planned and the program stands still. In the two proxy streams each completion arrives on time for an ad that lost up to 3.7 of its 10 s. An application in production has less to go on, because it doesn't know what the player ought to have done.

Errors are a weaker witness than they look. Between the start and the end of the live ads lost on a segment boundary hls.js raises no error at all, and none of the ads that Shaka cuts comes with one. Added to the plan, a rule that rejects a run for any error in the whole recording misses nothing here. It also rejects 11 pairs that the screen passes, nine of them runs in which the player reports a broken ad, as it should, and carries on. Only a tester who had seen the picture would know that this combination is the one that works.

Position lies outside this comparison. The two cases in which a failed ad costs the Media3 viewer 8 or 16 s of the program pass on screen, and the events pass them too. In the other 112 pairs from the main plan the screen verdict here agrees with the picture checks behind Appendix B.

### 3.2 Counting ads

An application that bills for ads asks a narrower question, about each ad instead of each run. Every ad that a player announces in the HLS cases is one instance, from its start event to its end. There are 606, of which Table 5 shows 503; the others belong to the runs with a shifted break or a late tag and to the proxy runs without a column. I apply rules that use only what an application on the page can read and compare each result with the screen (code/analysis/counting_rules.py). I call an ad seen when a moving frame of it was sampled, and complete when it was on screen for its length less one second. Ads that start in the last 1.5 s of a run are left out, and so are completions still open when the run stops. Table 5 gives the errors in both directions, because an overcount and an undercount would cancel in a total. The test cases seek out faults, so these numbers rank rules and say nothing about error rates in production.

Table 5. Counting rules against the screen: ads counted wrongly / ads missed. The first four columns are the generated HLS cases, the last two the Eyevinn proxy with breaks 1.4 s into a segment.

<!-- table:rules -->
| Count, and rule | hls.js | hls.js, in place off | Shaka | Media3 | Proxy, hls.js | Proxy, Shaka |
|---|---|---|---|---|---|---|
| *Ads that appeared* | *81* | *111* | *114* | *119* | *12* | *15* |
| Start event | 24 / 0 | 9 / 0 | 9 / 0 | 9 / 0 | 0 / 0 | 0 / 0 |
| Start event and position advances | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| *Ads shown in full* | *72* | *90* | *93* | *101* | *0* | *15* |
| Completion event | 15 / 0 | 6 / 0 | 9 / 0 | 3 / 0 | 12 / 0 | 0 / 0 |
| Completion at the ad's length | 0 / 3 | 0 / 0 | 0 / 0 | 0 / 0 | 12 / 0 | 0 / 0 |
| Completion without asset error | 15 / 0 | 6 / 0 | 9 / 0 | 3 / 0 | 1 / 0 | 0 / 0 |
| Completion with both conditions | 0 / 3 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 0 | 0 / 0 |
<!-- /table -->

This part is exploratory. I chose one rule after seeing these traces: count the ad when, after its start event, the playback position moves forward by half a second. It fits every column, as a rule fitted to them should, and it has had no test on other streams. The position read is that of the media element in front, because Shaka plays ads in an element of their own. Ads that never appeared moved it by 0.21 s at most, and ads that appeared by at least 1.1 s. For Media3 and the proxy the fit is weaker evidence, because there I also read the motion of the picture from the position. The start event alone overcounts in every player. In hls.js the extra ads are the lost live ads and the post-rolls that stop on their first frame, in Shaka the ads that failed to load, and in Media3 the double announcements after a seek.

A completion event says that the interstitial is over, and that is a different thing from an ad seen to its end. For hls.js, 15 completions belong to ads that the screen did not show in full: nine lost live ads, three ads joined in the middle, and three ads stopped by X-PLAYOUT-LIMIT. The last two kinds end early by design, and they account for every extra completion with append in place off and in Media3. Shaka's nine come from the same two kinds and from the seek into a break, where it starts the ad in the middle. Asking that the completion follow the start by the ad's own length, within a second, removes every false completion in the generated streams. It misses three ads that hls.js showed in full before freezing, because the late completion event of the freeze belongs to them.

The same rule accepts all 12 truncated ads behind the Eyevinn proxy. There the playhead advances over content while the ad is due, so both the clock and the position look right. An ad that never appeared at all could pass the impression rule in the same way. hls.js did raise an asset error on 11 of the 12, and a rule that also rejects a completion after an asset error is left with one. With append in place off, every rule is right on all 12. Behind the proxy with breaks on a boundary, where ads lose about 2 s of 10, even that rule accepts four of the six cut ads.

An ad that a player shows and never announces is outside this count, because the rules start from the announcement.

Moving the count to the server does not repair it. The first and the last segment of a lost live ad were requested, so a server that counts at those two points records a complete view.

## 4. What the specifications leave to the player

### 4.1 A loop and a contradiction in DASH

The standard describes execution by a model: a queue of events that is rebuilt after every change of the playhead. Two passages of it need a correction, on my reading of the published text.

The first concerns an event executed late with clip set. The standard calls the event's scheduled time PRT, the time at which it is actually executed PRTA, the duration for which the alternative presentation actually plays APDA, and the point where the main presentation resumes RT. In my case PRT is 20 s, the event is executed at 23 s and the ad may fill 8 s from PRT, so PRTA is 23 s and APDA is 5 s. Table 57 sets RT to PRT + APDA, which is 25 s. The viewer would then see 25 to 28 s of the program that the ad was meant to replace. The description of returnOffset in Table 62, the opening of 5.16.4 and Figure 9 of the standard all let the main timeline run on, which gives PRTA + APDA, 28 s. Shaka and the pull request both return at 28 s. I list the return point without a verdict, and I read Table 57 as the outlier.

The second problem is larger. When an alternative presentation ends, the model moves the playhead to the return point, resets the queue and looks for events to execute (5.16.2.2.5). The reset puts back every event that is still active unless its executeOnce is true, and the default is false (5.16.2.2.3). An event whose return point lies inside its own active interval is then executed again. Take the insert event at 20 s with an active interval up to 28 s. The ad ends, and the playhead moves to the return point, 20 s. The queue is emptied and refilled with every event for which PRT ≤ playhead ≤ end of interval, and 20 ≤ 20 ≤ 28 holds. The next step executes every queued event whose PRT has been reached, and the ad starts again. Table 6 does the same for my other streams. An insert event returns to where it started. The reset puts it back each time, so it never ends. Setting executeOnce avoids the loop and also prevents a replay that the viewer's own seek back should cause. No player I ran follows the model into the loop.

Table 6. The execution model read literally, against what the players do. Each event starts at 20 s with an active interval of 8 s.

| Event | Return point | Model, read literally | Shaka 5.4.0 | dash.js pull request |
|---|---|---|---|---|
| replace, 8 s ad | 28 s | once | once | once |
| replace, returnOffset 4 s | 24 s | again and again from 24 s | once | once |
| replace, executed at 23 s, clip | 25 s (Table 57) | alternates between 25 s and 23 s | once, returns at 28 s | once, returns at 28 s |
| replace, executed at 23 s, clip | 28 s (Table 62) | once | once, returns at 28 s | once, returns at 28 s |
| insert, 8 s ad | 20 s | again and again from 20 s | once, returns at 20 s | once, never returns |

### 4.2 Proposed clarifications

Players also disagree where I found no clause. A seek across an unrestricted interstitial plays it in Media3 and drops it in hls.js and Shaka. A join inside a live break shows the ad at once in hls.js and Media3, and about one second of the primary first in Shaka 5.3.9 and in one of six runs of 5.4.0. The three reactions to a failed segment are in Appendix C.3. Replay is a near miss: D.2 says that an interstitial whose resumption point lies before its start should not be played again "unless the user explicitly moves the playhead back", and CUE=ONCE exists to prevent a replay. Both fit a client that plays an interstitial again after a seek back, and neither asks for it. Media3 does not play it again, and hls.js and Shaka do. Table 7 proposes wording for these points. Some rows state a choice where the text makes none, such as the seek target after a forced ad, and the groups that own the texts may choose otherwise. The HLS draft is with the RFC Editor, so its rows may have to wait for a later revision.

Table 7. Proposed clarifications.

| Where | Observed in | Proposed text |
|---|---|---|
| HLS D.2 | seek across an unrestricted interstitial | Unless X-RESTRICT contains JUMP, a client MAY complete a seek from before an interstitial to beyond its resumption point without playing it. |
| HLS D.2 | replay after a seek back | A client MAY play an interstitial without CUE=ONCE again when playback reaches its start after the user has moved the playhead before it. |
| HLS D.2 | seek after a forced interstitial | After an interstitial forced by JUMP, the client SHOULD resume at the later of the position that the seek requested and the interstitial's resumption point. |
| HLS D.5 | ad segment that fails after the start | If an asset fails after its playback has begun, the client SHOULD retry the failed segment for as long as it has media of the asset to play. It SHOULD then end the asset, continue with the next one if any, and otherwise resume the primary. When X-RESUME-OFFSET is absent, the offset is the time for which the interstitial played. |
| DASH Table 57 | late replace event with clip | For a replace event without returnOffset, RT = PRTA + APDA for either value of clip. |
| DASH 5.16.2.2.3 | insert, returnOffset | When an alternative presentation ends, its event is marked as ended in the event table. An event marked as ended shall not be added to the queue. A seek by the user clears the mark, subject to executeOnce. |
| DASH 5.16.2.2.7 | noJump | For an event executed because of noJump, PRTA is set to PRT. The main presentation resumes at the later of RT and the position that the seek requested, after the last such event. |
| DASH 5.10.4.5 | last callback of a pod | A callback event whose presentation time equals the end of its Period is dispatched when that Period has been played to its end. |

## 5. Threats to validity of this study

- The harness samples color, picture and playhead about twice a second. It hears no sound and doesn't read the time burnt into the frames, so an ad with the wrong sound, or a playhead that disagrees with its picture by less than a tolerance, would pass.
- For Media3 and the Eyevinn source the motion of the picture is read from the player's own position. Those columns are weaker evidence about events against picture than the others.
- The fault that hides an ad without a resume offset depends on audio that ends 11 to 21 ms before the break in my media.
- The post-roll rows depend on the page: hls.js plays the post-roll when the video element has the autoplay attribute.
- I chose the cases, and many of them to provoke faults. Three runs that agree show that a verdict repeats under these conditions and nothing about its frequency elsewhere.
- Headless Chromium on Linux decodes H.264 in software and differs from television browsers. Media3 runs on an emulator with software decoding, and its results come from one release.
- Apart from the one hls.js option, each player runs in its default configuration. Another configuration may change a cell.
- My DASH ad MPDs carry MPD@mediaPresentationDuration, which the Single-Period Static profile (8.15) forbids, because Livesim2 cannot load them otherwise. A strict client could reject them (5.3.2.6.3), so the live DASH rows show what Shaka does with these ads and don't show that it validates them.
- The live start phase is fixed, and joins are tested at one phase per protocol.
- I wrote the test streams, the harness and the evaluator. No independent party has rerun them.

## References

1. R. Pantos. HTTP Live Streaming 2nd Edition. IETF Internet-Draft draft-pantos-hls-rfc8216bis-22, May 2026.
2. ISO/IEC 23009-1:2026, Information technology, Dynamic adaptive streaming over HTTP (DASH), Part 1: Media presentation description and segment formats, 6th edition, July 2026. Schema: MPEGGroup/DASHSchema, branch 6th-Ed. Earlier draft: ISO/IEC JTC 1/SC 29/WG 3 N01358 (MPEG w24421), 2nd Draft FDIS, August 2024.
3. SVTA2053-1: Ad Creative Signaling in DASH and HLS. Streaming Video Technology Alliance. svta.org/product/svta2053-1.
4. Support for HLS Interstitials in AWS Elemental MediaTailor. AWS for M&E Blog, 2025. aws.amazon.com/blogs/media/support-for-hls-interstitials-in-aws-elemental-mediatailor.
5. IAB Tech Lab, Media Rating Council. Digital Video Impression Measurement Guidelines, version 1.1, June 2018. Sections 4.2 and 4.4.
6. Media Rating Council. Server-Side Ad Insertion and OTT Guidance, final, August 2021.
7. A. Giladi, N. Levy, T. Griebel. Server-Guided Ad insertion in 6th edition of MPEG DASH. Mile-High Video 2026. doi:10.1145/3789239.3793274.
8. CTA-WAVE dash-hls, issue 32: Server Guided Ad Insertion Mechanisms. github.com/cta-wave/dash-hls/issues/32.
9. D. Hassoun. Enhancing & Standardizing Server Guided Ad Insertion (SGAI). SVTA University, July 2025. university.svta.org/wp-content/uploads/2025/07/Enhancing-Standardizing-Server-Guided-Ad-Insertion-SVTAU.pdf.
10. S. Pham, C. Krauss, D. Silhavy, S. Arbanowski. Personalized dynamic ad insertion with MPEG DASH. APMediaCast 2016. doi:10.1109/apmediacast.2016.7878162.
11. R. Seeliger, D. Silhavy, S. Arbanowski. Dynamic ad-insertion and content orchestration workflows through manifest manipulation in HLS and MPEG-DASH. IEEE CNS 2017. doi:10.1109/cns.2017.8228708.
12. D. Stohr, A. Frömmgen, A. Rizk, M. Zink, R. Steinmetz, W. Effelsberg. Where are the Sweet Spots? A Systematic Approach to Reproducible DASH Player Comparisons. ACM Multimedia 2017, 1113-1121. doi:10.1145/3123266.3123426.
13. B. Taraghi, A. Zabrovskiy, C. Timmerer, H. Hellwagner. CAdViSE: cloud-based adaptive video streaming evaluation framework for the automated testing of media players. ACM MMSys 2020, 349-352. doi:10.1145/3339825.3393581.
14. B. Zhang, T. Teixeira, Y. Reznik. Performance of Low-Latency HTTP-based Streaming Players. ACM MMSys 2021, 356-362. doi:10.1145/3458305.3478442.
15. F. Oliphant. Playback buffer behaviour of adaptive bitrate streaming across server-side ad-insertion boundaries. International Journal of Communication and Information Technology 7(3):57-61, 2026. doi:10.33545/2707661x.2026.v7.i3a.219.
16. S. Xu, E. Petajan, S. Sen, Z. M. Mao. What you see is what you get: measure ABR video streaming QoE via on-device screen recording. ACM NOSSDAV 2020, 60-66. doi:10.1145/3386290.3396938.
17. E. T. Barr, M. Harman, P. McMinn, M. Shahbaz, S. Yoo. The Oracle Problem in Software Testing: A Survey. IEEE Transactions on Software Engineering 41(5):507-525, 2015. doi:10.1109/TSE.2014.2372785.
18. S. Castro. The relationship between conformance testing of and interoperability between OSI systems. Computer Standards & Interfaces 12(1):3-11, 1991. doi:10.1016/0920-5489(91)90046-3.
19. M. S. Bloor, J. Owen. Learning lessons from conformance testing. Computer Standards & Interfaces 17(3):231-251, 1995. doi:10.1016/0920-5489(94)00054-K.
20. J. Lee, J. Hwang, D. Shin, K. Lee, S. Kim. Development of verification and conformance testing tools for a railway signaling communication protocol. Computer Standards & Interfaces 31(2):362-371, 2009. doi:10.1016/j.csi.2008.05.011.
21. V. Paxson. Automated packet trace analysis of TCP implementations. ACM SIGCOMM 1997, 167-179. doi:10.1145/263105.263160.
22. M. Piraux, Q. De Coninck, O. Bonaventure. Observing the Evolution of QUIC Implementations. EPIQ 2018, 8-14. doi:10.1145/3284850.3284852.
23. R. Marx, J. Herbots, W. Lamotte, P. Quax. Same Standards, Different Decisions: A Study of QUIC and HTTP/3 Implementation Diversity. EPIQ 2020, 14-20. doi:10.1145/3405796.3405828.
24. M. Seemann, J. Iyengar. Automating QUIC Interoperability Testing. EPIQ 2020, 8-13. doi:10.1145/3405796.3405826.
25. DASH Industry Forum. DASH-IF Conformance Software. github.com/Dash-Industry-Forum/DASH-IF-Conformance.
26. CTA WAVE. Device Playback Capabilities test suite. cta-wave.github.io/dpc-test-suite.
27. X. Deng, Z. Zhang, R. Li, J. Yan, J. Zhang. Combinatorial Testing of Browsers' Support for Multimedia. IEEE Transactions on Reliability, 2020. doi:10.1109/TR.2020.2975150.
28. W. Zhang, Y. Pan, T. Zhou, J. Wang. An Empirical Study on Display Ad Impression Viewability Measurements. arXiv:1505.05788, 2015.
29. P. Callejo, R. Cuevas, Á. Cuevas, M. Kotila. Independent Auditing of Online Display Advertising Campaigns. ACM HotNets 2016, 120-126. doi:10.1145/3005745.3005752.
30. P. Callejo, A. Pastor, R. Cuevas, Á. Cuevas. Q-Tag: a transparent solution to measure ads viewability rate in online advertising campaigns. ACM CoNEXT 2019, 151-157. doi:10.1145/3359989.3365434.
31. S. S. Krishnan, R. K. Sitaraman. Understanding the effectiveness of video ads: a measurement study. ACM IMC 2013. doi:10.1145/2504730.2504748.
32. P. Chaudhary, K. Khandelwal. Trigger Timing, Deadline Readiness, and Event-Aligned Accounting for Dynamic Ad Insertion. arXiv:2609.19899, 2026.
33. P. Chaudhary. Do Open-Source Video Ad Clients Follow VAST 4.3? An Empirical Study of Player Conformance. arXiv:2610.39093, 2026.
34. DASH Industry Forum. Livesim2. github.com/Dash-Industry-Forum/livesim2, commit 66d9730.
35. Eyevinn. sgai-ad-proxy. github.com/Eyevinn/sgai-ad-proxy, commit 665950f.
36. Apple. Getting Started with HLS Interstitials. developer.apple.com/streaming/GettingStartedWithHLSInterstitials.pdf; interstitial sample stream: devstreaming-cdn.apple.com/videos/streaming/examples/interstitial-sample/.
37. hls.js. github.com/video-dev/hls.js, releases 1.7.3, 1.7.4 and 1.7.5.
38. Shaka Player. github.com/shaka-project/shaka-player, releases 5.2.12, 5.2.19, 5.3.7, 5.3.9 and 5.4.0.
39. dash.js. github.com/Dash-Industry-Forum/dash.js, releases 5.2.0, 5.2.1 and 5.3.0; pull request 4868, Alternative media presentations, head 1ef1b905.
40. AndroidX Media3. github.com/androidx/media, release 1.11.1; HLS interstitials: developer.android.com/media/media3/exoplayer/hls.
41. Video.js. github.com/videojs/video.js, releases 8.24.1 and 10.10.0.
42. Microsoft. Playwright. github.com/microsoft/playwright, release 1.66.
43. B. Wallberg. HLS Interstitials on Safari. Eyevinn Video Dev-Team Blog, 29 November 2021. dev.to/video/hls-interstitials-on-safari-go7.
44. T. Akgül, S. Ozcan, A. Iplik. A cloud-based end-to-end server-side dynamic ad insertion platform for live content. ACM MMSys 2020. doi:10.1145/3339825.3393584.
45. hls.js, issue 6765: HLS interstitials freezes while playing, October 2024. github.com/video-dev/hls.js/issues/6765.
46. B. Taraghi, H. Hellwagner, C. Timmerer. LLL-CAdViSE: Live Low-Latency Cloud-Based Adaptive Video Streaming Evaluation Framework. IEEE Access, 2023. doi:10.1109/access.2023.3257099.
47. CTA WAVE. Device Observation Framework. github.com/cta-wave/device-observation-framework.
48. S. Wi, T. T. Nguyen, J. Kim, B. Stock, S. Son. DiffCSP: Finding Browser Bugs in Content Security Policy Enforcement through Differential Testing. NDSS 2023. doi:10.14722/ndss.2023.24200.
49. C. Wang, J. Wu, H. Lyu, X. Ling, T. Luo, et al. A Large Scale Empirical Analysis on the Adherence Gap between Standards and Tools in SBOM. ACM Transactions on Software Engineering and Methodology, 2026. doi:10.1145/3788692.

## Appendix A. Test cases

Table A1. HLS cases.

| Case | Primary | Interstitial | Behavior under test |
|---|---|---|---|
| v-uri | VOD | X-ASSET-URI ad A at 20 s, resume 0 | basic play and resume |
| v-list | VOD | X-ASSET-LIST [A, B] at 20 s, resume 0 | asset list, order |
| v-pre | VOD | CUE=PRE | play before primary |
| v-post | VOD | CUE=POST (seek to 112 s) | play after primary ends |
| v-once, v-replay | VOD | with and without CUE=ONCE, seek back to 10 s after the break | no replay, and its control |
| v-resume-omit | VOD | no X-RESUME-OFFSET (break at 20 s; diagnostics at 22 and 24 s) | resume at start + duration |
| v-resume-pos | VOD | X-RESUME-OFFSET=10 | resume at 30 s |
| v-limit | VOD | ad Long, X-PLAYOUT-LIMIT=12 | end at 12 s, resume at 32 s |
| v-snap, v-mid | VOD | START-DATE at 20.6 s, with and without X-SNAP=OUT,IN | transitions at the 20 s boundary, and the control |
| v-two | VOD | two tags at the same time, A then B, resume 0 | tag order |
| v-asset404, v-list404 | VOD | asset or asset list returns 404, no resume offset | cancel, resume offset 0 |
| v-asset404-pos, v-list404-pos | VOD | the same with X-RESUME-OFFSET=10 (hls.js, Shaka) | error handling without the stall |
| v-item404 | VOD | first list item returns 404 | skip it, play B |
| v-seg404 | VOD | second segment of the ad returns 404 | return to the primary |
| v-empty | VOD | asset list with no assets | primary continues |
| v-jump, v-seekover | VOD | with and without X-RESTRICT="SKIP,JUMP", seek from 3 to 40 s | forced play, and its control |
| v-jump-again | VOD | X-RESTRICT="SKIP,JUMP", second crossing after it was played | forced play again |
| v-jump-only | VOD | X-RESTRICT=JUMP, otherwise as v-jump (hls.js, Shaka) | JUMP without SKIP |
| v-seekinto | VOD | X-RESUME-OFFSET=10, seek to 24 s | start the ad from its start |
| v-pod | VOD | PRE, two-ad mid-roll and POST | several breaks in one session |
| v-hd, v-ad-noaudio | VOD | 1280x720 ad; ad without audio | ads that differ from the primary |
| l-uri, l-list | live | 8 s asset, 16 s list, each minute | live entry and resume |
| l-uri-p05, l-uri-p15 | live | break 0.5 s and 1.5 s into a segment | break position |
| l-uri-w10, l-uri-w22 | live | playlist window of 20 s and 44 s | length of the freeze |
| l-uri-late, l-list-late | live | tag listed only once the playlist covers START-DATE (hls.js, Shaka) | tag lead |
| l-uri-vo | live | l-uri with a primary that has no audio (hls.js) | the stall errors before the ad |
| l-preload | live | target tag 4 s ahead; Preload date range from 40 s to 25 s ahead | preload (Appendix F) |
| l-join | live | 16 s list, session started 12 s into the minute | join inside a break |
| l-pre | live | CUE=PRE tag each minute | pre-roll on join only |
| v-none, l-none | both | none | control |
| ext-live | external live | Eyevinn SGAI proxy, 10 s every 30 s, breaks on a boundary and 0.6 and 1.4 s after it | independent live source |
| apple, apple-local | Apple sample | Apple's public stream, direct and through a mirror | external anchor |

Table A2. DASH cases. The static cases hold one event at 20 s with a signaled duration of 8 s. The dash.js pull request receives them with the address in url (Appendix C.6), so that its handling of the other attributes is measured.

| Case | Primary | Event | Behavior under test |
|---|---|---|---|
| d-sgai | live | replace, List MPD [A, B], window 60 s | play, callbacks, return |
| d-resolve | live | earliestResolutionTimeOffset 10 s | resolution window |
| d-noad | live | decision returns 404 | main content continues |
| d-join | live | joined about 5 s into an active 16 s event | late entry |
| d-none | live | none | control |
| dv-uri, dv-url | static | replace, address in uri or url | attribute name, return point |
| dv-insert | static | insert | return to 20 s |
| dv-maxdur, dv-zero | static | maxDuration 12 s on a 32 s ad; maxDuration 0 | length cap; no execution |
| dv-return | static | returnOffset 4 s | return at 24 s, full ad |
| dv-once, dv-replay | static | with and without executeOnce, seek back to 10 s | no replay, and its control |
| dv-nojump, dv-seekover | static | with and without noJump, seek from 3 to 40 s | forced execution, and its control |
| dv-late | static | clip, seek to 23 s | late execution |

## Appendix B. Conformance matrix

Table B1. HLS Interstitials: hls.js 1.7.5 in its default configuration and with append in place turned off, the earlier hls.js 1.7.3, and Shaka Player 5.4.0 and 5.3.9, in Chromium on Linux except the two rows for Apple's sample (Section 1.3), and Media3 1.11.1 on an Android 16 emulator. "=" marks the same verdict as the newest release of that player, in its default configuration. Counts are passing runs of all runs. The rows for the Eyevinn source use breaks 1.4 s into a segment and leave out the first 25 s of each run; Section 3 leaves out only breaks already under way in the first 3 s. hls.js in its default configuration stalls in front of the interstitial without X-RESUME-OFFSET because of a gap in the audio of my media; it plays the same tag at 22 s (Appendix C.1). X-SNAP=IN has the same target as OUT in this stream and is not tested apart from it.

<!-- table:hls -->
| Behavior | Asked for | hls.js 1.7.5 | hls.js 1.7.5, in place off | hls.js 1.7.3 | Shaka 5.4.0 | Shaka 5.3.9 | Media3 1.11.1 |
|---|---|---|---|---|---|---|---|
| VOD: X-ASSET-URI plays | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: X-RESUME-OFFSET=0 resumes at START-DATE | defined (D.2) | pass | = | = | pass | = | pass |
| VOD: X-ASSET-LIST plays | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: asset-list items in array order | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: asset list loaded after primary buffered to START-DATE | SHOULD (D.1) | pass | = | = | pass | = | pass |
| VOD: asset loaded after primary buffered to START-DATE | SHOULD (D.1) | pass | = | = | pass | = | pass |
| VOD: X-RESUME-OFFSET absent, interstitial plays | SHOULD (D.2) | fail | pass | = | pass | = | pass |
| VOD: X-RESUME-OFFSET absent, resumes at START-DATE + duration | defined (D.2) | - | pass | - | pass | = | pass |
| VOD: X-RESUME-OFFSET=10 resumes at START-DATE + 10 s | defined (D.2) | pass | = | = | pass | = | pass |
| VOD: X-PLAYOUT-LIMIT ends the interstitial | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: X-PLAYOUT-LIMIT below duration sets the resumption point | defined (D.2) | pass | = | = | pass | = | pass |
| VOD: START-DATE off a segment boundary is honored | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: X-SNAP=OUT,IN transitions at the nearest segment boundary | SHOULD (D.2) | pass | = | = | fail | = | pass |
| VOD: same-time interstitials in tag order | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: CUE=PRE before primary | defined (4.4.5.1) | pass | = | = | pass | = | pass |
| VOD: CUE=POST after primary ends | defined (4.4.5.1) | fail | = | = | pass | = | pass |
| VOD: CUE=ONCE not replayed after seeking back | SHOULD NOT (4.4.5.1) | pass | = | = | pass | = | pass |
| VOD: asset 404 cancels, resume offset 0 | SHOULD (D.5) | - | pass | - | pass | = | fail |
| VOD: asset-list 404 cancels, resume offset 0 | SHOULD (D.5) | - | pass | - | pass | = | fail |
| VOD: failing asset-list item skipped | SHOULD (D.5) | pass | = | = | pass | = | pass |
| VOD: empty asset list, primary continues | SHOULD (D.5) | pass | = | = | pass | = | pass |
| _HLS_primary_id on interstitial requests | SHOULD (D.4) | pass | = | = | pass | = | fail |
| _HLS_primary_id (or session header) on primary requests | SHOULD (D.4) | fail | = | = | fail | = | fail |
| Live: X-ASSET-URI plays | SHOULD (D.2) | fail | pass | = | pass | = | pass |
| Live: X-ASSET-LIST plays | SHOULD (D.2) | fail | pass | = | pass | = | pass |
| Live: picture never still or blank over 2 s | no clause | no | yes | = | yes | = | yes |
| Live: resumes at START-DATE + duration | defined (D.2) | - | pass | - | pass | = | pass |
| Live: Preload date range honored | SHOULD (D.2), MAY ignore (F) | fail | = | = | fail | = | fail |
| Live: joining mid-break presents the interstitial | no clause | yes | = | = | yes | no | yes |
| Live: after joining mid-break, the primary returns | defined (D.2) | fail | pass | pass | pass | = | pass |
| Live: _HLS_start_offset on mid-break join | SHOULD (D.4) | pass | = | = | pass | = | fail |
| VOD: 1280x720 asset in a 640x360 primary plays | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: 1280x720 asset, primary resumes at START-DATE | defined (D.2) | pass | = | = | pass | = | pass |
| VOD: video-only asset in a primary with audio plays | SHOULD (D.2) | pass | = | = | pass | = | pass |
| VOD: video-only asset, primary resumes at START-DATE | defined (D.2) | pass | = | = | pass | = | pass |
| VOD: asset segment 404 mid-interstitial, primary returns | no clause | yes | = | = | yes | = | no |
| VOD: asset segment 404, picture never still or blank over 2 s | no clause | no | = | = | yes | = | no |
| VOD: without CUE=ONCE, plays again after seeking back | no clause | yes | = | = | yes | = | no |
| VOD: seeking across an unrestricted interstitial plays it | no clause | no | = | = | no | = | yes |
| VOD: X-RESTRICT=JUMP, seeking across plays the interstitial first | MUST NOT, at the UI (D.2) | yes | = | = | yes | = | yes |
| VOD: X-RESTRICT=JUMP, after the interstitial the seek lands at its target | no clause | no | = | = | yes | = | yes |
| VOD: X-RESTRICT=JUMP, also after it was played once | MUST NOT, at the UI (D.2) | yes | = | = | yes | = | no |
| VOD: seeking into the replaced range starts the interstitial from its start | SHOULD (D.5) | pass | = | = | fail | = | pass |
| VOD: after seeking into the range, resumes at START-DATE + 10 s | defined (D.2) | pass | = | = | fail | = | pass |
| VOD: PRE plus two-ad mid-roll in one session | defined (4.4.5.1) | pass | = | = | pass | = | pass |
| VOD: POST after PRE and mid-roll in one session | defined (4.4.5.1) | fail | = | = | pass | = | pass |
| Live: CUE=PRE plays before the primary on join | defined (4.4.5.1) | pass | = | = | pass | = | pass |
| Live: later CUE=PRE tags are not played mid-session | implied (4.4.5.1) | pass | = | = | pass | = | fail |
| Live: CUE=PRE stream, picture never still or blank over 2 s | no clause | no | = | = | yes | = | mixed (2/3) |
| Eyevinn live source: interstitial plays | SHOULD (D.2) | pass | = | = | pass | = | - |
| Eyevinn live source: each 10 s interstitial shown for 10 s | implied (D.2) | fail | pass | = | pass | = | - |
| Eyevinn live source: picture never still or blank over 2 s | no clause | yes | = | = | yes | = | - |
| Anchor: Apple public interstitial sample plays | no clause | yes | - | - | - | yes | yes |
| Anchor: Apple sample via local mirror, pre-roll asset and mid-roll list requested | no clause | yes | - | - | - | yes | yes |
<!-- /table -->

Table B2. DASH Alternative MPD events: Shaka Player 5.4.0 and the earlier 5.3.9 and 5.2.12 ("=" where the verdict is the same as in 5.4.0), and the dash.js pull request #4868. The row for the return point after a replace event uses the uri stream, which the pull request ignores; with url it returns at 28 s. The ads in the live cases carry an attribute that their profile forbids (Section 5). The last column is an unreleased build, shown for the second reading of the standard that it gives, and none of its cells enters a count for released players. Read literally, the standard's model executes the insert and returnOffset events again at their return point (Section 4.1).

<!-- table:dash -->
| Behavior | Asked for | Shaka 5.4.0 | Shaka 5.3.9 | Shaka 5.2.12 | dash.js PR #4868 |
|---|---|---|---|---|---|
| Live: Alternative MPD replace plays the pod | defined (5.16.2.2) | pass | = | = | fail |
| Live: no resolution before earliestResolutionTimeOffset (60 s) | defined (5.16.2.2.1) | pass | = | fail | - |
| Live: no resolution before earliestResolutionTimeOffset (10 s) | defined (5.16.2.2.1) | pass | = | fail | - |
| Live: imported ad MPDs not resolved before their Period starts | defined (5.3.2.6.1) | fail | = | = | - |
| Live: impression callback for every ad | expected (5.10.4.5) | pass | = | fail | - |
| Live: complete callback for every ad played to its end | expected (5.10.4.5) | fail | = | = | - |
| Live: failed resolution, main content continues | defined (5.16.2.2) | pass | = | = | - |
| Live: joining during an active event presents the alternative | defined (Table 61) | pass | = | = | fail |
| Live: joining during an active event, the ad starts at its beginning | defined (5.16.2.2.6) | pass | fail | fail | - |
| Static: Alternative MPD replace event with @uri (the standard's name) plays | defined (5.16.2.2) | pass | = | = | fail |
| Static: Alternative MPD replace event with @url (draft-only name) plays | no clause | yes | = | = | yes |
| Static: replace, resumes at PRT + APDA (28 s) | defined (Table 57) | pass | = | = | - |
| Static: insert event plays | defined (5.16.2.2) | pass | = | = | pass |
| Static: insert, main resumes at PRTA (20 s) | defined (Table 57) | pass | = | = | fail |
| Static: maxDuration 12 s ends a 32 s alternative presentation | shall (Table 63) | fail | = | pass | pass |
| Static: maxDuration 12 s, resumes at 32 s | defined (Table 57) | fail | = | = | pass |
| Static: returnOffset 4 s, the 8 s alternative presentation plays in full | defined (Table 57) | fail | = | pass | pass |
| Static: returnOffset 4 s, resumes at PRT + 4 s | defined (Table 57) | pass | = | = | pass |
| Static: maxDuration 0, event not executed | defined (Table 63) | fail | = | = | fail |
| Static: executeOnce, not executed again after seeking back | defined (Table 63) | pass | fail | fail | pass |
| Static: without executeOnce, executed again after seeking back | defined (Table 63) | pass | = | = | pass |
| Static: noJump, seeking across executes the event first | defined (Table 63) | pass | = | = | fail |
| Static: noJump, after the forced execution main resumes at PRT + APDA (28 s) | implied (Table 57) | pass | = | = | pass (2/2) |
| Static: seeking past the active interval without noJump does not execute the event | defined (5.16.2.2) | pass | = | = | pass |
| Static: executed late at 23 s, clip ends the ad at PRT + maxDuration | shall (Table 62) | pass | = | fail | pass |
| Static: executed late at 23 s, the ad starts at its beginning | defined (5.16.2.2.6) | pass | fail | fail | pass |
| Static: executed late, resumes at 25 s (Table 57; Table 62 gives 28 s) | no clause | no | = | = | no |
<!-- /table -->

## Appendix C. Further deviations, releases and event counts

### C.1 Append in place and still pictures in hls.js

hls.js appends only some interstitials in place, even with the option on. Its source leaves out tags with CUE=PRE or CUE=ONCE. Of the rest it takes those whose resume offset is absent, with no playout limit, or equal to the ad's duration, and whose START-DATE and return point both lie on segment boundaries. For START-DATE it rounds to the nearer boundary and accepts any time less than 0.1 s after it. A START-DATE before the boundary passes too, however far away, so every break in the second half of a segment counts as aligned. A tag with X-SNAP=OUT always counts as aligned. An interstitial that directly follows one played separately is played separately too. The return point would catch a break in the second half of a segment in an on-demand stream. In a live stream it usually lies past the end of the playlist, where hls.js assumes that it is aligned.

In the logged runs of Section 2.3, hls.js tried to set the missing offset only when the tag had left the playlist, and its own setter refused: "Cannot set timelineOffset after playlists are loaded". With the break 0.5 s into a segment both moments answered "separate", and the ad played. With the break at 1.5 s the change of plan came 10 s after the first answer, again with an offset of 0. The nine runs of the copy that keeps the first decision are three of a single ad, three of a two-ad list and three with the break 1.5 s into a segment. The copy that supplies the offset shows 7.5 s of the ad with the break at 1.5 s, in three of three runs, and the freeze of about 24 s follows there too.

Three of the six single-ad runs with a late tag are of the logging copy. In the sixth run no ad was announced, and the program stood still for 25 s. In a list of two the first ad lost between 0.4 and 2.1 s and the second played in full. Behind the proxy with breaks on a boundary, two of the eight ads played in full, and one further break was never announced: the program stood still for 25 s and then jumped past it. Shaka showed the ads in full in both experiments.

When a session starts inside a live break, hls.js 1.7.5 plays the rest of the break and then keeps the last ad frame on screen until the run ends, 49 s in all; about 23 s into the freeze it reports that the ads ended and that the primary resumed. I haven't traced this fault. After a post-roll starts, hls.js leaves the media element paused, and the first ad frame stays on screen until the application calls play(). The element fires its pause event when the content ends, hls.js takes that for a decision by the viewer, and nothing reverses it.

When X-RESUME-OFFSET is absent, an on-demand interstitial replaces the primary from START-DATE for the length of the ad, and hls.js again plays it in place. It stops buffering the primary at START-DATE. In my media the last audio segment ends 11 ms before that point, because the audio track's edit list shifts it by the encoder's delay of 1,024 samples. Playback stalls short of the break and never reaches the point that starts the ad. The gap depends on where the break falls on the grid of audio frames: at 20 s it is 10.7 ms and hls.js stalls, at 22 s it is 5.3 ms and the ad plays, at 24 s it is 21.3 ms and hls.js stalls (three of three runs each). The same stall hides the error handling when the tag points to an asset or a list that would fail and gives no resume offset, because hls.js stops before it asks for the asset. Both 404 rows of hls.js therefore stay empty in Table B1. A resume offset of 0 or 10 s avoids the stall. With an offset of 10 s on the failing tag, hls.js carries on from the break and loses no program, in six of six runs, as D.5 asks.

In a live stream with CUE=PRE tags, hls.js plays the pre-roll on join and correctly schedules no later one. The next PRE tag still disturbs playback: when its START-DATE passes, the primary freezes, recovers for about a second and freezes again, for 54 to 56 s of the run in total.

### C.2 Late entry and seeks

On DASH, Shaka 5.3.9 started a late ad in the middle. For an event executed 3 s late it played 5 s of ad, the correct length, but from 3 s in to the end, and a live join about 4.7 s into the event did likewise. The standard starts a static alternative presentation from its beginning unless startWithOffset is true (5.16.2.2.6), and the default is false. Release 5.4.0 starts both from the beginning.

After an interstitial forced by X-RESTRICT=JUMP, Shaka and Media3 continue at the seek target, and hls.js returns to START-DATE, where the tag's X-RESUME-OFFSET of 0 puts it. The draft doesn't say which applies, so the row carries no verdict.

Media3 treats an interstitial as done once it has been played. It does not play it again after a seek back, even without CUE=ONCE, and its library lets a second seek cross an X-RESTRICT=JUMP interstitial. The draft allows a replay and does not ask for one, so I report this without a verdict. Its pass on the CUE=ONCE row therefore says little.

Shaka 5.3.9 ignores executeOnce and replays the event after a seek back. Release 5.4.0 honors it.

### C.3 An ad segment that fails

No clause covers a segment that fails after the ad has started. hls.js holds the last frame for 11 s and returns. Shaka drops the ad before its first frame. Media3 stops with a fatal source error about 2 s into the ad, and the picture stands still until the run ends 22 s later.

### C.4 Ad events of a pod

Shaka also undercounts. For a DASH pod of two ads, 5.3.9 dispatches one set of ad events, so an application that counts them records one ad where two were shown. Release 5.4.0 dispatches a set for each ad. Shaka's callback requests to Livesim2 count both ads in both releases, but the completion callback of the last ad in each pod never arrives, although the standard expects a client to send it (5.10.4.5). A report of that fault (issue 10545) was closed in September.

### C.5 Requests

On demand, all three HLS players request an asset or list only after they have requested the primary up to the scheduled time, as D.1 asks. In the live cases hls.js and Shaka ask when the tag appears, before the primary has reached the break. None acts on a Preload date range, which Appendix D.2 recommends and Appendix F lets a client ignore. hls.js and Shaka load the asset list when the interstitial tag itself appears, and Media3 about 4 s after that. None tags its primary requests with a playback-session identifier. hls.js and Shaka do tag their interstitial requests and send _HLS_start_offset when they join inside a break; Media3 does neither. Shaka ignores X-SNAP=OUT,IN and enters the ad at the START-DATE of 20.6 s instead of the segment boundary at 20 s. hls.js and Media3 snap in every run of this stream.

On DASH the ad MPDs that a List MPD imports "are not to be resolved earlier than PeriodStart - ImportedMPD@earliestResolutionTimeOffset" (5.3.2.6.1), and Livesim2 sets that offset to 0. Shaka fetches them all when the List MPD arrives, up to 43 s before the ad they describe.

### C.6 Fallback players and an unreleased build

Video.js 10.10.0 puts a common interface over three separate playback engines, so its result depends on which one a page picks. Its own HLS engine and its DASH element, which bundles dash.js 5.2.0, fall back cleanly in every run. Its third element bundles hls.js 1.7.4 and plays interstitials. It shares the hls.js deviations at live breaks, including the frozen picture, and differs in two places. Its post-roll plays to the end, as it does in hls.js alone when the video element has the autoplay attribute, which my Video.js page sets. After a join inside a live break it returns to the primary where hls.js alone freezes, and in two of three joins it showed the primary first. In all three a picture stood still for about 5 s later in the run. The element brings another hls.js release and other page settings, and I have not isolated the cause of either join difference.

In the 96 Safari runs whose requests reach my server it asked for no ad and no asset list, not even for Apple's own sample through the mirror. Its requests carry the X-Playback-Session-Id header, so playback went through Apple's own HLS stack. The metadata cues, X-ASSET-URI or X-ASSET-LIST among their attributes, arrived in every run whose playhead played into a date range without a seek. Wallberg showed in 2021 how a page can schedule the ads from them, in a post reporting that Safari did not play interstitials natively [43]. The browser still does not.

Alternative MPD support for dash.js exists as an open pull request (#4868 [39]). It reads the ad's address from an attribute named url. The published standard names the attribute uri in its semantics and in its schema (5.16.5, 5.16.6); only the semantics table of the 2024 draft had url, so the build ignores a conforming event and plays on. Shaka reads both names. The build also makes no request on Livesim2's List MPD streams, because List MPD support was split into a separate pull request that has since been closed, and the pull request lists multi-period alternative content as a known gap. Fed the static cases with url, it honors a positive maxDuration, returnOffset and executeOnce and starts a late ad from its beginning. It never returns from an insert event or from an event with maxDuration 0, where the last ad frame stays on screen. With noJump, a seek across the event shows half a second of the ad in some runs; in others I saw none, and a shorter flash could have fallen between two samples.

### C.7 List of faults

Several rows of the matrix can fail for one reason. Table C1 lists the distinct faults, with the cause and what an application can do today. I confirmed the cause of the lost live ad by experiment. The other causes come from reading the source, and "open" marks those I didn't find. The issue numbers are reports by others of the same or a neighboring fault, read in copies from September 2026.

Table C1. Distinct deviations in the released players.

| Player | What goes wrong | Cause | Way around it, upstream report |
|---|---|---|---|
| hls.js | live ad lost, picture frozen | append mode decided twice, once without a time offset | interstitialAppendInPlace: false; near #7426 (closed) |
| hls.js | ad cut short when its tag arrives with its segment | open | the same option |
| hls.js | freeze after joining inside a live break, since 1.7.4 | open | the same option; near #7931 (closed) |
| hls.js | stall when an ad replaces content and gives no resume offset | audio ends up to 21 ms before the break | the same option, or X-RESUME-OFFSET |
| hls.js | post-roll stops on its first frame | pause event at the end of content read as the viewer's | call play(), or the autoplay attribute |
| hls.js | live CUE=PRE stream freezes at later tags | open | none found |
| Shaka | ad cut to the length of the replaced content, since 5.3 | playRangeEnd set to the replaced interval | event duration as long as the ad |
| Shaka | HLS seek into a break starts in the middle of the ad | open | none tested |
| Shaka 5.3.9 | late DASH entry starts in the middle of the ad | offset applied without startWithOffset | fixed in 5.4.0 |
| Shaka | maxDuration 0 executed | attribute tested for truth | leave the event out |
| Shaka 5.3.9 | executeOnce ignored | attribute not read | fixed in 5.4.0 |
| Shaka 5.4.0 | after a post-roll, the pre-roll and the post-roll play again, only without an ad container | open; new in 5.4.0 | give the ad manager a container |
| Shaka | last completion callback of a pod missing | callback at the end of a Period | #10545 (closed) |
| Shaka | impression and started events for ads that never load | events sent before loading | use ad-playing |
| Shaka | X-SNAP ignored | not implemented | START-DATE on a boundary |
| Media3 | content skipped after a failed ad | resume offset applied as if the ad had played | none tested |
| Media3 | fatal error when an ad segment fails | open | restart the player on error |
| Media3 | live CUE=PRE tags played as mid-rolls | open | none found |
| all three | Preload range not used, no identifier on primary requests | not implemented | none |

### C.8 Releases and machines

A matrix like this one is a dated measurement, so I ran several releases. I ran the full plan on hls.js 1.7.3, Shaka 5.2.12 and dash.js 5.2.1 in October, reran the deviating cases on 1.7.4, 5.2.19 and 5.3.7, and ran the full plan again on the current releases.

For hls.js one verdict changed after 1.7.3: the frozen picture after a live join arrived in 1.7.4. Release 1.7.3 also ends a lost live ad after about 26 s, even when the tag stays in the playlist longer. Shaka changed more. In 5.3 the first DASH request moved inside the resolution window: in the ordinary live case 5.2.12 asked for the ad decision up to 119 s before a break whose window opens at 60 s, and 5.3.9 asks 18 to 35 s before. Shaka 5.3 also sends the first impression callback of each pod, which 5.2.12 omitted, and plays a late-executed event for its full remaining 5 s, where 5.2.12 stopped after about 2 s. It lost one behavior: the ads it now cuts (Section 2.4). On HLS, 5.2.12 and 5.3.9 agree in every row.

Of 260 verdicts for Shaka 5.4.0, 256 are the same as in 5.3.9. Three DASH rows changed from fail to pass: 5.4.0 honors executeOnce, and an event starts its ad from the beginning both when it is executed late and when it is joined live. On HLS, a join inside a live break goes straight to the ad in 5.4.0 (five of six runs), where 5.3.9 shows about a second of the program first. The ads that it announces without loading and the ads that it cuts have not changed.

Shaka plays its ads in the content's own element when the page gives it no ad container. The results here come from runs with a container, except the rows for Apple's sample and the on-demand rows of 5.2.12. For 5.4.0 one of 260 verdicts depends on it: without a container, after the post-roll of a session with several breaks, it returns to the last second of the program and plays the pre-roll and the post-roll again. For 5.3.9 one of 260 differs, a playhead that stood still for more than 2 s in the same session.

The earlier releases also ran on a second machine with macOS 27.0.1. In the tests that both machines ran in the same form, 435 of 436 cells matched the Linux run. The exception is an impression callback in Shaka 5.2.12, which varies from run to run on one machine as well.

### C.9 Ad events and picture in all cases

Table C2. Ad events and picture per run, all cases. Columns as in Table 3.

<!-- table:events_all -->
| Case | Player | Start | Impr. | Play | End | Err. | Full | Ad (s) | Still (s) |
|---|---|---|---|---|---|---|---|---|---|
| On demand, one 8 s ad | hls.js | 1 | - | - | 1 | 0 | 1 | 7.7 to 8.3 | 0.0 |
| On demand, one 8 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 1 | 8.0 to 8.1 | 0.0 |
| On demand, one 8 s ad | Media3 | 1 | - | - | 1 | 0 | 1 | 7.6 to 7.7 | 0.0 |
| Live, one 8 s ad a minute | hls.js | 2 | - | - | 1 | 4 | 0 | 0.0 | 36.5 to 38.6 |
| Live, one 8 s ad a minute | hls.js, in place off | 2 | - | - | 1 | 0 | 1 | 10.4 to 11.4 | 0.0 |
| Live, one 8 s ad a minute | Shaka | 2 | 2 | 2 | 1 | 0 | 1 | 10.8 to 11.3 | 0.0 |
| Live, one 8 s ad a minute | Media3 | 2 | - | - | 1 | 0 | 1 | 11.0 to 11.7 | 0.0 |
| Live, joined 12 s into the minute, two 8 s ads | hls.js | 2 | - | - | 2 | 0 | 1 | 9.9 to 10.2 | 49.4 to 49.7 |
| Live, joined 12 s into the minute, two 8 s ads | hls.js, in place off | 3 | - | - | 2 | 0 | 1 | 15.0 to 15.8 | 0.0 |
| Live, joined 12 s into the minute, two 8 s ads | Shaka | 3 | 3 | 3 | 2 | 0 | 1 | 15.3 to 16.3 | 0.0 |
| Live, joined 12 s into the minute, two 8 s ads | Media3 | 3 | - | - | 2 | 0 | 2 | 21.4 to 22.1 | 0.0 |
| Post-roll, one 8 s ad | hls.js | 1 | - | - | 0 | 0 | 0 | 0.0 | 16.9 to 18.5 |
| Post-roll, one 8 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 1 | 8.1 | 0.0 |
| Post-roll, one 8 s ad | Media3 | 1 | - | - | 1 | 0 | 1 | 8.1 | 0.0 |
| Ad address returns 404 | hls.js | 0 | - | - | 0 | 1 | 0 | 0.0 | 19.3 to 19.7 |
| Ad address returns 404 | hls.js, in place off | 1 | - | - | 0 | 1 | 0 | 0.0 | 0.0 |
| Ad address returns 404 | Shaka | 1 | 1 | 0 | 0 | 1 | 0 | 0.0 | 0.0 |
| Ad address returns 404 | Media3 | 0 | - | - | 0 | 1 | 0 | 0.0 | 0.0 |
| Second segment of the ad fails | hls.js | 1 | - | - | 0 | 7 | 0 | 1.6 to 2.2 | 11.2 to 11.8 |
| Second segment of the ad fails | Shaka | 1 | 1 | 0 | 0 | 1 | 0 | 0.0 | 0.0 |
| Second segment of the ad fails | Media3 | 1 | - | - | 0 | 1 | 0 | 1.5 to 2.0 | 22.3 to 22.7 |
| First of two ads returns 404 | hls.js | 1 | - | - | 1 | 1 | 1 | 7.7 to 8.3 | 0.0 |
| First of two ads returns 404 | Shaka | 2 | 2 | 1 | 1 | 1 | 1 | 8.0 to 8.1 | 0.0 |
| First of two ads returns 404 | Media3 | 1 | - | - | 1 | 1 | 1 | 7.6 to 8.1 | 0.0 |
| Limit of 12 s on a 32 s ad | hls.js | 1 | - | - | 1 | 0 | 0 | 12.1 to 12.8 | 0.0 |
| Limit of 12 s on a 32 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 12.1 to 12.4 | 0.0 |
| Limit of 12 s on a 32 s ad | Media3 | 1 | - | - | 1 | 0 | 0 | 11.6 to 11.7 | 0.0 |
| Seek into the replaced range | hls.js | 1 | - | - | 1 | 0 | 1 | 7.9 to 8.2 | 0.0 |
| Seek into the replaced range | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 3.8 to 4.3 | 0.0 |
| Seek into the replaced range | Media3 | 2 | - | - | 1 | 0 | 1 | 8.1 | 0.0 |
| Forced by X-RESTRICT=JUMP, one 8 s ad | Media3 | 2 | - | - | 1 | 0 | 1 | 8.1 | 0.0 |
| DASH live, two 8 s ads a minute | Shaka | 3 | 3 | 3 | 2 | 0 | 2 | 17.9 to 18.3 | 0.0 |
| DASH ad decision returns 404 | Shaka | 2 | 2 | 0 | 0 | 2 | 0 | 0.0 | 0.0 |
| DASH, maxDuration 12 s on a 32 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 8.1 | 0.0 |
| DASH, returnOffset 4 s, one 8 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 0 | 3.8 to 4.3 | 0.0 |
| Live, CUE=PRE each minute, one 8 s ad | hls.js | 1 | - | - | 1 | 2 | 1 | 8.2 to 8.6 | 54.3 to 56.3 |
| Live, CUE=PRE each minute, one 8 s ad | hls.js, in place off | 1 | - | - | 1 | 2 | 1 | 8.0 to 8.5 | 54.8 to 55.5 |
| Live, CUE=PRE each minute, one 8 s ad | Shaka | 1 | 1 | 1 | 1 | 0 | 1 | 8.1 to 8.3 | 0.0 |
| Live, CUE=PRE each minute, one 8 s ad | Media3 | 2 to 3 | - | - | 2 to 3 | 0 | 2 to 3 | 16.7 to 24.8 | 0.0 to 9.5 |
<!-- /table -->
