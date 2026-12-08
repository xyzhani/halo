# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-hf
- Model: Qwen/Qwen3-4B-Instruct-2507
- Category (optimization tracks): n/a
- Reference row (optimization tracks): n/a
- Best-use tracks: lovable (Halo Coach web app, https://halo-coach-app.lovable.app; see "Platforms used" in the write-up, `halo-coach/WRITEUP.md`)
- Team lead: @xyzhani
- Branch of the public fork that holds the final code: competition

## What changed and why

Halo Coach post-trains Qwen3-4B-Instruct-2507 with Halo's SFT script (LoRA r64, one H200) to answer one incoming
message to a local home-services business with a JSON object: service, urgency, missing details and a short first
reply. The reply asks only for what is missing, invites a booking, gives one safety step in an emergency and never
quotes prices or promises arrival times. Training data is synthetic (template leads plus harder LLM-written leads)
with teacher replies kept only when they pass the same auto-scorer used for evaluation. All code is in
`halo-coach/`; Halo itself is unchanged. The Lovable app is a public coach for Halo training logs.

## Result

Lead-reply score (mean of 9 auto checks, `halo-coach/eval/score.py`) on `hard_test_v1`, 307 held-out leads
written by a different model in styles never used in training: base 0.811, Halo Coach 0.993. Greedy decoding,
bf16, one H200, training seed 42. Measured 3 times per side (eval seeds 42, 43, 44): the same score every time,
because decoding is greedy and the outputs are byte-identical (`halo-coach/results/repeats_hard.json`). One run of
the command takes about 1.2 minutes on an H200, model download included. A second training seed (run 3) scores 0.994.

Extra checks (`halo-coach/results/RESULTS.md`): on 153 real human-written posts from Home Improvement Stack
Exchange, base 0.722 vs ours 0.951. General skills, base vs ours: MMLU (342) 0.652 vs 0.722, GSM8K (250) 0.724
vs 0.888, IFEval prompt-strict (250) 0.836 vs 0.816. Training speed with Halo efficiency metrics (run 3): 15,240
tokens/s, peak GPU memory 25.09 GB.

## How to reproduce

```bash
bash halo-coach/eval/reproduce.sh xyzhani1/halo-coach-qwen3-4b-lora hard /tmp/halo-coach-eval
```

One GPU (measured on H200). `base` in place of the repo id scores the base model.

## What it builds on

Halo (whitecircle/halo) and its Qwen3-4B LoRA example config; Qwen/Qwen3-4B-Instruct-2507; Home Improvement
Stack Exchange posts via flax-sentence-embeddings/stackexchange_title_body_jsonl (CC BY-SA, real-text test only);
EleutherAI lm-evaluation-harness.

## Limits

All training data is synthetic, so the in-distribution validation score is flattered; the hard test uses a
different generator and styles. Labels on LLM-written sets come from two agreeing models, not humans. On real
human-written text the score is lower (0.951) and urgency is the weakest check (0.830); 3 of 153 real posts got a
trade outside the 16. IFEval is 2 points below base. The model drafts replies for a person to send and knows nothing about a real business. English, US-style home services only.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @xyzhani, 2026-12-08
