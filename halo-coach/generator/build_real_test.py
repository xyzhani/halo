#!/usr/bin/env python3
"""Real human-written test set for Halo Coach (real_test_v1, 2026-12-08).

Every training lead is synthetic. This set checks the model on text people actually wrote: questions posted on
Home Improvement Stack Exchange (diy.stackexchange.com) about problems in their homes, from the public dump
flax-sentence-embeddings/stackexchange_title_body_jsonl (file diy.stackexchange.com.jsonl.gz). Stack Exchange
content is licensed CC BY-SA by its authors; the set keeps the source and licence on every item.

Each post's title + body is used VERBATIM as the customer message (only URLs, e-mail addresses, phone-like
numbers and markdown/image markup are removed; posts carry no usernames in this dump). The labels come from two
independent models with the student's own rules (the same CHECK_SYSTEM as the hard test); an item is kept only
when both agree on service, urgency and missing_info AND both say the post reads as a real request a homeowner
could send to a pro. Then eval/contamination-style 8-gram checks against all training leads.

  build_real_test.py --src diy.stackexchange.com.jsonl.gz --per-trade 30 --seed 9001 \
      --labeler oa:gpt-5.5 --checker oa:gpt-5.4 --out data/real_test_v1/leads.jsonl
"""
import argparse, gzip, json, os, random, re, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from gen_hard_leads import CHECK_SYSTEM, TRADES, HardStop, chat, parse_json  # noqa: E402

SOURCE = "flax-sentence-embeddings/stackexchange_title_body_jsonl : diy.stackexchange.com.jsonl.gz"
LICENSE = "CC BY-SA (Stack Exchange user content); source site https://diy.stackexchange.com"
TAG_TRADE = {
    "plumbing": ["plumbing", "water-heater", "toilet", "drain", "faucet", "pipe", "sink", "shower", "sewer",
                 "water-pressure", "kitchen-sink", "bathtub", "hot-water", "drain-waste-vent", "valve", "sump-pump"],
    "hvac": ["hvac", "furnace", "air-conditioning", "heat-pump", "boiler", "thermostat", "heating", "central-heating",
             "ducts", "radiator", "mini-split"],
    "electrical": ["electrical", "circuit-breaker", "electrical-panel", "receptacle", "gfci", "wiring", "switch"],
    "roofing": ["roof", "roofing", "shingles", "gutters", "flashing"],
    "water_damage": ["water-damage", "flooding", "mold", "moisture", "leak", "waterproofing"],
    "appliance_repair": ["dishwasher", "washing-machine", "dryer", "refrigerator", "oven", "stove", "appliances",
                         "range", "microwave", "garbage-disposal"],
    "garage_doors": ["garage-door", "garage-door-opener"],
    "locksmith": ["lock", "locks", "deadbolt", "door-lock"],
    "pest_control": ["pest-control", "pests", "insects", "rodents", "termites", "mice", "ants", "bees"],
    "window_glass": ["windows", "glass", "window"],
    "fencing": ["fence", "fencing"],
    "chimney": ["chimney", "fireplace", "wood-stove"],
    "painting": ["painting", "paint"],
    "pool_spa": ["pool", "hot-tub", "spa", "swimming-pool"],
    "landscaping": ["lawn", "landscaping", "yard", "trees", "sprinkler-system", "irrigation"],
    "cleaning": ["cleaning", "stains", "carpet-cleaning"],
}
PROBLEM = re.compile(r"\b(leak|leaking|drip|broke|broken|won'?t|doesn'?t|not working|stopped|smell|tripp|spark|"
                     r"noise|flood|water|crack|clog|no heat|no hot|stuck|burn|hot to|smoke|mold|damage|keeps|"
                     r"fail|dead|buzz|squeal|overflow|backed up|ant|mice|wasp|bee|sag|loose|rot|stain)", re.I)
REAL_SYSTEM = CHECK_SYSTEM + (
    "\nAlso add \"is_request\": true if this message describes a real problem or job at the writer's own home that "
    "a homeowner could plausibly send to a local pro to get help (even if they wrote it as a DIY question), and "
    "false if it is a general/curiosity/code/tool question, a product question, or not about their home.")


