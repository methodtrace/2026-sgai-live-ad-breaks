#!/usr/bin/env bash
# Builds the companion study's result tables from data/results and the stored traces. usage: headline.sh [OUTDIR]   (default: data/results)
# hls.js and dash.js cells come from batch cur4, Shaka's from cur7 (5.2.12 and the external source: cur6), in which Shaka has its ad container,
# Media3's from media3-full and media3-live. A later batch in the list replaces an earlier one, cell by cell.
set -eu; PY="${PYTHON:-python3}"
cd "$(dirname "$0")/../.."
d=data/results; out="${1:-$d}"
runs=()
for r in media3-full media3-live cur4-old cur4-noinplace cur4 cur4-ext-old cur4-ext apple-sample cur6-shaka5212 cur7-shaka539 cur7-shaka540 cur6-ext-old cur6-ext; do
  [ -d "$d/$r" ] && runs+=("$d/$r"); done
"$PY" code/analysis/tables.py --out "$out/headline-hls" --rows hls --cols hlsjs:1.7.5,~hlsjs-noinplace:1.7.5,~hlsjs:1.7.3,shaka:5.4.0,~shaka:5.3.9,media3:1.11.1 "${runs[@]}"
"$PY" code/analysis/tables.py --out "$out/headline-dash" --rows dash --cols shaka:5.4.0,~shaka:5.3.9,~shaka:5.2.12,dashjs-pr4868:pr4868-5.1.0 "${runs[@]}"
r=data/runs
"$PY" code/analysis/check_checks.py --out "$out/check_checks.csv" $r/cur4::hlsjs,dashjs-pr4868 $r/cur4-noinplace $r/cur7-shaka540 >/dev/null
plan="plan=$r/cur4::hlsjs plan=$r/cur4-noinplace plan=$r/cur7-shaka540 plan=$r/media3-full:v- plan=$r/media3-live:l-"
proxy="proxy-late=$r/cur4-ext::hlsjs,hlsjs-noinplace proxy-late=$r/cur6-ext proxy-early=$r/cur4-ext-phase06::hlsjs,hlsjs-noinplace proxy-early=$r/cur6-ext-phase06 proxy-boundary=$r/cur7-ext-boundary"
"$PY" code/analysis/counting_rules.py --out "$out/counting_rules.csv" --instances "$out/counting_rules_instances.csv" $plan $proxy phase=$r/cur4-phase late=$r/cur7-hlsjs-controls:l-uri-late
"$PY" code/analysis/event_oracle.py --out "$out/event_oracle.csv" --runs "$out/event_oracle_runs.csv" $plan $proxy phase=$r/cur4-phase
"$PY" code/analysis/tag_lead.py --out "$out/tag_lead.csv" $r/cur4:l-uri:hlsjs $r/cur4-phase $r/cur4-ext::hlsjs $r/cur4-ext-phase06::hlsjs $r/cur7-ext-boundary::hlsjs $r/cur7-hlsjs-controls:l-
"$PY" code/analysis/start_lag.py --out "$out/start_lag.csv" hlsjs=$r/cur4::hlsjs hlsjs=$r/cur4-noinplace shaka=$r/cur7-shaka540 media3=$r/media3-full:v- media3=$r/media3-live:l-
"$PY" code/analysis/sampling_gap.py --out "$out/sampling_gap.csv" $r/media3-full:v- $r/media3-live:l- $r/cur4-old::hlsjs $r/cur4-noinplace $r/cur4::hlsjs,dashjs-pr4868 \
  $r/cur4-ext::hlsjs,hlsjs-noinplace $r/cur4-ext-old::hlsjs $r/apple-sample $r/cur6-shaka5212 $r/cur7-shaka539 $r/cur7-shaka540 $r/cur6-ext $r/cur6-ext-old
