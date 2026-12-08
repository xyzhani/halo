#!/usr/bin/env bash
# Score one model on a Halo Coach eval set: greedy generations (halo-coach/train/gen_eval.py), then the
# auto-scorer (halo-coach/eval/score.py). Public model and data only; no token, nothing uploaded, nothing installed.
#   bash halo-coach/eval/reproduce.sh [base|<adapter path or HF repo>] [hard|val|real] [out_dir]
#   bash halo-coach/eval/reproduce.sh base hard /tmp/hc-eval
#   bash halo-coach/eval/reproduce.sh xyzhani1/halo-coach-qwen3-4b-lora hard /tmp/hc-eval
# SEED env (default 42) is passed to gen_eval.py; decoding is greedy, so seeds 42/43/44 give the same outputs.
# Prints the score JSON; the headline is "total" (mean of 9 checks), the emergency safety line is reported apart.
set -euo pipefail
MODEL=${1:-xyzhani1/halo-coach-qwen3-4b-lora}
SET=${2:-hard}
OUT=${3:-/tmp/halo-coach-eval}
HERE=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$OUT"
case "$SET" in
  hard) LEADS="$HERE/data/hard_test_v1/leads.jsonl" ;;
  real) LEADS="$HERE/data/real_test_v1/leads.jsonl" ;;
  val)  python - "$HERE" "$OUT/val.jsonl" <<'EOF'
import json, sys
here, out = sys.argv[1], sys.argv[2]
ids = {json.loads(l)["id"] for l in open(f"{here}/data/train_v1/val.jsonl") if l.strip()}
with open(out, "w") as g:
    for l in open(f"{here}/data/train_v1/leads.jsonl"):
        if json.loads(l)["id"] in ids:
            g.write(l)
EOF
        LEADS="$OUT/val.jsonl" ;;
  *) echo "unknown set $SET"; exit 2 ;;
esac
ARGS=()
if [ "$MODEL" != base ]; then
  if [ -d "$MODEL" ]; then AD="$MODEL"; else
    AD="$OUT/adapter"; python -c "from huggingface_hub import snapshot_download as s; s('$MODEL', local_dir='$AD')" >/dev/null
  fi
  ARGS=(--adapter "$AD")
fi
TAG=$( [ "$MODEL" = base ] && echo base || echo lora )
python "$HERE/train/gen_eval.py" --leads "$LEADS" --system "$HERE/teacher/student_system.txt" \
  --out "$OUT/${SET}_${TAG}_outputs.jsonl" "${ARGS[@]}"
python "$HERE/eval/score.py" --leads "$LEADS" --outputs "$OUT/${SET}_${TAG}_outputs.jsonl" \
  --details "$OUT/${SET}_${TAG}_details.jsonl" | tee "$OUT/${SET}_${TAG}_score.json"
