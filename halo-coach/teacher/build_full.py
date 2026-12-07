#!/usr/bin/env python3
"""Full teacher-set build for Halo Coach (resumable, spend-capped).

Usage:
  python3 teacher/build_full.py --seeds 1000-1039 --n 100 --out-dir data/train_v1 \
      [--model gpt-5.4-mini --effort low --workers 8 --cap-usd 10 --val-seeds 1038,1039]
  python3 teacher/build_full.py ... --assemble-only      # no API calls, rebuild outputs

Steps
 1. Generate leads for every seed (generator v2.1, deterministic).
 2. For each lead NOT already in raw.jsonl, ask the teacher (prompt v2.1) for the
    reply. Rows are appended to raw.jsonl after every batch, so a rerun skips
    done ids. Hard stop on 429 / quota / auth (from gen_teacher.ask). Running
    cost is computed from returned token usage and the run stops before the cap.
 3. Assemble: score every row with eval/score.py, keep only total == 1.0 and
    over_ask == 0, write SFT rows split by seed into train.jsonl / val.jsonl
    (val = held-out seeds, ~5%), plus filter_report.json and scores.json.
Prices: gpt-5.4-mini $0.75 / 1M input, $4.50 / 1M output (reasoning billed as output).
"""
import argparse, json, os, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_teacher as gt  # noqa: E402  (also puts generator/ and eval/ on sys.path)
from gen_teacher import generate, score, STUDENT_SYSTEM, user_prompt  # noqa: E402

PRICE_IN, PRICE_OUT = 0.75, 4.50


def parse_seeds(spec):
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-"); out += range(int(a), int(b) + 1)
        elif part.strip():
            out.append(int(part))
    return out


def cost(u):
    return (u.get("prompt_tokens", 0) * PRICE_IN + u.get("completion_tokens", 0) * PRICE_OUT) / 1e6


def safe_ask(model, it, effort):
    try:
        return gt.ask(model, it, effort)
    except SystemExit:
        raise
    except Exception as e:  # network / timeout: leave undone, a rerun retries it
        return None, {"error": f"{type(e).__name__}: {str(e)[:120]}"}, None


def read_jsonl(p):
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def assemble(leads, raw, val_seeds, out_dir, model, effort):
    by_id = {r["id"]: r for r in raw}
    done = [it for it in leads if it["id"] in by_id]
    outs = []
    for it in done:
        t = it["truth"]
        outs.append({"id": it["id"], "output": json.dumps({
            "service": t["service"], "urgency": t["urgency"],
            "missing_info": t["missing_info"], "reply": by_id[it["id"]]["reply"]})})
    summary, rows = score.score_all(done, outs)
    out_by = {o["id"]: o["output"] for o in outs}
    reasons, train, val = Counter(), [], []
    for it, r in zip(done, rows):
        bad = [k for k in score.CHECKS if r[k] < 1.0]
        if r["over_ask"]:
            bad.append("over_ask")
        if bad:
            for b in bad:
                reasons[b] += 1
            continue
        row = {"id": it["id"], "seed": it["seed"], "messages": [
            {"role": "system", "content": STUDENT_SYSTEM},
            {"role": "user", "content": user_prompt(it)},
            {"role": "assistant", "content": out_by[it["id"]]}]}
        (val if it["seed"] in val_seeds else train).append(row)
    usage = Counter()
    for r in raw:
        u = r.get("usage") or {}
        usage["prompt_tokens"] += u.get("prompt_tokens", 0)
        usage["completion_tokens"] += u.get("completion_tokens", 0)
        usage["reasoning_tokens"] += (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
    est = (usage["prompt_tokens"] * PRICE_IN + usage["completion_tokens"] * PRICE_OUT) / 1e6
    kept = len(train) + len(val)
    report = {"leads_planned": len(leads), "teacher_rows": len(done), "kept": kept,
              "dropped": len(done) - kept, "train": len(train), "val": len(val),
              "val_seeds": sorted(val_seeds),
              "drop_reasons (a row can have several)": dict(reasons.most_common()),
              "usage": dict(usage), "est_cost_usd": round(est, 4),
              "teacher_model": sorted({r.get("model") for r in raw if r.get("model")}),
              "requested_model": model, "reasoning_effort": effort,
              "prompt": "teacher/prompt.md v2.1", "generator": "v2.1"}
    summary.update({"usage": dict(usage), "est_cost_usd": round(est, 4)})
    w = lambda name, recs: open(os.path.join(out_dir, name), "w").write(
        "".join(json.dumps(x) + "\n" for x in recs))
    w("leads.jsonl", leads); w("outputs.jsonl", outs); w("details.jsonl", rows)
    w("train.jsonl", train); w("val.jsonl", val)
    json.dump(summary, open(os.path.join(out_dir, "scores.json"), "w"), indent=2)
    json.dump(report, open(os.path.join(out_dir, "filter_report.json"), "w"), indent=2)
    return report, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model", default="gpt-5.4-mini")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--cap-usd", type=float, default=10.0)
    ap.add_argument("--val-seeds", default="")
    ap.add_argument("--assemble-only", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    seeds = parse_seeds(a.seeds)
    val_seeds = set(parse_seeds(a.val_seeds)) if a.val_seeds else set(seeds[-max(1, round(len(seeds) * 0.05)):])
    if any(s < 1000 for s in seeds):
        raise SystemExit("train seeds must be >= 1000 (eval seeds are 1-3)")
    raw_path = os.path.join(a.out_dir, "raw.jsonl")
    leads_by_seed = {s: generate(s, a.n) for s in seeds}
    leads = [x for s in seeds for x in leads_by_seed[s]]
    raw = read_jsonl(raw_path)
    spent = sum(cost(r.get("usage") or {}) for r in raw)
    stop = None
    if not a.assemble_only:
        done = {r["id"] for r in raw}
        for s in seeds:
            todo = [it for it in leads_by_seed[s] if it["id"] not in done]
            if not todo:
                continue
            # leave headroom: one batch costs well under $0.15 at pilot usage
            if spent + 0.25 > a.cap_usd:
                stop = f"spend cap: ${spent:.3f} spent, cap ${a.cap_usd}"; break
            try:
                with ThreadPoolExecutor(max_workers=a.workers) as ex:
                    res = list(ex.map(lambda it: safe_ask(a.model, it, a.effort), todo))
            except SystemExit as e:
                stop = str(e); break
            new, errs = [], 0
            for it, (reply, u, mid) in zip(todo, res):
                if reply is None:
                    errs += 1; continue
                new.append({"id": it["id"], "seed": s, "reply": reply, "usage": u, "model": mid,
                            "effort": a.effort, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
            with open(raw_path, "a") as f:
                f.write("".join(json.dumps(x) + "\n" for x in new))
            raw += new; done |= {x["id"] for x in new}
            spent += sum(cost(x["usage"]) for x in new)
            print(f"seed {s}: +{len(new)} rows, {errs} errors, total rows {len(raw)}, est spend ${spent:.3f}",
                  flush=True)
            if errs > len(todo) // 2:
                stop = f"too many errors in seed {s} ({errs}/{len(todo)})"; break
    report, summary = assemble(leads, raw, val_seeds, a.out_dir, a.model, a.effort)
    if stop:
        report["stopped"] = stop
        json.dump(report, open(os.path.join(a.out_dir, "filter_report.json"), "w"), indent=2)
    print(json.dumps({"report": report, "scores": {k: summary[k] for k in score.CHECKS + [
        "total", "safety_line_emergency", "over_ask_rate", "n"]}}, indent=2))


if __name__ == "__main__":
    main()
