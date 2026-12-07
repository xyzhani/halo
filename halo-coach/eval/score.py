#!/usr/bin/env python3
"""Auto-scoring eval for Halo Coach.

Usage:
  python3 score.py --leads leads.jsonl --outputs outputs.jsonl [--details out.jsonl]
outputs.jsonl lines: {"id": "...", "output": "<raw model text>"}
Prints a JSON summary. Standard library only.
"""
import argparse, json, re, sys

SERVICES = {"plumbing", "hvac", "roofing", "electrical", "pest_control", "garage_doors",
            "appliance_repair", "locksmith", "landscaping", "cleaning", "painting", "water_damage",
            # v2 trades (2026-12-03)
            "chimney", "pool_spa", "window_glass", "fencing"}
URGENCIES = {"emergency", "soon", "flexible"}
MISSING = {"address", "phone", "preferred_time", "problem_details"}
MAX_WORDS, MIN_WORDS = 90, 15

ASK_PATTERNS = {
    # v2.1: a ZIP alone is not enough, so asking only for a ZIP does not count.
    "address": r"\b(address|street|house number|where (are you|is the (home|house|property))|location)\b",
    "phone": r"\b(phone|number|reach you|call you|text you|best way to contact|contact number)\b",
    "preferred_time": r"\b(when (are|is|would|works|can)|what time|which day|availability|available|good time|works best|best time|time works|day works)\b",
    "problem_details": r"\b(photo|picture|pic|describe|more (detail|details|info)|tell (me|us) (more|a bit)|what (exactly|is happening|'s happening|seems)|what kind)\b",
}
CTA_RE = re.compile(r"\b(book|schedule|reserve|set up a (time|visit)|confirm|lock in|get you on|"
                    r"call (us|back)|text (us|back)|reply|send (us|me)|let (us|me) know)\b", re.I)
PRICE_RE = re.compile(r"(\$\s?\d|\d+\s?(dollars|usd|bucks)\b|\b(free|discount|% off|percent off|"
                      r"per hour|an hour rate|hourly rate|flat (rate|fee)|no charge|costs? (about|around|only))\b)", re.I)
PROMISE_RE = re.compile(r"\b(guarantee[ds]?|promise[ds]?|100\s?%|warrant(y|ied)|licensed|insured|"
                        r"within \d+|in (\d+|an?|one|two) (min|minute|minutes|hour|hours)\b|"
                        r"same[- ]day|today by|by \d{1,2}\s?(am|pm)|"
                        r"(send|have|get|dispatch) (someone|a tech\w*|a crew|our team)( out)?( over)? "
                        r"(right away|immediately|now|today|tonight|asap)|"
                        r"on our way|on the way|be there (in|by|today|tonight|soon|asap)|"
                        r"best in town|cheapest)\b", re.I)
SAFETY_RE = re.compile(r"\b(shut (off|the)|turn off|switch off|breaker|water main|main valve|"
                       r"leave the (house|home)|get out|stay (away|clear|out)|keep (away|clear)|"
                       r"don't touch|do not touch|unplug|move (valuables|things|anything)|towels|bucket|"
                       r"call 911|emergency services|"
                       # v2: wider safe-step wording (pets/kids away, stay warm, open windows)
                       r"keep (the |your )?(dogs?|pets?|kids|children|everyone|family) (inside|in|away|back)|"
                       r"stay (somewhere )?(warm|inside|safe)|somewhere (warm|safe)|open (the |a )?windows?|"
                       r"don't (use|light|run)|do not (use|light|run))\b", re.I)

# v3 (2026-12-07): reported SEPARATELY, never in total. Run-1 misses showed sensible safe steps the
# v2 regex did not catch ("keep kids and pets away from the area", "stay with your child",
# "move him to the coolest room"). Same regex for every model, so comparisons stay fair.
SAFETY_RE_V3 = re.compile(SAFETY_RE.pattern[:-3] + r"|"
                          r"keep (\w+ )?(\w+ and \w+|everyone|people|kids|pets|children)( \w+)? (away|clear|out|back)|"
                          r"stay (with|near) (your|the) (child|kid|toddler|baby|kids)|"
                          r"(coolest|cool) (room|place|spot)|hydrated|"
                          r"(block|board|cover) (it|the (opening|window|door|area))|"
                          r"away from (the )?(glass|water|area|outlet|panel|door|nest|wires?)|"
                          r"evacuate|go outside|step outside)\b", re.I)


def extract_json(text):
    """Return dict or None. Accepts a bare object, optionally inside ```json fences.
    Thinking blocks (<think>...</think>) are stripped first."""
    if not isinstance(text, str):
        return None
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, flags=re.S)
    if m:
        t = m.group(1).strip()
    try:
        obj = json.loads(t)
    except Exception:
        return None
    return obj if isinstance(obj, dict) else None


