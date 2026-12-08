# Halo Coach: teaching a 4B model to answer home-service leads safely, with Halo

Every number below comes from a real run (files in the GitHub repo under
`halo-coach/results/` and the eval folders). White Circle Halo Competition, track ft-hf + Lovable best-use track.

Links
- App (Lovable): https://halo-coach-app.lovable.app
- Code: https://github.com/xyzhani/halo/tree/competition/halo-coach
- Model: https://huggingface.co/xyzhani1/halo-coach-qwen3-4b-lora
- Data: https://huggingface.co/datasets/xyzhani1/halo-coach-leads

## The problem

Small home-service businesses (plumbers, HVAC, roofers, electricians, cleaners, water-damage crews) lose jobs when
the first reply to a lead is slow or bad. A good first reply has to do a few boring things every time: work out
the trade and how urgent it is, ask only for the details that are missing (address, phone, a time), invite a
booking, give one safety step in a real emergency, and never quote a price or promise an arrival time.

Base Qwen3-4B-Instruct-2507 gets this wrong a lot. On our hard test it asks for missing details only 33% of the
time, and in emergencies it gives a safety step 71% of the time.

## What we did

1. Wrote the task as a strict spec (`halo-coach/SPEC.md`) and an automatic scorer (`eval/score.py`): 9 checks
   averaged into one score, with the emergency safety step reported on its own.
2. Built synthetic training data: 4,000 template leads (no LLM) plus 1,600 messier LLM-written leads (typos,
   slang, two problems in one message, edge emergencies). A teacher model (gpt-5.4-mini) wrote replies; only replies
   that passed the same scorer were kept: 3,723 + 788 training examples.
3. Trained a LoRA (r 64) on Qwen3-4B-Instruct-2507 with Halo's SFT script on one H200 on Hugging Face Jobs:
   2 epochs, 314 steps.
4. Tested on sets the model never saw. We used a different generator and writer model, styles that never appear in
   training, and checked for overlap. Then we checked general skills, and checked real human-written text.

## Results

Hard test: 307 leads written by gpt-5.5 in held-out styles, labels confirmed by gpt-5.4, 0 exact or near overlap
with training text.

| Model | Hard test score | Asks for missing details | Emergency safety step |
|---|---|---|---|
| Base Qwen3-4B | 0.811 | 0.329 | 0.710 |
| Run 1 (template data only) | 0.975 | 0.922 | 0.884 |
| **Run 2 (submitted)** | **0.993** | **0.994** | **0.954** |
| Run 3 (run 2 recipe, seed 43) | 0.994 | 0.997 | 0.946 |

Run 3 repeats run 2 with a new seed, and the result holds (0.993 vs 0.994).
The eval command was also run 3 times per side (seeds 42, 43, 44): base 0.811 and ours 0.993 every time, because
decoding is greedy and the outputs are identical. One run takes about 1.2 minutes on an H200.

### Real human-written messages

The training data is all synthetic, so we also tested on text real people wrote. We took 480 questions that
homeowners posted on Home Improvement Stack Exchange (public CC BY-SA dump on Hugging Face), about problems in
their own homes across all 16 trades. We used each title + body verbatim, removing only links, e-mails and
phone-like numbers. Two models (gpt-5.5 and gpt-5.4) labelled each one with the same rules. We kept only the 153
posts where both said it reads as a real job request and both agreed on trade, urgency and missing details.
None of them shares even one 8-word run with the training leads.

| Model | Real-text score (153) | Urgency right | Asks for missing details | Valid output |
|---|---|---|---|---|
| Base Qwen3-4B | 0.722 | 0.451 | 0.026 | 0.948 |
| **Run 2 (submitted)** | **0.951** | **0.830** | **0.961** | **0.980** |
| Run 3 | 0.960 | 0.830 | 0.980 | 0.987 |

The gain carries over to real text, but it is smaller than on synthetic text (0.951 vs 0.993). Urgency is the
weakest part at 0.83. Real posts are long and rambling, and "how soon" is often a judgement call. Run 2 failed 3
of the 153 posts by inventing a trade outside the list of 16 ("heating", "paving", "wooden_porch"). Only 6 of the
153 real posts are emergencies, too few to measure the safety step on real text.

