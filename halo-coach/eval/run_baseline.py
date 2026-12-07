#!/usr/bin/env python3
"""Baseline eval harness: run a model behind any OpenAI-compatible endpoint
(vLLM / SGLang serving base Qwen3-4B, OpenRouter, OpenAI, ...) on generated
leads, then score with score.py.

Usage:
  python3 run_baseline.py --leads eval.jsonl --base-url http://localhost:8000/v1 \
      --model Qwen/Qwen3-4B --out outputs.jsonl [--no-think] [--workers 4]
  # or: python3 run_baseline.py --seed 1 --n 100 ...   (generate leads on the fly)

Key: read from env HALO_EVAL_API_KEY (or OPENAI_API_KEY); optional for local
servers. Never hardcoded, never printed. Base URL may also come from
HALO_EVAL_BASE_URL. Stops immediately on HTTP 429 / quota errors (no retry
loop). Prints the score summary plus token usage. Standard library only.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "generator"))
import score  # noqa: E402

SYSTEM = open(os.path.join(HERE, "..", "teacher", "student_system.txt")).read().strip()


class HardStop(Exception):
    pass


def user_prompt(item):
    return f"Channel: {item['channel']}\nCustomer message:\n\"\"\"\n{item['lead']}\n\"\"\""


def call(base_url, model, item, api_key=None, no_think=False, max_tokens=512, timeout=120):
    body = {"model": model, "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": user_prompt(item)}]}
    if no_think:  # Qwen3 on vLLM/SGLang: disable the thinking block
        body["chat_template_kwargs"] = {"enable_thinking": False}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions",
                                 data=json.dumps(body).encode(), headers=headers, method="POST")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read())
            return d["choices"][0]["message"].get("content") or "", d.get("usage") or {}
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code == 429 or "quota" in msg.lower():
                raise HardStop(f"HTTP {e.code}: rate limit / quota, stopping")
            if e.code in (401, 403):
                raise HardStop(f"HTTP {e.code}: auth rejected")
            if attempt == 2 or e.code < 500:
                return None, {"error": f"HTTP {e.code}"}
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 2:
                return None, {"error": str(e)[:100]}
        time.sleep(2 * (attempt + 1))


def run(leads, base_url, model, api_key=None, workers=4, no_think=False, max_tokens=512):
    outs, usage = [None] * len(leads), {"prompt_tokens": 0, "completion_tokens": 0, "errors": 0}

    def one(i):
        return i, call(base_url, model, leads[i], api_key, no_think, max_tokens)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (text, u) in ex.map(one, range(len(leads))):
            outs[i] = {"id": leads[i]["id"], "output": text}
            usage["prompt_tokens"] += u.get("prompt_tokens", 0)
            usage["completion_tokens"] += u.get("completion_tokens", 0)
            usage["errors"] += 1 if "error" in u else 0
    return outs, usage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads"); ap.add_argument("--seed", type=int); ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--base-url", default=os.environ.get("HALO_EVAL_BASE_URL"))
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default="outputs.jsonl")
    ap.add_argument("--details")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--no-think", action="store_true")
    a = ap.parse_args()
    if not a.base_url:
        ap.error("--base-url or HALO_EVAL_BASE_URL required")
    if a.leads:
        leads = score.read_jsonl(a.leads)
    elif a.seed is not None:
        from gen_leads import generate
        leads = generate(a.seed, a.n)
    else:
        ap.error("--leads or --seed required")
    key = os.environ.get("HALO_EVAL_API_KEY") or os.environ.get("OPENAI_API_KEY")
    try:
        outs, usage = run(leads, a.base_url, a.model, key, a.workers, a.no_think, a.max_tokens)
    except HardStop as e:
        print(json.dumps({"stopped": str(e)})); sys.exit(2)
    with open(a.out, "w") as f:
        for o in outs:
            f.write(json.dumps(o) + "\n")
    summary, rows = score.score_all(leads, outs)
    if a.details:
        with open(a.details, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    summary.update({"model": a.model, "usage": usage})
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
