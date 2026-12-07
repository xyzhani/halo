# Halo Coach

Qwen3-4B-Instruct-2507 + LoRA, post-trained with Halo for the White Circle Halo Competition (track ft-hf, best-use
track Lovable). It reads one message to a local home-services business and returns JSON: service, urgency,
missing details and a short, safe first reply. Model: https://huggingface.co/xyzhani1/halo-coach-qwen3-4b-lora ·
Data: https://huggingface.co/datasets/xyzhani1/halo-coach-leads · App: https://halo-coach-app.lovable.app

Score a model: `bash halo-coach/eval/reproduce.sh <base|adapter|HF repo> <hard|val|real> /tmp/out`
Train (inside the Halo image): `python scripts/training/sft.py halo-coach/train/sft-qwen3-4b-halo-coach-lora-run2.yaml`
(halo-coach/train/job_entry.sh assembles the dataset and runs the evals; launch_hf_job.py runs it on HF Jobs).
General-skills check: halo-coach/eval/general_skills.sh (MMLU / GSM8K / IFEval subsets, lm-evaluation-harness).

## Files
- eval/reproduce.sh MODEL SET OUT: one-command score (base | adapter dir | HF repo; hard | val | real)
- eval/general_skills.sh: MMLU / GSM8K / IFEval subsets with lm-evaluation-harness (base + adapters), run with launch_hf_job.py --general-skills
- generator/build_real_test.py: real human-written test set from Home Improvement Stack Exchange posts (data/real_test_v1, CC BY-SA)
- results/RESULTS.md: all scores (hard, real, general skills, speed/memory) with job IDs
- SPEC.md: task, JSON schema, reply rules, trades (16 in v2)
- generator/gen_leads.py --seed N --n K [--out f.jsonl] | --stats : deterministic synthetic leads + labels (v2)
- generator/phrasebank.py: problem templates ({a|b} alternations), vague phrases, names, styles
- eval/score.py --leads L --outputs O [--details D]: auto-scoring; also reports over_ask_rate (not in total)
- eval/contamination.py --train-seeds 1000-1049 --eval-seeds 1-3: seed / exact / near-dup checks (exit 1 = fail)
- eval/run_baseline.py --seed 1 --n 100 --base-url URL --model M [--no-think]: any OpenAI-compatible endpoint; key from env HALO_EVAL_API_KEY / OPENAI_API_KEY
- teacher/prompt.md (v2), teacher/student_system.txt, teacher/gen_teacher.py: teacher replies -> SFT targets + scores + provenance
- data/pilot/: 50-lead teacher pilot (gpt-5.4-mini), run1 = prompt v1, run2 = prompt v2
- tests/test_eval.py, tests/test_generator.py (stdlib only)
Seeds plan: train seeds 1000+, eval seeds 1-3, judges can use any fresh seed.
- v2.1 (2026-12-03): ZIP-only / city-only location is NOT an address (label keeps "address" missing; reply asks for the street address); street-only counts as given. SPEC, generator, score.py ASK pattern, teacher prompt and student system updated.
- teacher/build_full.py: resumable, spend-capped full teacher build (raw.jsonl append per seed, skip done ids, stop on 429/quota/auth or cap); filters to total==1.0 and no over-ask; val = held-out seeds.
- data/train_v1/: seeds 1000-1039 x 100 = 4,000 leads, gpt-5.4-mini low reasoning, prompt v2.1. Kept 3,919 (train 3,723 seeds 1000-1037, val 196 seeds 1038-1039). See filter_report.json, scores.json, contamination.json.
