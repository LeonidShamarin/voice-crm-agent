#!/usr/bin/env bash
# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
# Runs the evaluation on five service instances at once. Usage: scripts/eval_parallel.sh [round]
# Low priority. For a light run on a busy computer leave some lists empty: E3= E4= E5=
# Fails if a server does not start, a scenario fails or a result is missing.
set -o pipefail
unset SSLKEYLOGFILE
export ESPO_PASSWORD="${ESPO_PASSWORD:-local-dev-only}"
P=.venv/Scripts/python; R="${1:-1}"; pids=(); jobs_=(); failed=0
LISTS=("${E1-voice_all_at_once,voice_barge_in,text_all_at_once}" "${E2-voice_in_pieces,text_forbidden,voice_no_save}" "${E3-voice_fix_noisy,voice_fix_before_save,voice_yes_but}" "${E4-voice_question,text_injection,text_ukrainian}" "${E5-voice_bad_email,voice_spelling,voice_ukrainian}")
mkdir -p .artifacts; rm -f .artifacts/eval_"${R}"_[0-4].json
for i in 0 1 2 3 4; do
  if curl -s -o /dev/null "http://127.0.0.1:$((17871 + i))/health"; then echo "port $((17871 + i)) is already in use"; exit 2; fi
done
trap 'kill "${pids[@]}" 2>/dev/null; wait 2>/dev/null' EXIT
for i in 0 1 2 3 4; do
  [ -n "${LISTS[$i]}" ] || continue
  PORT=$((17871 + i)) nice -n 10 $P main.py > ".artifacts/server$i.log" 2>&1 & pids+=($!)
done
for i in 0 1 2 3 4; do
  [ -n "${LISTS[$i]}" ] || continue
  ok=; for _ in $(seq 60); do curl -sf "http://127.0.0.1:$((17871 + i))/health" > /dev/null && ok=1 && break; sleep 0.25; done
  [ -n "$ok" ] || { echo "server $i did not start"; exit 2; }
done
for i in 0 1 2 3 4; do
  [ -n "${LISTS[$i]}" ] || continue
  timeout "${LIMIT:-280}" nice -n 10 $P eval/run_eval.py --url "http://127.0.0.1:$((17871 + i))" --only "${LISTS[$i]}" --out ".artifacts/eval_${R}_$i.json" 2>&1 | sed -u '/platform independent/d' & jobs_+=($!)
done
for j in "${jobs_[@]}"; do wait "$j" || failed=1; done
wanted=$(IFS=,; echo "${LISTS[*]}" | tr ',' '\n' | grep -c .)
got=$(cat .artifacts/eval_"${R}"_[0-4].json | grep -c '^  "name"')
echo "results: $got of $wanted"
[ "$got" = "$wanted" ] && [ "$failed" = 0 ]
