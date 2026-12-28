"""Diagnostic copies of hls.js 1.7.5 that test why it loses live ads (paper, Section 4.3).

hls.js 1.7.5 creates the ad's player while START-DATE is still past the end of the live playlist. It judges the break not
aligned then, so the player gets no timelineOffset. When the playlist reaches START-DATE it judges the break aligned and
appends the ad in place without the offset. Each copy changes one thing and nothing else:

  hls.js-latch    keeps the first decision, so the ad plays in a media source of its own
  hls.js-offset   gives the ad's player the offset at once and leaves both decisions alone, so the ad is still appended in place

A third copy changes no behavior and writes each step into the run's event list (src "hlslog"):

  hls.js-log      the append decision when the ad's player is made, each change of it at a playlist update, each attempt to set the
                  time offset with its outcome, and the decision and offset when the media source is handed over

usage: python3 patch_hlsjs.py NODE_MODULES_DIR     then run the harness with SGAIC_LIB_HLSJS=hls.js-latch, hls.js-offset or hls.js-log
"""
import os, shutil, sys

AT = """      if (interstitial.appendInPlace) {
        interstitial.appendInPlaceStarted = true;
        if (assetItem.timelineStart) {
"""
COPIES = {'hls.js-latch': "      if (!interstitial.appendInPlace) {\n        interstitial.appendInPlace = false;\n      }\n",
          'hls.js-offset': "      if (!interstitial.appendInPlace && assetItem.timelineStart) {\n        playerConfig.timelineOffset = assetItem.timelineStart;\n      }\n"}

W = "window.ev && window.ev('hlslog', "
LOG = [   # (text of hls.js 1.7.5, replacement)
    (AT, "      " + W + "'create', {id: interstitial.identifier, inPlace: interstitial.appendInPlace, timelineStart: assetItem.timelineStart, primaryEnd: primary.latestLevelDetails ? primary.latestLevelDetails.edge : null});\n" + AT),
    ("        _this.playerQueue.forEach(function (player) {\n          if (player.interstitial.appendInPlace) {\n",
     "        _this.playerQueue.forEach(function (player) {\n          if (player.__mm !== player.interstitial.appendInPlace) {\n            player.__mm = player.interstitial.appendInPlace;\n            "
     + W + "'decision', {id: player.interstitial.identifier, asset: player.assetId, inPlace: player.__mm, offset: player.timelineOffset});\n          }\n          if (player.interstitial.appendInPlace) {\n"),
    ("                player.timelineOffset = timelineStart;\n              } catch (e) {\n",
     "                player.timelineOffset = timelineStart;\n                " + W + "'offset-set', {asset: player.assetId, offset: player.timelineOffset});\n              } catch (e) {\n"
     "                if (!player.__mmr) {\n                  player.__mmr = 1;\n                  " + W + "'offset-refused', {asset: player.assetId, offset: player.timelineOffset, wanted: timelineStart, error: String(e)});\n                }\n"),
    ("      var detachedMediaSource = (_this$detachedData = this.detachedData)",
     "      if (isAssetPlayer) {\n        " + W + "'attach', {asset: player.assetId, inPlace: appendInPlace, offset: player.timelineOffset, timelineStart: player.assetItem.timelineStart});\n      }\n"
     "      var detachedMediaSource = (_this$detachedData = this.detachedData)"),
]

root = sys.argv[1]
for name, change in [*COPIES.items(), ('hls.js-log', None)]:
    dst = os.path.join(root, name)
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(os.path.join(root, 'hls.js'), dst)
    f = os.path.join(dst, 'dist', 'hls.js')
    t = open(f).read()
    assert t.count(AT) == 1, 'not hls.js 1.7.5?'
    if change:
        t = t.replace(AT, change + AT)
    for old, new in [] if change else LOG:
        assert t.count(old) == 1, old
        t = t.replace(old, new)
    open(f, 'w').write(t)
    print(f'{dst} written')
