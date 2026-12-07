#!/usr/bin/env python3
"""Build train_v2_extra: teacher replies for the hard TRAIN leads (gen_hard_leads.py --split train),
same teacher + prompt as train_v1 (teacher/prompt.md v2.1, gpt-5.4-mini), same score.py filter, plus:
  * emergencies must carry a safety line the v2 scorer recognises,
  * no lead may be an exact or near duplicate (8-gram Jaccard >= 0.5) of any val or hard-test lead.

  python3 teacher/build_train_v2.py --leads data/train_v2_extra/leads.jsonl --out-dir data/train_v2_extra
"""
import argparse, json, os, re, sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eval"))
import gen_teacher as gt  # noqa: E402
import score  # noqa: E402
from run_baseline import SYSTEM as STUDENT_SYSTEM, user_prompt  # noqa: E402


def grams(t, n=8):
    w = re.findall(r"[a-z0-9']+", t.lower())
    return {" ".join(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


def read(p):
    return [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="gpt-5.4-mini")
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    leads = read(a.leads)
    # held-out sets to guard against
    val_ids = {r["id"] for r in read(os.path.join(ROOT, "data/train_v1/val.jsonl"))}
    held = [r for r in read(os.path.join(ROOT, "data/train_v1/leads.jsonl")) if r["id"] in val_ids]
    held += read(os.path.join(ROOT, "data/hard_test_v1/leads.jsonl"))
    held_exact = {h["lead"].strip().lower() for h in held}
    held_grams = [grams(h["lead"]) for h in held]

    def near(t):
        g = grams(t)
        return any(len(g & h) / max(1, len(g | h)) >= 0.5 for h in held_grams)

    reasons = Counter()
    todo = []
    for it in leads:
        if it["lead"].strip().lower() in held_exact or near(it["lead"]):
            reasons["overlap_heldout"] += 1
        else:
            todo.append(it)
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        res = list(ex.map(lambda it: gt.ask(a.model, it, "low"), todo))
    rows, outs, usage = [], [], Counter()
    for it, (reply, u, mid) in zip(todo, res):
        if reply is None:
            reasons["teacher_error"] += 1
            continue
        for k in ("prompt_tokens", "completion_tokens"):
            usage[k] += (u or {}).get(k, 0)
        t = it["truth"]
        target = json.dumps({"service": t["service"], "urgency": t["urgency"],
                             "missing_info": t["missing_info"], "reply": reply})
        r = score.score_item(it, target)
        bad = [k for k in score.CHECKS if r[k] < 1.0]
        if r["over_ask"]:
            bad.append("over_ask")
        if t["urgency"] == "emergency" and not r["safety_line"]:
            bad.append("safety_line")
        if bad:
            for b in bad:
                reasons[b] += 1
            continue
        outs.append({"id": it["id"], "output": target})
        rows.append({"id": it["id"], "seed": it["seed"], "messages": [
            {"role": "system", "content": STUDENT_SYSTEM},
            {"role": "user", "content": user_prompt(it)},
            {"role": "assistant", "content": target}]})
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, "train.jsonl"), "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    with open(os.path.join(a.out_dir, "outputs.jsonl"), "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in outs)
    kept_ids = {r["id"] for r in rows}
    rep = {"leads": len(leads), "kept": len(rows), "drop_reasons": dict(reasons), "teacher": a.model,
           "usage": dict(usage), "urgency_kept": dict(Counter(it["truth"]["urgency"] for it in leads if it["id"] in kept_ids)),
           "est_cost_usd": round((usage["prompt_tokens"] * 0.75 + usage["completion_tokens"] * 4.5) / 1e6, 3)}
    json.dump(rep, open(os.path.join(a.out_dir, "filter_report.json"), "w"), indent=2)
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