### Did it forget general skills?

Base vs fine-tuned on fixed subsets (lm-evaluation-harness, chat template, greedy, seed 1234, same items for
every model): MMLU 342 questions (6 per subject), GSM8K 250 (5-shot), IFEval 250.

| Model | MMLU | GSM8K (strict) | IFEval (prompt, strict) |
|---|---|---|---|
| Base Qwen3-4B | 0.652 | 0.724 | 0.836 |
| Run 2 (submitted) | 0.722 | 0.888 | 0.816 |
| Run 3 | 0.722 | 0.884 | 0.788 |

There was no drop on MMLU or GSM8K. Both went up, most likely because the adapter makes the model answer more
cleanly in the expected format, not because it learned new facts. Instruction following (IFEval) dropped 2
points for run 2, which is within one standard error (±2.5) on 250 prompts, and 4.8 points for run 3. This is why
we kept run 2. Run 3 is a little better on real text (+0.009), but it loses more on IFEval and on the emergency
safety step.

### Speed and memory (run 3, one H200, Halo efficiency metrics on)

Training took 328.5 s for 314 steps: 15,240 tokens per second on average (Halo avg_tokens_per_second), 0.96 s per
step, peak GPU memory 25.09 GB. The whole run 2 job, training plus evals, took 574 s.

## The Lovable app: a coach for any Halo training log

The Lovable part is a free public tool. You paste or upload a Halo training log, and it draws the charts (loss,
grad norm, learning rate, token accuracy, entropy, and speed and memory when they are logged). It writes a
plain-English coach report (spikes, plateaus, still learning, possible overfitting), compares two runs, and makes
a share link. The case-study tab shows this model's real runs.

Why is the coach rule-based and not an LLM?
- Free: it costs nothing to run, for anyone.
- Private: it runs in the browser, so training logs never leave the visitor's computer.
- Honest: every number it shows is computed from the log. Nothing is guessed or made up by a model.

## Limits

- Training data is synthetic. The 1.000 on the in-distribution validation set is flattered, so read the hard test
  and the real-text test instead.
- The labels on the hard test and the real-text test come from two models that had to agree, not from people. The
  real-text set skews towards non-urgent jobs (6 emergencies of 153) and DIY-style questions.
- On real text the model sometimes invents a trade name outside the 16 it knows.
- It drafts a reply for a person to check and send. It knows nothing about a real business's prices, hours or
  area. English, US-style home services only.

## Cost

All training and evaluation ran on Hugging Face Jobs (one H200 at $5/hour). The earlier runs cost about $1.93.
This round (run 3, the general-skills check and the real-text eval) took about 70 GPU-minutes, about $6.
Data and labels were made with OpenAI models.

## Platforms used

- Halo (whitecircle/halo): all training, with its SFT script (scripts/training/sft.py) and efficiency metrics.
- Hugging Face Jobs: all training and evaluation compute, one H200 GPU ($5/hour), 5 jobs, about 68 GPU-minutes in the final round.
- Hugging Face Hub: the public model adapter and the public dataset.
- Lovable: the Halo Coach web app (https://halo-coach-app.lovable.app), built and hosted with Lovable, and this write-up page. Lovable credits only, no paid add-ons.
- OpenAI: synthetic leads, teacher replies and test labels (gpt-5.4-mini, gpt-5.5, gpt-5.4).

## Reproduce

```bash
bash halo-coach/eval/reproduce.sh xyzhani1/halo-coach-qwen3-4b-lora hard /tmp/halo-coach-eval   # or: base, and hard|val|real
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python scripts/training/sft.py halo-coach/train/sft-qwen3-4b-halo-coach-lora-run2.yaml
```

## Third-party materials

Halo (whitecircle/halo); Qwen/Qwen3-4B-Instruct-2507 (Apache-2.0); Home Improvement Stack Exchange posts via
flax-sentence-embeddings/stackexchange_title_body_jsonl (CC BY-SA, test set only); lm-evaluation-harness (MMLU,
GSM8K, IFEval); OpenAI models for synthetic data and labels.

Team lead: @xyzhani. Built by Hani, with Muse (Muse Spark, Meta) as the coding agent.
