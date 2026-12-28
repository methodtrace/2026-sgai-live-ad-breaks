| Behavior | Asked for | Shaka 5.4.0 | Shaka 5.3.9 | Shaka 5.2.12 | dash.js PR #4868 pr4868-5.1.0 |
|---|---|---|---|---|---|
| DASH live: Alternative MPD replace plays the pod | defined (5.16.2.2) | pass (3/3) | = | = | fail (0/3) |
| DASH live: no resolution before earliestResolutionTimeOffset (60 s) | defined (5.16.2.2.1) | pass (3/3) | = | fail (0/3) | - |
| DASH live: no resolution before earliestResolutionTimeOffset (10 s) | defined (5.16.2.2.1) | pass (3/3) | = | fail (0/3) | - |
| DASH live: imported ad MPDs not resolved before their Period starts | defined (5.3.2.6.1) | fail (0/3) | = | = | - |
| DASH live: impression callback for every ad | expected (5.10.4.5) | pass (3/3) | = | fail (0/3) | - |
| DASH live: complete callback for every ad played to its end | expected (5.10.4.5) | fail (0/3) | = | = | - |
| DASH live: failed resolution, main content continues | defined (5.16.2.2) | pass (3/3) | = | = | - |
| DASH live: joining during an active event presents the alternative | defined (Table 61) | pass (3/3) | = | = | fail (0/3) |
| DASH live: joining during an active event, the ad starts at its beginning | defined (5.16.2.2.6) | pass (3/3) | fail (0/3) | fail (0/3) | - |
| DASH static: Alternative MPD replace event with @uri (the standard's name) plays | defined (5.16.2.2) | pass (3/3) | = | = | fail (0/3) |
| DASH static: Alternative MPD replace event with @url (draft-only name) plays | no clause | yes (3/3) | = | = | yes (3/3) |
| DASH static: replace, resumes at PRT + APDA (28 s) | defined (Table 57) | pass (3/3) | = | = | - |
| DASH static: insert event plays | defined (5.16.2.2) | pass (3/3) | = | = | pass (3/3) |
| DASH static: insert, main resumes at PRTA (20 s) | defined (Table 57) | pass (3/3) | = | = | fail (0/3) |
| DASH static: maxDuration 12 s ends a 32 s alternative presentation | shall (Table 63) | fail (0/3) | = | pass (3/3) | pass (3/3) |
| DASH static: maxDuration 12 s, resumes at 32 s | defined (Table 57) | fail (0/3) | = | = | pass (3/3) |
| DASH static: returnOffset 4 s, the 8 s alternative presentation plays in full | defined (Table 57) | fail (0/3) | = | pass (3/3) | pass (3/3) |
| DASH static: returnOffset 4 s, resumes at PRT + 4 s | defined (Table 57) | pass (3/3) | = | = | pass (3/3) |
| DASH static: maxDuration 0, event not executed | defined (Table 63) | fail (0/3) | = | = | fail (0/3) |
| DASH static: executeOnce, not executed again after seeking back | defined (Table 63) | pass (3/3) | fail (0/3) | fail (0/3) | pass (3/3) |
| DASH static: without executeOnce, executed again after seeking back | defined (Table 63) | pass (3/3) | = | = | pass (3/3) |
| DASH static: noJump, seeking across executes the event first | defined (Table 63) | pass (3/3) | = | = | fail (0/3) |
| DASH static: noJump, after the forced execution main resumes at PRT + APDA (28 s) | implied (Table 57) | pass (3/3) | = | = | pass (2/2) |
| DASH static: seeking past the active interval without noJump does not execute the event | defined (5.16.2.2) | pass (3/3) | = | = | pass (3/3) |
| DASH static: executed late at 23 s, clip ends the ad at PRT + maxDuration | shall (Table 62) | pass (3/3) | = | fail (0/3) | pass (3/3) |
| DASH static: executed late at 23 s, the ad starts at its beginning | defined (5.16.2.2.6) | pass (3/3) | fail (0/3) | fail (0/3) | pass (3/3) |
| DASH static: executed late, resumes at 25 s (Table 57; Table 62 gives 28 s) | no clause | no (0/3) | = | = | no (0/3) |
