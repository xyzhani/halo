#!/usr/bin/env python3
"""Contamination check: train vs eval leads.

Usage:
  python3 contamination.py --train-seeds 1000-1049 --eval-seeds 1-3 --n-train 100 --n-eval 100
  python3 contamination.py --train train.jsonl --eval eval.jsonl [--threshold 0.8] [--write-clean eval_clean.jsonl]

Checks
 1. seed_overlap    : train and eval seed sets must be disjoint (hard fail).
 2. exact_overlap   : eval lead texts that also appear verbatim in train (hard fail).
 3. near_dup        : eval items whose word-3-shingle Jaccard with ANY train item
                      is >= threshold on the raw lowercased text (hard fail if > max-near-dup-rate).
 4. skeleton_dup    : same, after masking names, numbers, streets and cities. Reported
                      only: with templated synthetic data, shared skeletons are expected;
                      it shows how much of eval is "same sentence, different details".
Exit code 0 = pass, 1 = fail. Standard library only.
"""
import argparse, json, os, re, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "generator"))


def parse_seeds(spec):
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part.strip():
            out.append(int(part))
    return out


def _mask_vocab():
    from phrasebank import FIRST, LAST, STREETS, CITIES
    words = sorted({w.lower() for w in FIRST + LAST + CITIES} | {s.lower() for s in STREETS},
                   key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b")


_MASK = None


def norm(text, skeleton=False):
    global _MASK
    t = text.lower()
    if skeleton:
        if _MASK is None:
            _MASK = _mask_vocab()
        t = _MASK.sub(" X ", t)
        t = re.sub(r"\d+", "#", t)
    return re.findall(r"[a-z#']+", t)


def shingles(tokens, k=3):
    if len(tokens) < k:
        return {" ".join(tokens)}
    return {" ".join(tokens[i:i + k]) for i in range(len(tokens) - k + 1)}


def max_jaccard(eval_sets, train_sets):
    """For each eval set, the max Jaccard against all train sets (inverted index)."""
    index = defaultdict(list)
    for j, s in enumerate(train_sets):
        for sh in s:
            index[sh].append(j)
    best = []
    for s in eval_sets:
        inter = Counter()
        for sh in s:
            for j in index.get(sh, ()):
                inter[j] += 1
        m, arg = 0.0, None
        for j, c in inter.items():
            jac = c / (len(s) + len(train_sets[j]) - c)
            if jac > m:
                m, arg = jac, j
        best.append((m, arg))
    return best


def check(train, evals, threshold=0.8, max_near_dup_rate=0.0):
    rep = {}
    ts, es = {it["seed"] for it in train}, {it["seed"] for it in evals}
    rep["train_n"], rep["eval_n"] = len(train), len(evals)
    rep["seed_overlap"] = sorted(ts & es)
    train_texts = {it["lead"] for it in train}
    exact = [it["id"] for it in evals if it["lead"] in train_texts]
    rep["exact_overlap"] = len(exact)
    raw = max_jaccard([shingles(norm(it["lead"])) for it in evals],
                      [shingles(norm(it["lead"])) for it in train])
    near = [(evals[i]["id"], round(m, 3)) for i, (m, _) in enumerate(raw) if m >= threshold]
    rep["near_dup_threshold"] = threshold
    rep["near_dup"] = len(near)
    rep["near_dup_rate"] = round(len(near) / max(1, len(evals)), 4)
    rep["near_dup_examples"] = near[:5]
    rep["raw_max_jaccard_mean"] = round(sum(m for m, _ in raw) / max(1, len(raw)), 4)
    sk = max_jaccard([shingles(norm(it["lead"], True)) for it in evals],
                     [shingles(norm(it["lead"], True)) for it in train])
    rep["skeleton_dup_rate"] = round(sum(1 for m, _ in sk if m >= threshold) / max(1, len(evals)), 4)
    rep["pass"] = (not rep["seed_overlap"]) and rep["exact_overlap"] == 0 and \
        rep["near_dup_rate"] <= max_near_dup_rate
    near_ids = {i for i, _ in near} | set(exact)
    return rep, [it for it in evals if it["id"] not in near_ids]


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train"); ap.add_argument("--eval")
    ap.add_argument("--train-seeds"); ap.add_argument("--eval-seeds")
    ap.add_argument("--n-train", type=int, default=100); ap.add_argument("--n-eval", type=int, default=100)
    ap.add_argument("--threshold", type=float, default=0.8)
    ap.add_argument("--max-near-dup-rate", type=float, default=0.0)
    ap.add_argument("--write-clean", help="write eval items with no exact/near dup to this path")
    a = ap.parse_args()
    if a.train and a.eval:
        train, evals = read_jsonl(a.train), read_jsonl(a.eval)
    elif a.train_seeds and a.eval_seeds:
        from gen_leads import generate
        train = [x for s in parse_seeds(a.train_seeds) for x in generate(s, a.n_train)]
        evals = [x for s in parse_seeds(a.eval_seeds) for x in generate(s, a.n_eval)]
    else:
        ap.error("give --train/--eval files or --train-seeds/--eval-seeds")
    rep, clean = check(train, evals, a.threshold, a.max_near_dup_rate)
    if a.write_clean:
        with open(a.write_clean, "w") as f:
            for it in clean:
                f.write(json.dumps(it) + "\n")
        rep["clean_eval_n"] = len(clean)
    print(json.dumps(rep, indent=2))
    sys.exit(0 if rep["pass"] else 1)


if __name__ == "__main__":
    main()
