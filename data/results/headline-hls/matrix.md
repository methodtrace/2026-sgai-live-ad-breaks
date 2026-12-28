| Behavior | Asked for | hls.js 1.7.5 | hls.js, append in place off, 1.7.5 | hls.js 1.7.3 | Shaka 5.4.0 | Shaka 5.3.9 | Media3 1.11.1 |
|---|---|---|---|---|---|---|---|
| HLS VOD: X-ASSET-URI plays | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-RESUME-OFFSET=0 resumes at START-DATE | defined (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-ASSET-LIST plays | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: asset-list items in array order | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: asset list loaded after primary buffered to START-DATE | SHOULD (D.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: asset loaded after primary buffered to START-DATE | SHOULD (D.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-RESUME-OFFSET absent, interstitial plays | SHOULD (D.2) | fail (0/3) | pass (3/3) | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-RESUME-OFFSET absent, resumes at START-DATE + duration | defined (D.2) | - | pass (3/3) | - | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-RESUME-OFFSET=10 resumes at START-DATE + 10 s | defined (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-PLAYOUT-LIMIT ends the interstitial | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-PLAYOUT-LIMIT below duration sets the resumption point | defined (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: START-DATE off a segment boundary is honored | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: X-SNAP=OUT,IN transitions at the nearest segment boundary | SHOULD (D.2) | pass (3/3) | = | = | fail (0/3) | = | pass (3/3) |
| HLS VOD: same-time interstitials in tag order | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: CUE=PRE before primary | defined (4.4.5.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: CUE=POST after primary ends | defined (4.4.5.1) | fail (0/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: CUE=ONCE not replayed after seeking back | SHOULD NOT (4.4.5.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: asset 404 cancels, resume offset 0 | SHOULD (D.5) | - | pass (3/3) | - | pass (3/3) | = | fail (0/3) |
| HLS VOD: asset-list 404 cancels, resume offset 0 | SHOULD (D.5) | - | pass (3/3) | - | pass (3/3) | = | fail (0/3) |
| HLS VOD: failing asset-list item skipped | SHOULD (D.5) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: empty asset list, primary continues | SHOULD (D.5) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS: _HLS_primary_id on interstitial requests | SHOULD (D.4) | pass (3/3) | = | = | pass (3/3) | = | fail (0/3) |
| HLS: _HLS_primary_id (or session header) on primary requests | SHOULD (D.4) | fail (0/3) | = | = | fail (0/3) | = | fail (0/3) |
| HLS live: X-ASSET-URI plays | SHOULD (D.2) | fail (0/3) | pass (3/3) | = | pass (3/3) | = | pass (3/3) |
| HLS live: X-ASSET-LIST plays | SHOULD (D.2) | fail (0/3) | pass (3/3) | = | pass (3/3) | = | pass (3/3) |
| HLS live: picture never still or blank over 2 s | no clause | no (0/3) | yes (3/3) | = | yes (3/3) | = | yes (3/3) |
| HLS live: resumes at START-DATE + duration | defined (D.2) | - | pass (3/3) | - | pass (3/3) | = | pass (3/3) |
| HLS live: Preload date range honored | SHOULD (D.2), MAY ignore (F) | fail (0/3) | = | = | fail (0/3) | = | fail (0/3) |
| HLS live: joining mid-break presents the interstitial | no clause | yes (3/3) | = | = | yes (3/3) | no (0/3) | yes (3/3) |
| HLS live: after joining mid-break, the primary returns | defined (D.2) | fail (0/3) | pass (3/3) | pass (3/3) | pass (3/3) | = | pass (3/3) |
| HLS live: _HLS_start_offset on mid-break join | SHOULD (D.4) | pass (3/3) | = | = | pass (3/3) | = | fail (0/3) |
| HLS VOD: 1280x720 asset in a 640x360 primary plays | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: 1280x720 asset, primary resumes at START-DATE | defined (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: video-only asset in a primary with audio plays | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: video-only asset, primary resumes at START-DATE | defined (D.2) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: asset segment 404 mid-interstitial, primary returns | no clause | yes (3/3) | = | = | yes (3/3) | = | no (0/3) |
| HLS VOD: asset segment 404, picture never still or blank over 2 s | no clause | no (0/3) | = | = | yes (3/3) | = | no (0/3) |
| HLS VOD: without CUE=ONCE, plays again after seeking back | no clause | yes (3/3) | = | = | yes (3/3) | = | no (0/3) |
| HLS VOD: seeking across an unrestricted interstitial plays it | no clause | no (0/3) | = | = | no (0/3) | = | yes (3/3) |
| HLS VOD: X-RESTRICT=JUMP, seeking across plays the interstitial first | MUST NOT, at the UI (D.2) | yes (3/3) | = | = | yes (3/3) | = | yes (3/3) |
| HLS VOD: X-RESTRICT=JUMP, after the interstitial the seek lands at its target | no clause | no (0/3) | = | = | yes (3/3) | = | yes (3/3) |
| HLS VOD: X-RESTRICT=JUMP, also after it was played once | MUST NOT, at the UI (D.2) | yes (3/3) | = | = | yes (3/3) | = | no (0/3) |
| HLS VOD: seeking into the replaced range starts the interstitial from its start | SHOULD (D.5) | pass (3/3) | = | = | fail (0/3) | = | pass (3/3) |
| HLS VOD: after seeking into the range, resumes at START-DATE + 10 s | defined (D.2) | pass (3/3) | = | = | fail (0/3) | = | pass (3/3) |
| HLS VOD: PRE plus two-ad mid-roll in one session | defined (4.4.5.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS VOD: POST after PRE and mid-roll in one session | defined (4.4.5.1) | fail (0/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS live: CUE=PRE plays before the primary on join | defined (4.4.5.1) | pass (3/3) | = | = | pass (3/3) | = | pass (3/3) |
| HLS live: later CUE=PRE tags are not played mid-session | implied (4.4.5.1) | pass (3/3) | = | = | pass (3/3) | = | fail (0/3) |
| HLS live: CUE=PRE stream, picture never still or blank over 2 s | no clause | no (0/3) | = | = | yes (3/3) | = | mixed (2/3) |
| External live HLS (Eyevinn sgai-ad-proxy): interstitial plays | SHOULD (D.2) | pass (3/3) | = | = | pass (3/3) | = | - |
| External live HLS (Eyevinn sgai-ad-proxy): each 10 s interstitial shown for 10 s | implied (D.2) | fail (0/3) | pass (3/3) | = | pass (3/3) | = | - |
| External live HLS (Eyevinn sgai-ad-proxy): picture never still or blank over 2 s | no clause | yes (3/3) | = | = | yes (3/3) | = | - |
| Anchor: Apple public interstitial sample plays | no clause | yes (3/3) | - | - | - | yes (3/3) | yes (3/3) |
| Anchor: Apple sample via local mirror, pre-roll asset and mid-roll list requested | no clause | yes (3/3) | - | - | - | yes (3/3) | yes (3/3) |
