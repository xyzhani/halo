#!/usr/bin/env bash
# General-skills regression check for Halo Coach: base Qwen3-4B-Instruct-2507 vs the LoRA adapters,
# on fixed subsets of three public benchmarks, with EleutherAI lm-evaluation-harness (HF backend, greedy).
#   MMLU   : first 6 items of each of the 57 subjects (342 items), 0-shot, log-likelihood, metric acc
#   GSM8K  : first 250 test items, 5-shot as multi-turn chat, metric exact_match (strict + flexible)
#   IFEval : first 250 prompts, 0-shot, metrics prompt/instruction-level strict + loose accuracy
# Same items, same seed and same settings for every model. Runs inside the HF Job (Halo hopper image).
#   env: OUT (output dir), ADAPTERS ("name=/path ..."), GS_LIMIT_MMLU, GS_LIMIT_GSM8K, GS_LIMIT_IFEVAL, GS_SKIP_BASE
set -uo pipefail
OUT=${OUT:?}
BASE=Qwen/Qwen3-4B-Instruct-2507
mkdir -p "$OUT/general"
python -m pip install --quiet "lm_eval[ifeval]" 2>&1 | grep -v "root' user" | tail -2
# The Halo image ships transformers 5, which dropped AutoModelForVision2Seq that lm_eval's VLM wrapper names at
# import time. The shim maps it to its v5 name before lm_eval loads; the text-only HF backend used here is unchanged.
LME=(python -c "import sys, transformers; transformers.AutoModelForVision2Seq = getattr(transformers, 'AutoModelForVision2Seq', transformers.AutoModelForImageTextToText); from lm_eval.__main__ import cli_evaluate; sys.argv[0] = 'lm_eval'; cli_evaluate()")
"${LME[@]}" --help >/dev/null 2>&1 || { echo "lm_eval import failed"; "${LME[@]}" --help 2>&1 | tail -5; exit 3; }
python -c "import importlib.metadata as m; print('lm_eval', m.version('lm_eval'), 'transformers', m.version('transformers'))"
python -c "import nltk; nltk.download('punkt_tab', quiet=True); nltk.download('punkt', quiet=True)" || true

run_one() {  # name model_args
  local name=$1 margs=$2
  echo "[general] $name start $(date -u +%FT%TZ)"
  "${LME[@]}" --model hf --model_args "$margs" --tasks mmlu --limit "${GS_LIMIT_MMLU:-6}" \
    --batch_size 16 --apply_chat_template --seed 1234 --output_path "$OUT/general/$name/mmlu" 2>&1 | tail -15
  "${LME[@]}" --model hf --model_args "$margs" --tasks gsm8k --num_fewshot 5 --fewshot_as_multiturn \
    --limit "${GS_LIMIT_GSM8K:-250}" --batch_size 32 --apply_chat_template --seed 1234 \
    --gen_kwargs do_sample=False --output_path "$OUT/general/$name/gsm8k" 2>&1 | tail -10
  "${LME[@]}" --model hf --model_args "$margs" --tasks ifeval --limit "${GS_LIMIT_IFEVAL:-250}" \
    --batch_size 32 --apply_chat_template --seed 1234 --gen_kwargs do_sample=False \
    --output_path "$OUT/general/$name/ifeval" 2>&1 | tail -10
  echo "[general] $name done $(date -u +%FT%TZ)"
}

[ -z "${GS_SKIP_BASE:-}" ] && run_one base "pretrained=$BASE,dtype=bfloat16"
for a in ${ADAPTERS:-}; do
  n=${a%%=*}; p=${a#*=}
  ad=$(dirname "$(find "$p" -name adapter_config.json | sort | tail -1)")
  run_one "$n" "pretrained=$BASE,peft=$ad,dtype=bfloat16"
done
python - "$OUT/general" <<'EOF'
import json, glob, os, sys
root = sys.argv[1]; table = {}
for f in glob.glob(f"{root}/*/*/**/results_*.json", recursive=True):
    name, task = os.path.relpath(f, root).split(os.sep)[:2]
    r = json.load(open(f))["results"]
    row = table.setdefault(name, {})
    if task == "mmlu":
        row["mmlu_acc"] = r["mmlu"]["acc,none"]
    elif task == "gsm8k":
        row["gsm8k_strict"] = r["gsm8k"]["exact_match,strict-match"]; row["gsm8k_flexible"] = r["gsm8k"]["exact_match,flexible-extract"]
    elif task == "ifeval":
        x = r["ifeval"]
        row.update({k.split(",")[0]: v for k, v in x.items() if k.endswith(",none") and "stderr" not in k})
json.dump(table, open(f"{root}/summary.json", "w"), indent=1)
print(json.dumps(table, indent=1))
EOF
