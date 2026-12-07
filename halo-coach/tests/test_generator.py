#!/usr/bin/env python3
"""Generator v2 + contamination + baseline-harness self-tests (stdlib only).
Run: python3 tests/test_generator.py   (exit 0 = pass)
"""
import json, os, re, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "generator"))
sys.path.insert(0, os.path.join(HERE, "..", "eval"))
from gen_leads import generate, phrasing_counts, URGENCIES  # noqa
from phrasebank import TRADES, TIMES, TIMES_EMERG, STREETS, PROBLEMS  # noqa
import score  # noqa
import contamination  # noqa

STREET_RE = re.compile(r"\b\d{2,4} (" + "|".join(re.escape(s) for s in STREETS) + r")\b", re.I)
ZIP_RE = re.compile(r"\b\d{5}\b")
PHONE_RE = re.compile(r"\b555[-. ]01\d\d\b")


def test_determinism():
    a, b = generate(11, 300), generate(11, 300)
    assert a == b, "generator not deterministic"
    assert a != generate(12, 300), "different seeds gave identical leads"
    assert json.dumps(a) == json.dumps(generate(11, 300))
    # prefix-stable: first k of n are the same as generate(seed, k)
    assert generate(11, 50) == a[:50]


def test_coverage_and_counts():
    items = [x for s in range(1, 9) for x in generate(s, 500)]
    trades = {x["truth"]["service"] for x in items}
    assert trades == set(TRADES), f"missing trades {set(TRADES) - trades}"
    assert set(TRADES) <= score.SERVICES, "score.py SERVICES not updated for v2 trades"
    styles = {x["meta"]["style"] for x in items}
    assert styles == {"neutral", "terse", "chatty", "typos", "panicked", "formal"}, styles
    for x in items:
        if x["meta"]["style"] == "panicked":
            assert x["truth"]["urgency"] == "emergency"
    pc = phrasing_counts()
    for t in TRADES:
        for u in URGENCIES:
            if PROBLEMS[t][u]:
                assert pc[t][u]["phrasings"] >= 15, (t, u, pc[t][u])
    # every non-empty combo actually shows up
    combos = {(x["truth"]["service"], x["truth"]["urgency"]) for x in items}
    want = {(t, u) for t in TRADES for u in URGENCIES if PROBLEMS[t][u]}
    assert want <= combos, want - combos


def test_labels_match_text():
    """missing_info must agree with what is literally in the lead text."""
    times = [t.lower() for t in TIMES + TIMES_EMERG]
    for x in [x for s in range(20, 26) for x in generate(s, 400)]:
        t, mi = x["lead"].lower(), set(x["truth"]["missing_info"])
        has_addr = bool(STREET_RE.search(t))   # v2.1: ZIP or city alone is not an address
        assert has_addr == ("address" not in mi), (x["id"], x["lead"], mi)
        assert bool(PHONE_RE.search(t)) == ("phone" not in mi), (x["id"], x["lead"], mi)
        assert any(tm in t for tm in times) == ("preferred_time" not in mi), (x["id"], x["lead"], mi)
        assert (x["meta"]["template"] is None) == ("problem_details" in mi)
        assert x["truth"]["missing_info"] == sorted(mi)
        if x["truth"]["first_name"]:
            assert x["truth"]["first_name"].lower() in t, (x["id"], x["lead"])
        assert set(x["truth"]) == {"service", "urgency", "missing_info", "first_name"}


def test_hard_missing_cases_present():
    items = [x for s in range(30, 34) for x in generate(s, 500)]
    city_only = [x for x in items if "address" in x["truth"]["missing_info"] and
                 re.search(r"\b(we're in|area\.|near downtown|north side of)\b", x["lead"], re.I)]
    callback = [x for x in items if "phone" in x["truth"]["missing_info"] and
                re.search(r"(call me back|give me a ring|@example\.com)", x["lead"], re.I)]
    zip_only = [x for x in items if re.search(r"\bzip\b", x["lead"], re.I) and not STREET_RE.search(x["lead"])]
    # v2.1: ZIP-only must be labelled address-missing; street-only must count as given
    assert all("address" in x["truth"]["missing_info"] for x in zip_only), "ZIP-only labelled as address given"
    street_only = [x for x in items if STREET_RE.search(x["lead"]) and not ZIP_RE.search(x["lead"])
                   and not re.search(r"\bin [A-Z]", x["lead"])]
    assert street_only and all("address" not in x["truth"]["missing_info"] for x in street_only)
    assert len(city_only) > 20 and len(callback) > 20 and len(zip_only) > 10 and len(street_only) > 10, \
        (len(city_only), len(callback), len(zip_only), len(street_only))


def test_contamination():
    train = [x for s in range(1000, 1010) for x in generate(s, 100)]
    ev = [x for s in (1, 2) for x in generate(s, 100)]
    rep, clean = contamination.check(train, ev)
    assert rep["pass"] and rep["exact_overlap"] == 0 and not rep["seed_overlap"], rep
    # a leaked item must be caught
    rep2, clean2 = contamination.check(train + [ev[0]], ev)
    assert not rep2["pass"] and rep2["exact_overlap"] >= 1 and ev[0]["id"] not in {c["id"] for c in clean2}
    # a near-duplicate (one word changed) must be caught
    near = dict(ev[1], lead=ev[1]["lead"] + " ok", id="x")
    rep3, _ = contamination.check(train + [dict(ev[1], seed=999999)], [near])
    assert rep3["near_dup"] == 1, rep3
    # overlapping seeds must fail
    rep4, _ = contamination.check(train, generate(1000, 5))
    assert rep4["seed_overlap"] == [1000] and not rep4["pass"]


class _FakeOpenAI(BaseHTTPRequestHandler):
    """Fake OpenAI-compatible server: answers with the perfect JSON for the lead."""
    leads = {}

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["model"] == "fake-qwen"
        user = body["messages"][-1]["content"]
        it = next(v for k, v in self.leads.items() if v["lead"] in user)
        t = it["truth"]
        reply = (f"Hi {t['first_name'] or 'there'}, thanks for reaching out, we can help with this. "
                 + ("If it's safe, shut off the water main or switch off the breaker. " if t["urgency"] == "emergency" else "")
                 + " ".join({"address": "What's the street address?",
                             "phone": "What's the best phone number to reach you?",
                             "preferred_time": "When are you available?",
                             "problem_details": "Could you describe what's happening or send a photo?"}[m]
                            for m in t["missing_info"])
                 + " Reply here and we'll book a time and give you a quote after we look.")
        out = json.dumps({"service": t["service"], "urgency": t["urgency"],
                          "missing_info": t["missing_info"], "reply": reply})
        resp = json.dumps({"choices": [{"message": {"content": "<think></think>" + out}}],
                           "usage": {"prompt_tokens": 100, "completion_tokens": 50}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp))); self.end_headers(); self.wfile.write(resp)

    def log_message(self, *a):
        pass


def test_baseline_harness():
    import run_baseline
    leads = generate(3, 8)
    _FakeOpenAI.leads = {x["id"]: x for x in leads}
    srv = HTTPServer(("127.0.0.1", 0), _FakeOpenAI)
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    try:
        base = f"http://127.0.0.1:{srv.server_port}/v1"
        outs, usage = run_baseline.run(leads, base, "fake-qwen", api_key=None, workers=2)
        summary, _ = score.score_all(leads, outs)
        assert summary["total"] == 1.0, summary
        assert usage["prompt_tokens"] == 800 and usage["completion_tokens"] == 400
    finally:
        srv.shutdown()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name)
    print("ALL GENERATOR TESTS PASSED")
