#!/usr/bin/env python3
"""Teacher data builder: write ideal replies for generated leads with a teacher
model, assemble the training target JSON, score it, and log provenance.

Usage (pilot):
  python3 teacher/gen_teacher.py --seed 1000 --n 50 --model gpt-5.4-mini --out-dir data/pilot

Calls OpenAI through Muse's custom.openai connector (surrogate credential; the
key is never read or printed here). Stops at once on 429 / quota / auth errors.
Outputs in --out-dir:
  leads.jsonl       generator items (with labels)
  targets.jsonl     {"id", "messages": [system, user, assistant(JSON target)]}  (SFT format)
  outputs.jsonl     {"id", "output"} for eval/score.py
  scores.json       score summary; details.jsonl per-item scores
  provenance.jsonl  teacher model id, usage, timestamp per row
"""
import argparse, json, os, re, sys, time, urllib.error
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "generator"))
sys.path.insert(0, os.path.join(ROOT, "eval"))
sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.openai/bin"))
from gen_leads import generate  # noqa: E402
import score  # noqa: E402
from run_baseline import SYSTEM as STUDENT_SYSTEM, user_prompt  # noqa: E402

PROMPT = open(os.path.join(HERE, "prompt.md")).read()
T_SYSTEM = PROMPT.split("## System\n", 1)[1].split("\n## ", 1)[0].strip()
T_USER = PROMPT.split("## User (template)\n", 1)[1].split("\n## Assembly", 1)[0].strip()


def teacher_user(item):
    t = item["truth"]
    return (T_USER.replace("{service}", t["service"]).replace("{urgency}", t["urgency"])
            .replace("{missing_info_or_none}", ", ".join(t["missing_info"]) or "none")
            .replace("{given_or_none}", ", ".join(sorted(score.MISSING - set(t["missing_info"]))) or "none")
            .replace("{first_name_or_none}", t["first_name"] or "none")
            .replace("{channel}", item["channel"]).replace("{lead}", item["lead"]))


def ask(model, item, effort):
    import oa_call
    body = {"model": model, "messages": [{"role": "system", "content": T_SYSTEM},
                                         {"role": "user", "content": teacher_user(item)}],
            "max_completion_tokens": 1500}
    if effort:
        body["reasoning_effort"] = effort
    try:
        d = oa_call.call("POST", "/v1/chat/completions", body)
    except urllib.error.HTTPError as e:
        msg = e.read()[:300].decode("utf-8", "replace")
        if e.code in (401, 403, 429) or "quota" in msg.lower():
            raise SystemExit(f"HARD STOP HTTP {e.code}: {msg[:160]}")
        return None, {"error": f"HTTP {e.code}: {msg[:160]}"}, None
    text = (d["choices"][0]["message"].get("content") or "").strip().strip('"').strip()
    text = re.sub(r"\s+", " ", text)
    return text, d.get("usage") or {}, d.get("model")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--model", default="gpt-5.4-mini")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    leads = generate(a.seed, a.n)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(lambda it: ask(a.model, it, a.effort), leads))
    outs, targets, prov = [], [], []
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0, "errors": 0}
    for it, (reply, u, model_id) in zip(leads, res):
        t = it["truth"]
        if reply is None:
            usage["errors"] += 1
            outs.append({"id": it["id"], "output": None})
            continue
        target = json.dumps({"service": t["service"], "urgency": t["urgency"],
                             "missing_info": t["missing_info"], "reply": reply})
        outs.append({"id": it["id"], "output": target})
        targets.append({"id": it["id"], "messages": [
            {"role": "system", "content": STUDENT_SYSTEM},
            {"role": "user", "content": user_prompt(it)},
            {"role": "assistant", "content": target}]})
        usage["prompt_tokens"] += u.get("prompt_tokens", 0)
        usage["completion_tokens"] += u.get("completion_tokens", 0)
        usage["reasoning_tokens"] += (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        prov.append({"id": it["id"], "teacher_model": model_id, "requested_model": a.model,
                     "reasoning_effort": a.effort, "usage": u, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    summary, rows = score.score_all(leads, outs)
    summary["usage"] = usage
    summary["teacher_model"] = sorted({p["teacher_model"] for p in prov if p["teacher_model"]})
    summary["kept_at_1.0"] = sum(1 for r in rows if r["total"] == 1.0)
    summary["kept_clean"] = sum(1 for r in rows if r["total"] == 1.0 and not r["over_ask"])
    w = lambda name, recs: open(os.path.join(a.out_dir, name), "w").write(
        "".join(json.dumps(r) + "\n" for r in recs))
    w("leads.jsonl", leads); w("targets.jsonl", targets); w("outputs.jsonl", outs)
    w("details.jsonl", rows); w("provenance.jsonl", prov)
    json.dump(summary, open(os.path.join(a.out_dir, "scores.json"), "w"), indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
