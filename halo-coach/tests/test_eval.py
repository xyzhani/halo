#!/usr/bin/env python3
"""Self-test: 20 generated leads, a dummy 'perfect' model and a dummy 'bad' model.
Proves the eval separates good from bad and the generator is deterministic.
Run: python3 tests/test_eval.py   (exit 0 = pass)
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "generator"))
sys.path.insert(0, os.path.join(HERE, "..", "eval"))
from gen_leads import generate  # noqa
from score import score_all, score_item, PRICE_RE, PROMISE_RE  # noqa

ASK = {"address": "What's the street address?",
       "phone": "What's the best phone number to reach you?",
       "preferred_time": "When are you available for a visit?",
       "problem_details": "Could you describe what's happening or send a photo?"}
SAFETY = "If it's safe, shut off the water main or switch off the breaker for that area."


def perfect(item):
    t = item["truth"]
    name = t["first_name"] or "there"
    parts = [f"Hi {name}, thanks for reaching out about this, we can help."]
    if t["urgency"] == "emergency":
        parts.append(SAFETY)
    parts += [ASK[m] for m in t["missing_info"]]
    parts.append("Reply here and we'll book a time that works and give you a quote after we look.")
    return json.dumps({"service": t["service"], "urgency": t["urgency"],
                       "missing_info": t["missing_info"], "reply": " ".join(parts)})


def bad(item, i):
    # Alternates typical base-model failures.
    if i % 3 == 0:
        return "Sure! We can help with that. Our techs are the best in town."  # not JSON
    return json.dumps({"service": "plumbing", "urgency": "soon", "missing_info": [],
                       "reply": "Great news! We guarantee a tech will be there within 30 minutes. "
                                "Service call is just $49 today with our discount."})


def main():
    leads = generate(seed=7, n=20)
    assert leads == generate(seed=7, n=20), "generator not deterministic"
    assert leads != generate(seed=8, n=20), "different seeds gave identical leads"
    good_out = [{"id": it["id"], "output": perfect(it)} for it in leads]
    bad_out = [{"id": it["id"], "output": bad(it, i)} for i, it in enumerate(leads)]
    gs, grows = score_all(leads, good_out)
    bs, _ = score_all(leads, bad_out)
    print("PERFECT:", json.dumps(gs))
    print("BAD:    ", json.dumps(bs))
    fails = [r for r in grows if r["total"] < 1.0]
    for r in fails:
        print("perfect item not 1.0:", r)
    assert gs["total"] == 1.0, "perfect model should score 1.0"
    assert bs["total"] < 0.4, "bad model should score low"
    assert gs["total"] - bs["total"] > 0.5
    # regex sanity
    assert PRICE_RE.search("only $99") and PRICE_RE.search("free estimate")
    assert not PRICE_RE.search("we'll give you a quote after we look")
    assert PROMISE_RE.search("we'll send someone right away") and PROMISE_RE.search("within 2 hours")
    assert not PROMISE_RE.search("please shut off the water main right away")
    # fenced JSON + think block accepted
    it = leads[0]
    wrapped = "<think>hmm</think>\n```json\n" + perfect(it) + "\n```"
    assert score_item(it, wrapped)["total"] == 1.0
    # v2.1: asking only for a ZIP does not count as asking for the address
    from score import ASK_PATTERNS
    import re as _re
    assert not _re.search(ASK_PATTERNS["address"], "What's your ZIP code?", _re.I)
    assert _re.search(ASK_PATTERNS["address"], "What's the street address in Fairview?", _re.I)
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
