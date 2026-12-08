#!/usr/bin/env bash
# Runs INSIDE the HF Job (Halo hopper image). The private bucket xyzhani1/halo-coach-runs is mounted
# read-write at /mnt/runs; inputs live under /mnt/runs/inputs/<code_tag>, outputs go to /mnt/runs/<run_name>.
# No Hugging Face token is present or needed in the job: the bucket mount is handled by the platform
# and the base model is public.
#   env: RUN_NAME, CODE_TAG
#        CONFIG     (default halo-coach/train/sft-qwen3-4b-halo-coach-lora.yaml)
#        TRAIN_SET  (train_v1 default; train_v2 = train_v1 + data/train_v2_extra/train.jsonl)
#        SKIP_TRAIN (eval-only job)
#        EVAL_SETS  (default "val"; space list from: val hard real)
#        ADAPTERS   (extra adapters to score: space list name=/mnt/runs/<run>/model)
#        MAX_STEPS, EVAL_N, SKIP_BASE_EVAL (optional)
set -uo pipefail
IN=/mnt/runs/inputs/${CODE_TAG}
OUT=/mnt/runs/${RUN_NAME}
mkdir -p "$OUT"
exec > >(tee -a "$OUT/job.log") 2>&1
echo "[halo-coach] start $(date -u +%FT%TZ) run=$RUN_NAME code=$CODE_TAG job=${HF_JOB_ID:-?}"
nvidia-smi --query-gpu=name,memory.total --format=csv | tee "$OUT/gpu.txt"

W=/tmp/work
mkdir -p "$W"
tar -xzf "$IN/code.tgz" -C "$W"
cd "$W"
CONFIG=${CONFIG:-halo-coach/train/sft-qwen3-4b-halo-coach-lora.yaml}
TRAIN_SET=${TRAIN_SET:-train_v1}
mkdir -p /tmp/halo-coach-data /tmp/evalsets
cat halo-coach/data/train_v1/train.part1.jsonl halo-coach/data/train_v1/train.part2.jsonl > /tmp/halo-coach-data/train.jsonl
if [ "$TRAIN_SET" = "train_v2" ]; then
  cat halo-coach/data/train_v2_extra/train.jsonl >> /tmp/halo-coach-data/train.jsonl
fi
python - <<'EOF'
import json
with open("halo-coach/data/train_v1/val.jsonl") as f:
    ids = {json.loads(l)["id"] for l in f if l.strip()}
with open("halo-coach/data/train_v1/leads.jsonl") as f, open("/tmp/evalsets/val.jsonl", "w") as g:
    n = 0
    for l in f:
        r = json.loads(l)
        if r["id"] in ids:
            g.write(l); n += 1
print("val leads", n)
EOF
[ -f halo-coach/data/hard_test_v1/leads.jsonl ] && cp halo-coach/data/hard_test_v1/leads.jsonl /tmp/evalsets/hard.jsonl
[ -f halo-coach/data/real_test_v1/leads.jsonl ] && cp halo-coach/data/real_test_v1/leads.jsonl /tmp/evalsets/real.jsonl
wc -l /tmp/halo-coach-data/train.jsonl /tmp/evalsets/*.jsonl
export PYTHONPATH="$W:${PYTHONPATH:-}"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

if [ -n "${REPEATS:-}" ]; then   # repeat the public eval_command: base and the public adapter, seeds 42 43 44
  mkdir -p "$OUT/repeats"
  for M in base xyzhani1/halo-coach-qwen3-4b-lora; do
    T=$( [ "$M" = base ] && echo base || echo lora )
    for SD in ${REPEAT_SEEDS:-42 43 44}; do
      D=/tmp/rep_${T}_${SD}; rm -rf "$D"
      S0=$(date +%s)
      SEED=$SD bash halo-coach/eval/reproduce.sh "$M" hard "$D" > "$OUT/repeats/${T}_seed${SD}_score.json"
      RC=$?; S1=$(date +%s)
      cp "$D"/hard_${T}_outputs.jsonl "$OUT/repeats/${T}_seed${SD}_outputs.jsonl" 2>/dev/null || true
      echo "{\"model\": \"$T\", \"seed\": $SD, \"exit\": $RC, \"seconds\": $((S1-S0))}" >> "$OUT/repeats/timings.jsonl"
      echo "== repeat $T seed $SD rc=$RC $((S1-S0))s"; cat "$OUT/repeats/${T}_seed${SD}_score.json"
    done
  done
  echo "[halo-coach] repeats done $(date -u +%FT%TZ)"; exit 0
fi

if [ -n "${GENERAL_SKILLS:-}" ]; then   # general-skills regression job only (eval/general_skills.sh)
  OUT="$OUT" ADAPTERS="${ADAPTERS:-}" bash halo-coach/eval/general_skills.sh
  echo "[halo-coach] general done exit=$? $(date -u +%FT%TZ)"; exit 0
fi

declare -A AD=()
if [ -z "${SKIP_TRAIN:-}" ]; then
  EXTRA=()
  if [ -n "${MAX_STEPS:-}" ]; then EXTRA+=(--max_steps="$MAX_STEPS" --eval_steps=2 --save_strategy=steps --save_steps="$MAX_STEPS"); fi
  echo "[halo-coach] train start $(date -u +%FT%TZ) config=$CONFIG set=$TRAIN_SET"
  python scripts/training/sft.py "$CONFIG" "${EXTRA[@]}"
  TRC=$?
  echo "[halo-coach] train exit=$TRC $(date -u +%FT%TZ)"
  ODIR=$(python -c "import yaml;print(yaml.safe_load(open('$CONFIG'))['output_dir'])")
  mkdir -p "$OUT/model"
  cp -r "$ODIR"/. "$OUT/model/" 2>/dev/null || true
  find "$OUT/model" -maxdepth 3 -type f | head -50
  if [ $TRC -ne 0 ]; then echo "[halo-coach] training failed"; exit $TRC; fi
  AD[lora]="$OUT/model"
fi
for a in ${ADAPTERS:-}; do AD[${a%%=*}]="${a#*=}"; done

for S in ${EVAL_SETS:-val}; do
  LEADS=/tmp/evalsets/$S.jsonl
  [ -f "$LEADS" ] || { echo "no eval set $S"; continue; }
  if [ -n "${EVAL_N:-}" ]; then head -n "$EVAL_N" "$LEADS" > "$LEADS.n"; mv "$LEADS.n" "$LEADS"; fi
  mkdir -p "$OUT/eval/$S"
  if [ -z "${SKIP_BASE_EVAL:-}" ]; then
    python halo-coach/train/gen_eval.py --leads "$LEADS" --system halo-coach/teacher/student_system.txt \
      --out "$OUT/eval/$S/base_outputs.jsonl"
  fi
  for m in "${!AD[@]}"; do
    python halo-coach/train/gen_eval.py --leads "$LEADS" --system halo-coach/teacher/student_system.txt \
      --out "$OUT/eval/$S/${m}_outputs.jsonl" --adapter "${AD[$m]}"
  done
  for f in "$OUT/eval/$S"/*_outputs.jsonl; do
    [ -f "$f" ] || continue
    m=$(basename "$f" _outputs.jsonl)
    python halo-coach/eval/score.py --leads "$LEADS" --outputs "$f" --details "$OUT/eval/$S/${m}_details.jsonl" \
      > "$OUT/eval/$S/${m}_score.json"
    echo "== $S / $m"; cat "$OUT/eval/$S/${m}_score.json"
  done
done
echo "[halo-coach] done $(date -u +%FT%TZ)"
