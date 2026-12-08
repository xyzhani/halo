"""Greedy generations for the Halo Coach eval set, base model and (optionally) a LoRA adapter.
Writes outputs.jsonl rows {"id", "output"} that eval/score.py reads.

  python halo-coach/train/gen_eval.py --leads val_leads.jsonl --system halo-coach/teacher/student_system.txt \
      --out out/base_outputs.jsonl [--adapter /path/to/adapter] [--n 196]
"""
import argparse, json, os, sys, time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen3-4B-Instruct-2507"


def user_prompt(item):
    return f"Channel: {item['channel']}\nCustomer message:\n\"\"\"\n{item['lead']}\n\"\"\""


def find_adapter(path):
    for root, _dirs, files in os.walk(path):
        if "adapter_config.json" in files:
            return root
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", required=True)
    ap.add_argument("--system", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--adapter")
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--max-new-tokens", type=int, default=320)
    ap.add_argument("--seed", type=int, default=int(os.environ.get("SEED", "42")))
    a = ap.parse_args()
    from transformers import set_seed
    set_seed(a.seed)  # decoding is greedy, so the seed should not change outputs; set anyway for reruns

    leads = [json.loads(l) for l in open(a.leads) if l.strip()]
    if a.n:
        leads = leads[: a.n]
    system = open(a.system).read().strip()
    tok = AutoTokenizer.from_pretrained(BASE)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16, device_map="cuda")
    tag = "base"
    if a.adapter:
        from peft import PeftModel
        ad = find_adapter(a.adapter)
        if ad is None:
            sys.exit(f"no adapter_config.json under {a.adapter}")
        model = PeftModel.from_pretrained(model, ad)
        model = model.merge_and_unload()
        tag = "lora"
    model.eval()
    t0 = time.time()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        for i in range(0, len(leads), a.batch):
            chunk = leads[i : i + a.batch]
            texts = [
                tok.apply_chat_template(
                    [{"role": "system", "content": system}, {"role": "user", "content": user_prompt(it)}],
                    tokenize=False, add_generation_prompt=True,
                )
                for it in chunk
            ]
            enc = tok(texts, return_tensors="pt", padding=True).to("cuda")
            with torch.no_grad():
                out = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=False,
                                     pad_token_id=tok.pad_token_id or tok.eos_token_id)
            for it, seq in zip(chunk, out):
                text = tok.decode(seq[enc["input_ids"].shape[1]:], skip_special_tokens=True)
                f.write(json.dumps({"id": it["id"], "output": text, "model": tag}) + "\n")
            print(f"[gen_eval:{tag}] {min(i + a.batch, len(leads))}/{len(leads)} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
