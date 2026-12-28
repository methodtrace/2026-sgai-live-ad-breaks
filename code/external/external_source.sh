#!/usr/bin/env bash
# A live HLS Interstitials source that is independent of code/hlsgen: Eyevinn's sgai-ad-proxy (pinned commit) in front of an ffmpeg live origin.
# It inserts one 10 s ad every 30 s, counted from the moment the proxy starts, so the start time sets where the breaks fall in a segment.
# usage: external_source.sh start | stop      files go to .local-data/external; needs cargo, protoc, OpenSSL, ffmpeg, git and curl
# Stream: http://localhost:3333/origin/master.m3u8      then: matrix.py --only ext-live --ext-url <stream>
set -eu
here="$(cd "$(dirname "$0")" && pwd)"; w="$here/../../.local-data/external"; mkdir -p "$w"; cd "$w"
stop() { for n in proxy web ffmpeg; do if [ -f $n.pid ]; then kill "$(cat $n.pid)" 2>/dev/null || true; rm -f $n.pid; fi; done; }
wait_http() { local i=0; until curl -sf -o /dev/null "$1"; do i=$((i+1)); [ $i -lt 40 ] || { echo "no answer from $1"; exit 1; }; sleep 1; done; }
case "${1:-}" in stop) stop; exit 0 ;; start) ;; *) echo "usage: external_source.sh start|stop"; exit 2 ;; esac
stop
[ -d sgai-ad-proxy ] || git clone -q https://github.com/Eyevinn/sgai-ad-proxy.git
( cd sgai-ad-proxy && git checkout -q 665950f && cargo build -q --release )
rm -rf ad origin; mkdir ad origin
enc="-c:v libx264 -preset veryfast -g 60 -keyint_min 60 -sc_threshold 0 -b:v 300k -pix_fmt yuv420p -c:a aac -b:a 64k -f hls -hls_time 2 -hls_segment_type fmp4 -hls_fmp4_init_filename init.mp4"
( cd ad && ffmpeg -nostdin -loglevel error -f lavfi -i "color=c=0x8b1a1a:s=640x360:r=30:d=10" -f lavfi -i "sine=frequency=600:sample_rate=48000:d=10" $enc \
    -hls_playlist_type vod -hls_segment_filename 'seg%d.m4s' ad.m3u8 )
cat > vast.xml <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<VAST version="4.0"><Ad id="ext-a" sequence="1"><InLine><AdSystem>static test</AdSystem><AdTitle>EXT-AD</AdTitle>
<Impression><![CDATA[http://localhost:8001/beacon/impression]]></Impression>
<Creatives><Creative id="ext-ad-10s"><Linear><Duration>00:00:10</Duration><MediaFiles>
<MediaFile delivery="progressive" type="video/mp4" width="640" height="360"><![CDATA[http://localhost:8001/ad/placeholder.mp4]]></MediaFile>
</MediaFiles></Linear></Creative></Creatives></InLine></Ad></VAST>
XML
nohup ffmpeg -nostdin -loglevel error -re -f lavfi -i "color=c=0x303030:s=640x360:r=30" -f lavfi -i "sine=frequency=1000:sample_rate=48000" -tune zerolatency $enc \
  -hls_list_size 15 -hls_flags program_date_time+delete_segments+independent_segments -hls_segment_filename 'origin/seg%d.m4s' -master_pl_name master.m3u8 origin/media.m3u8 > ffmpeg.log 2>&1 & echo $! > ffmpeg.pid
nohup python3 "$here/cors_http.py" 8001 "$w" > web.log 2>&1 & echo $! > web.pid
wait_http http://localhost:8001/origin/master.m3u8; sleep 20      # the origin fills its playlist window before the proxy reads it
nohup sgai-ad-proxy/target/release/ad_proxy 127.0.0.1 3333 "http://localhost:8001/vast.xml?dur=[template.duration]" http://localhost:8001/origin/master.m3u8 \
  --ad-insertion-mode static --default-ad-duration 10 --default-repeating-cycle 30 --test-asset-url http://localhost:8001/ad/ad.m3u8 > proxy.log 2>&1 & echo $! > proxy.pid
wait_http http://localhost:3333/origin/master.m3u8; echo "http://localhost:3333/origin/master.m3u8"
