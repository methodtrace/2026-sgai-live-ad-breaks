#!/usr/bin/env bash
# Build the test content: one 120 s primary asset and three ad creatives, each a DASH isoff-live
# VoD asset (2 s CMAF segments, separate audio and video, SegmentTemplate $Number$). The same files serve
# Livesim2 (DASH live and SGAI) and the HLS generator (HLS playlists over the same segments).
# Ad lengths are multiples of 8 s so that 48 kHz AAC (1024-sample frames) ends on a frame boundary, which
# Livesim2 requires (constant sample duration). Every frame carries its asset name and media time, so a screenshot shows what a player is presenting.
# usage: make_content.sh <out vodroot>      (ffmpeg 6.1, libx264, aac)
set -euo pipefail
OUT=${1:?vodroot}; mkdir -p "$OUT/ads"
FONT=$(fc-match -f '%{file}' monospace 2>/dev/null || true)
mk() { # name seconds background label tone_hz dir
  local name=$1 secs=$2 bg=$3 label=$4 hz=$5 dir=$6
  mkdir -p "$dir/$name"
  ffmpeg -nostdin -loglevel error -y \
    -f lavfi -i "color=c=${bg}:s=640x360:r=30:d=${secs}" \
    -f lavfi -i "sine=frequency=${hz}:sample_rate=48000:duration=${secs}" \
    -vf "drawtext=fontfile=${FONT}:text='${label}  %{pts\\:hms}':fontsize=40:fontcolor=white:x=40:y=150:box=1:boxcolor=black@0.6" \
    -c:v libx264 -preset veryfast -profile:v high -level 3.0 -pix_fmt yuv420p -b:v 300k -maxrate 300k -bufsize 600k \
    -g 60 -keyint_min 60 -sc_threshold 0 -bf 0 -flags +bitexact -fflags +bitexact \
    -c:a aac -b:a 64k -ac 2 \
    -map 0:v -map 1:a -f dash -seg_duration 2 -use_template 1 -use_timeline 0 \
    -init_seg_name 'init-$RepresentationID$.mp4' -media_seg_name 'chunk-$RepresentationID$-$Number$.m4s' \
    -adaptation_sets "id=0,streams=v id=1,streams=a" \
    "$dir/$name/manifest.mpd"
  # Livesim2 reads SegmentTemplate only at AdaptationSet level: move it up from each Representation.
  python3 - "$dir/$name/manifest.mpd" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
def lift(m):
    aset, rep = m.group(1), m.group(2)
    st = re.search(r'\s*<SegmentTemplate[^>]*>\s*</SegmentTemplate>', rep)
    rep = rep.replace(st.group(0), '')
    return aset + '\n\t\t\t' + st.group(0).strip() + rep
s = re.sub(r'(<AdaptationSet[^>]*>)(.*?</Representation>)', lift, s, flags=re.S)
# Give the Period an explicit duration (as GPAC and most packagers write it). Shaka 5.2.12 rejects a
# Livesim2 List MPD whose imported MPD has no Period@duration.
dur = re.search(r'mediaPresentationDuration="([^"]+)"', s).group(1)
s = s.replace('<Period id="0" start="PT0.0S">', f'<Period id="0" start="PT0.0S" duration="{dur}">')
# ISO/IEC 23009-1:2026 does not allow ServiceDescription in an imported MPD, and FFmpeg writes an empty one.
if '/ads/' in p or '/extra/' in p:
    s = re.sub(r'\s*<ServiceDescription[^>]*>\s*</ServiceDescription>', '', s)
open(p, 'w').write(s)
PY
}
mk primary_main 120 0x303030 MAIN  1000 "$OUT"
mk ad_a         8 0x8b1a1a 'AD-A'  600 "$OUT/ads"
mk ad_b         8 0x1a3a8b 'AD-B'  800 "$OUT/ads"
mk ad_long     32 0x1a6b2a 'AD-LONG' 400 "$OUT/ads"
cat > "$OUT/ads/ads.json" <<'J'
{
  "ad_a":    { "title": "ad A (8 s)",  "interests": ["travel"] },
  "ad_b":    { "title": "ad B (8 s)",  "interests": ["sailing"] },
  "ad_long": { "title": "ad long (32 s)", "interests": ["long"] }
}
J
( cd "$OUT" && find . -type f | sort | xargs sha256sum ) > "$OUT/SHA256SUMS"
echo "content in $OUT: $(find "$OUT" -name '*.m4s' | wc -l) segments"
