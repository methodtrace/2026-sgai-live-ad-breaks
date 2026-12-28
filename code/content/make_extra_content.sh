#!/usr/bin/env bash
# Extra interstitial assets for the heterogeneous-ad cases, outside the
# Livesim2 ad catalog (<vodroot>/ads) so that the SGAI cases are unchanged:
#   extra/ad_hd  8 s, 1280x720 (the primary is 640x360), olive, with audio
#   extra/ad_vo  8 s, 640x360, purple, video only (the primary has audio)
# Same encoder settings as make_content.sh otherwise. usage: make_extra_content.sh <vodroot>
set -euo pipefail
OUT=${1:?vodroot}; mkdir -p "$OUT/extra"
FONT=$(fc-match -f '%{file}' monospace 2>/dev/null || true)
mk() { # name size background label tone_hz(0 = no audio) level
  local name=$1 size=$2 bg=$3 label=$4 hz=$5 level=$6 d="$OUT/extra/$1"
  mkdir -p "$d"
  local ain=() amap=() aenc=() asets="id=0,streams=v"
  if [ "$hz" != 0 ]; then ain=(-f lavfi -i "sine=frequency=${hz}:sample_rate=48000:duration=8"); amap=(-map 1:a); aenc=(-c:a aac -b:a 64k -ac 2); asets="id=0,streams=v id=1,streams=a"; fi
  ffmpeg -nostdin -loglevel error -y -f lavfi -i "color=c=${bg}:s=${size}:r=30:d=8" "${ain[@]}" \
    -vf "drawtext=fontfile=${FONT}:text='${label}  %{pts\\:hms}':fontsize=40:fontcolor=white:x=40:y=150:box=1:boxcolor=black@0.6" \
    -c:v libx264 -preset veryfast -profile:v high -level "$level" -pix_fmt yuv420p -b:v 600k -maxrate 600k -bufsize 1200k \
    -g 60 -keyint_min 60 -sc_threshold 0 -bf 0 -flags +bitexact -fflags +bitexact "${aenc[@]}" \
    -map 0:v "${amap[@]}" -f dash -seg_duration 2 -use_template 1 -use_timeline 0 \
    -init_seg_name 'init-$RepresentationID$.mp4' -media_seg_name 'chunk-$RepresentationID$-$Number$.m4s' \
    -adaptation_sets "$asets" "$d/manifest.mpd"
}
mk ad_hd 1280x720 0x8b8b1a 'AD-HD' 700 3.1
mk ad_vo 640x360  0x6b1a8b 'AD-VO' 0   3.0
echo "extra content in $OUT/extra: $(find "$OUT/extra" -name '*.m4s' | wc -l) segments"