def clean(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                    # images
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)                  # links -> text
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"\S+@\S+\.\w+", " ", t)
    t = re.sub(r"\(?\b\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}\b", " ", t)    # phone-like
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def candidates(src, per_trade, seed):
    rows = [json.loads(l) for l in gzip.open(src, "rt")]
    rng = random.Random(seed)
    pool = {tr: [] for tr in TAG_TRADE}
    for i, r in enumerate(rows):
        title, body = r["texts"][0], r["texts"][1]
        if "```" in body or "    " in body[:200]:
            continue
        b = clean(body)
        if not (120 <= len(b) <= 900) or not PROBLEM.search(title + " " + b):
            continue
        tags = set(r["tags"])
        hit = [tr for tr, ts in TAG_TRADE.items() if tags & set(ts)]
        if len(hit) == 1:
            pool[hit[0]].append((i, title.strip(), b, sorted(tags)))
    out = []
    for tr, items in pool.items():
        rng.shuffle(items)
        out += [(tr,) + x for x in items[:per_trade]]
    rng.shuffle(out)
    return out


def norm(d):
    if not isinstance(d, dict):
        return None
    try:
        return (d["service"], d["urgency"], tuple(sorted(set(d.get("missing_info") or []))), bool(d.get("is_request")))
    except Exception:
        return None


def one(args):
    c, labeler, checker = args
    tr, idx, title, body, tags = c
    msg = f"{title}\n\n{body}"
    user = f"Channel: web_form\nCustomer message:\n\"\"\"\n{msg}\n\"\"\""
    a, _ = chat(labeler, REAL_SYSTEM, user, 400)
    b, _ = chat(checker, REAL_SYSTEM, user, 400)
    return c, msg, parse_json(a), parse_json(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--per-trade", type=int, default=30)
    ap.add_argument("--seed", type=int, default=9001)
    ap.add_argument("--labeler", default="oa:gpt-5.5")
    ap.add_argument("--checker", default="oa:gpt-5.4")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    cands = candidates(a.src, a.per_trade, a.seed)
    print("candidates", len(cands), flush=True)
    kept, drops, raw = [], {}, []
    try:
        with ThreadPoolExecutor(a.workers) as ex:
            for c, msg, la, lb in ex.map(one, [(c, a.labeler, a.checker) for c in cands]):
                raw.append({"src_index": c[1], "tag_trade": c[0], "tags": c[4], "a": la, "b": lb})
                na, nb = norm(la), norm(lb)
                why = ("parse" if not (na and nb) else "not_request" if not (na[3] and nb[3]) else
                       "bad_label" if na[0] not in TRADES or na[1] not in ("emergency", "soon", "flexible") else
                       "label_disagree" if na[:3] != nb[:3] else "kept")
                drops[why] = drops.get(why, 0) + 1
                if why != "kept":
                    continue
                kept.append({"id": f"r9001-{len(kept):05d}", "channel": "web_form", "lead": msg,
                             "truth": {"service": na[0], "urgency": na[1], "missing_info": list(na[2]),
                                       "first_name": (la.get("first_name") or None)},
                             "meta": {"gen_version": "real-v1", "split": "test", "source": SOURCE,
                                      "source_index": c[1], "source_tags": c[4], "license": LICENSE,
                                      "labeler": a.labeler, "checker": a.checker}})
    except HardStop as e:
        print("HARD STOP", e)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        for k in kept:
            f.write(json.dumps(k) + "\n")
    with open(a.out.replace(".jsonl", "_labels_raw.jsonl"), "w") as f:
        for r in raw:
            f.write(json.dumps(r) + "\n")
    urg = {}
    for k in kept:
        urg[k["truth"]["urgency"]] = urg.get(k["truth"]["urgency"], 0) + 1
    svc = {}
    for k in kept:
        svc[k["truth"]["service"]] = svc.get(k["truth"]["service"], 0) + 1
    rep = {"candidates": len(cands), "kept": len(kept), "drops": drops, "urgency": urg, "service": svc,
           "labeler": a.labeler, "checker": a.checker, "source": SOURCE, "license": LICENSE, "seed": a.seed}
    json.dump(rep, open(a.out.replace("leads.jsonl", "leads_report.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
