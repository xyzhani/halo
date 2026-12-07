# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-hf
- Model: Qwen/Qwen3-4B-Instruct-2507
- Category (optimization tracks): n/a
- Reference row (optimization tracks): n/a
- Best-use tracks: lovable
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
bf16, one H200, training seed 42.

## How to reproduce

```bash
bash halo-coach/eval/reproduce.sh xyzhani1/halo-coach-qwen3-4b-lora hard /tmp/halo-coach-eval
```

One GPU (measured on H200). `base` in place of the repo id scores the base model.

## What it builds on

Halo (whitecircle/halo) and its Qwen3-4B LoRA example config; Qwen/Qwen3-4B-Instruct-2507.

## Limits

All training data is synthetic, so the in-distribution validation score is flattered; the hard test uses a
different generator and styles. Labels on LLM-written sets come from two agreeing models, not humans. The model
drafts replies for a person to send and knows nothing about a real business. English, US-style home services only.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: <!-- @github-handle, YYYY-MM-DD -->
