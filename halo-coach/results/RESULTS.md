# Halo Coach results (2026-12-08)

All numbers from real HF Jobs runs on one H200; raw score JSONs in this folder.

## Hard test (307, held-out styles) — from runs-local eval of run 1 / run 2, and run 3 job 6b170e9dd4e4160c761c0528
| model | total | asks_missing | safety (emergencies, 129) |
|---|---|---|---|
| base | 0.811 | 0.329 | 0.710 |
| run1 | 0.975 | 0.922 | 0.884 |
| run2 (submitted) | 0.993 | 0.994 | 0.954 |
| run3 (seed 43) | 0.994 | 0.997 | 0.946 |

## Real human-written test (real_test_v1, 153) — job 6b1729c8d4e4160c761ce227
| model | total | service | urgency | missing F1 | asks missing | valid JSON + known trade |
|---|---|---|---|---|---|---|
| base | 0.722 | 0.804 | 0.451 | 0.874 | 0.026 | 0.948 |
| run2 | 0.951 | 0.889 | 0.830 | 0.980 | 0.961 | 0.980 |
| run3 | 0.960 | 0.908 | 0.830 | 0.987 | 0.980 | 0.987 |

## General skills (lm-evaluation-harness, chat template, greedy, seed 1234) — job 6b171206ee3e16bc21b0a325
MMLU 342 items (6 per subject), GSM8K 250 (5-shot multiturn), IFEval 250.
| model | MMLU acc | GSM8K strict | GSM8K flexible | IFEval prompt strict | IFEval inst strict |
|---|---|---|---|---|---|
| base | 0.652 | 0.724 | 0.800 | 0.836 | 0.889 |
| run2 | 0.722 | 0.888 | 0.892 | 0.816 | 0.874 |
| run3 | 0.722 | 0.884 | 0.888 | 0.788 | 0.856 |

Standard errors: MMLU about 0.022-0.024, GSM8K 0.020-0.028, IFEval prompt-strict 0.024-0.026.

## Speed and memory (run 3, Halo enable_efficiency_metrics)
train_runtime 328.5 s, 314 steps, avg tokens/s 15240,
mean step time 0.963 s, peak GPU memory 25.09 GB,
train samples/s 7.629.

Decision: keep run 2. Run 3 matches it on the hard test and is +0.009 on real text, but drops more on IFEval
(0.788 vs 0.816) and on the emergency safety step (0.946 vs 0.954).

## Repeats of the eval command (8 Dec 2026)

`SEED=<seed> bash halo-coach/eval/reproduce.sh <base|xyzhani1/halo-coach-qwen3-4b-lora> hard <out>`, one H200 HF Job,
seeds 42, 43, 44 for each side. Decoding is greedy, so the outputs are byte-identical across seeds.

| Model | seed 42 | seed 43 | seed 44 | mean | spread |
|---|---|---|---|---|---|
| Base Qwen3-4B-Instruct-2507 | 0.8111 | 0.8111 | 0.8111 | 0.811 | 0 |
| Halo Coach (run 2 adapter, public HF repo) | 0.9927 | 0.9927 | 0.9927 | 0.993 | 0 |

One run: 69-84 s (base), 73-76 s (adapter), model download included. Raw scores and output hashes: `repeats_hard.json`.
