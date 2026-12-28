# AVPlayer runs of the break streams

`main.swift` plays one stream of `../server.py` in AVPlayer and writes a log that `../score.py` and `../table.py` read.

Build: `./build.sh <output binary>` (swiftc with the embedded `Info.plist`; Swift 6.4, `-swift-version 5`, macOS 27 SDK).

Run set: `python3 plan.py <repo root> <repo root>/local/plan.json` lists the 37 distinct HLS streams of the two committed plans, three runs each.
With the binary at `local/avbreak` and `server.py` on port 8347 serving the media of `../make_coded.py`, `python3 run.py <repo root>` plays
them two at a time and repeats a run in which the screen locked or the window was hidden (none was).

Versions: macOS 27.2.1 (26B131), AVFoundation 2475.13.5.1, ffmpeg 9.1 for the media.

## What a counted frame is

A frame is read from an AVPlayerItemVideoOutput on each player's item, at the item time that AVFoundation maps to the present host time.
It counts as visible if it belongs to the interstitial player while AVPlayerInterstitialEventMonitor has a current event, and to the primary
player otherwise. This is the frame due for display, not a reading of the display.

AVPlayerLayer reports the picture it displays only while playback is paused. Two extra runs with the window in view were therefore paused 16
times (11 on the program, 5 on the ad): the displayed picture was the counted frame or the one after it, every time
(`data/runs/avp-check/unlocked-pausecheck-a.json` and `-b.json`, event `pauseRead`: `rule` is the counted frame, `layer` the displayed one).
With the screen locked the layer's picture was up to 93 frames old (`locked-*.json`). The two check streams `o04` and `o07` in that directory
were also played with the screen locked; the full set was played with it unlocked. Runs with pauses check the instrument and are not measurements.

The runs had one display, a virtual one of 1920x1080, so "displayed" means drawn to that display.
Only the passive monitor is used, because an AVPlayerInterstitialEventController could replace the schedule that comes from the playlist.
A break counts as started when the monitor gets a current event and as ended when `interstitialEventDidFinish` arrives, once per break and not per ad.