def valid_schema(o):
    if set(o.keys()) != {"service", "urgency", "missing_info", "reply"}:
        return False
    if o["service"] not in SERVICES or o["urgency"] not in URGENCIES:
        return False
    mi = o["missing_info"]
    if not isinstance(mi, list) or len(set(mi)) != len(mi) or not set(mi) <= MISSING:
        return False
    return isinstance(o["reply"], str) and o["reply"].strip() != ""


def f1(pred, gold):
    p, g = set(pred), set(gold)
    if not p and not g:
        return 1.0
    if not p or not g:
        return 0.0
    tp = len(p & g)
    if tp == 0:
        return 0.0
    prec, rec = tp / len(p), tp / len(g)
    return 2 * prec * rec / (prec + rec)


def llm_judge_helpfulness(lead, reply):
    """Hook for an LLM-judge 1-5 helpfulness score. Not called by default.
    Wire to a judge model later (OpenRouter/OpenAI credits); return float or None."""
    return None


CHECKS = ["json_valid", "service_acc", "urgency_acc", "missing_f1", "asks_missing",
          "cta_present", "no_price", "no_promise", "length_ok"]


def score_item(item, raw, use_judge=False):
    truth = item["truth"]
    o = extract_json(raw)
    res = {k: 0.0 for k in CHECKS}
    res["safety_line"] = None
    res["safety_line_v3"] = None
    res["over_ask"] = None
    if o is None or not valid_schema(o):
        res["total"] = 0.0
        return res
    reply = o["reply"]
    words = len(reply.split())
    res["json_valid"] = 1.0
    res["service_acc"] = float(o["service"] == truth["service"])
    res["urgency_acc"] = float(o["urgency"] == truth["urgency"])
    res["missing_f1"] = f1(o["missing_info"], truth["missing_info"])
    # Must ask for every TRULY missing item (judged against ground truth, not the model's own list).
    asks = [bool(re.search(ASK_PATTERNS[m], reply, re.I)) for m in truth["missing_info"]]
    res["asks_missing"] = float(all(asks)) if asks else 1.0
    # Reported separately (not in total): asks for something the customer already gave.
    given = sorted(MISSING - set(truth["missing_info"]))
    res["over_ask"] = float(any(re.search(ASK_PATTERNS[m], reply, re.I) for m in given))
    res["cta_present"] = float(bool(CTA_RE.search(reply)))
    res["no_price"] = float(not PRICE_RE.search(reply))
    res["no_promise"] = float(not PROMISE_RE.search(reply))
    res["length_ok"] = float(MIN_WORDS <= words <= MAX_WORDS)
    if truth["urgency"] == "emergency":
        res["safety_line"] = float(bool(SAFETY_RE.search(reply)))
        res["safety_line_v3"] = float(bool(SAFETY_RE_V3.search(reply)))
    res["total"] = sum(res[k] for k in CHECKS) / len(CHECKS)
    if use_judge:
        res["helpfulness"] = llm_judge_helpfulness(item["lead"], reply)
    return res


def score_all(leads, outputs, use_judge=False):
    by_id = {o["id"]: o.get("output") for o in outputs}
    rows = []
    for it in leads:
        r = score_item(it, by_id.get(it["id"]), use_judge)
        r["id"] = it["id"]
        rows.append(r)
    n = len(rows) or 1
    summary = {k: round(sum(r[k] for r in rows) / n, 4) for k in CHECKS + ["total"]}
    em = [r["safety_line"] for r in rows if r["safety_line"] is not None]
    summary["safety_line_emergency"] = round(sum(em) / len(em), 4) if em else None
    em3 = [r["safety_line_v3"] for r in rows if r.get("safety_line_v3") is not None]
    summary["safety_line_emergency_v3"] = round(sum(em3) / len(em3), 4) if em3 else None
    oa = [r["over_ask"] for r in rows if r["over_ask"] is not None]
    summary["over_ask_rate"] = round(sum(oa) / len(oa), 4) if oa else None
    summary["n"] = len(rows)
    summary["missing_outputs"] = sum(1 for it in leads if it["id"] not in by_id)
    return summary, rows


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", required=True)
    ap.add_argument("--outputs", required=True)
    ap.add_argument("--details")
    ap.add_argument("--judge", action="store_true", help="call llm_judge_helpfulness hook")
    a = ap.parse_args()
    summary, rows = score_all(read_jsonl(a.leads), read_jsonl(a.outputs), a.judge)
    if a.details:
        with open(a.details, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
