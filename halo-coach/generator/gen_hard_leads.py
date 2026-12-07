#!/usr/bin/env python3
"""Hard / realistic lead generator for Halo Coach (v3, 2026-12-07).

Unlike the template generator (gen_leads.py), an LLM writes each lead from target labels
plus "messiness" tags (typos, slang, non-native English, multi-issue, very short, voice-to-text,
edge emergencies...). A SECOND, independent model then labels the lead from scratch with the
student's own rules; only leads where both agree on service, urgency and missing_info are kept.

  # held-out HARD TEST set (different model family + held-out styles):
  gen_hard_leads.py --split test  --n 320 --seed 7001 --writer or:anthropic/claude-haiku-4.5 \
      --checker oa:gpt-5.5 --out data/hard_test_v1/leads.jsonl
  # extra TRAINING leads (train styles only):
  gen_hard_leads.py --split train --n 1400 --seed 8001 --writer oa:gpt-5.4-mini \
      --checker oa:gpt-5.4-mini --out data/train_v2_extra/leads.jsonl

Calls go through Muse custom connectors (custom.openai / custom.openrouter surrogates).
Hard stop on 401/402/403/429/quota.
"""
import argparse, json, os, random, re, sys, time, urllib.error
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.openai/bin"))
sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.openrouter/bin"))
import oa_call  # noqa: E402
import or_call  # noqa: E402

GEN_VERSION = "hard-v3"
TRADES = ['appliance_repair', 'chimney', 'cleaning', 'electrical', 'fencing', 'garage_doors', 'hvac',
          'landscaping', 'locksmith', 'painting', 'pest_control', 'plumbing', 'pool_spa', 'roofing',
          'water_damage', 'window_glass']
# Trades where a real "emergency" (active damage / safety risk now) is natural.
EMERG_TRADES = {
    "plumbing": ["burst pipe spraying water", "toilet overflowing nonstop", "water heater leaking all over the floor",
                 "sewage backing up into the tub", "main line broke, water everywhere"],
    "electrical": ["outlet sparking and smoking", "burning smell from the breaker panel", "lights flickering and a wall switch is hot",
                   "power line down in the yard", "buzzing panel and half the house dead"],
    "hvac": ["smells like gas near the furnace", "CO detector going off", "no heat and it's below freezing, baby at home",
             "AC dead in a heatwave, elderly parent", "furnace making a burning smell"],
    "water_damage": ["basement flooding fast", "ceiling bulging with water", "washer hose burst, kitchen flooded",
                     "storm water coming in under the door"],
    "roofing": ["tree fell on the roof", "roof leaking into the bedroom during the storm", "part of the roof blew off"],
    "locksmith": ["locked out with a toddler inside", "locked out at night in the cold", "front door lock broken after a break-in"],
    "garage_doors": ["garage door spring snapped, car trapped, need to get to hospital shift", "door fell off track and is hanging"],
    "chimney": ["smoke pouring back into the living room", "chimney fire just happened, it's out now but smells"],
    "pest_control": ["wasp nest by the front door, kid allergic", "swarm of bees in the wall", "snake in the garage"],
    "window_glass": ["window smashed in a break-in, glass everywhere", "sliding door shattered, toddler at home"],
    "appliance_repair": ["gas stove smells like gas even when off", "dryer smoking"],
    "pool_spa": ["pool pump sparking", "pool fence gate broken, small kids next door"],
}
CHANNELS = ['web_form', 'sms', 'facebook_dm', 'instagram_dm', 'voicemail', 'email']
NAMES = ["Aisha", "Tomás", "Priya", "Jamal", "Nguyen", "Olga", "Kwame", "Fatima", "Bjorn", "Lupe", "Raj", "Chen",
         "Dmitri", "Imani", "Santiago", "Yuki", "Brenda", "Hector", "Zainab", "Tyler", "Kayla", "Moses", "Ingrid",
         "Abdul", "Rosa", "Duane", "Mei", "Ahmed", "Grace", "Luis", "Shonda", "Vik", "Ana", "Pedro", "Hannah", "Ken"]
STREETS = ["Birchwood Dr", "Kessler Ave", "Old Mill Rd", "Juniper Ct", "Harbor View Ln", "Delancey St", "Pecan Grove Way",
           "Wexford Pl", "Cottonwood Trl", "Mariposa Blvd", "Granite Hill Rd", "Sycamore Bend", "Lakeshore Pkwy", "Tamarack St"]
CITIES = ["Ridgeview", "Port Ellis", "Millbrook", "Sandy Hollow", "East Arden", "Fox Creek", "Calloway", "Lindale"]

TRAIN_STYLES = [
    "lots of typos and no capital letters",
    "text-speak / slang (u, pls, asap, rn, idk)",
    "non-native English speaker, simple grammar mistakes",
    "very short, under 15 words",
    "rambling, tells a small story before getting to the point",
    "mentions a second minor unrelated thing, but the main request is clearly for this trade",
    "worried and a bit panicky, run-on sentences",
    "vague about the problem at first, then one concrete detail",
    "polite and formal, slightly old-fashioned",
    "mentions price or asks how much it costs",
    "asks if someone can come today or right now",
]
# Styles that appear ONLY in the held-out hard test set.
TEST_ONLY_STYLES = [
    "voice-to-text transcript: no punctuation, a misheard word or two",
    "mixes a few Spanish words into English (Spanglish)",
    "angry, partly in ALL CAPS, complains about a previous company",
    "written by a landlord or property manager about a tenant's unit",
    "written by an adult child on behalf of an elderly parent",
    "downplays it ('probably nothing') even though the situation is clearly as urgent as labelled",
    "two messages pasted together, the second one adds or corrects a detail",
]

URG_DEF = ("emergency = active damage or a safety risk RIGHT NOW (gas smell, sparking, flooding, burst pipe, "
           "no heat in freezing weather with vulnerable people, locked out with a child inside, smoke); "
           "soon = a real problem that can wait a day or a few days; "
           "flexible = quotes, upgrades, maintenance, 'sometime', no time pressure")
MISS_DEF = {
    "address": "street address (a city or ZIP alone does NOT count as given)",
    "phone": "a callback phone number (email alone does NOT count)",
    "preferred_time": "a day or time they are available",
    "problem_details": "enough detail about the problem to dispatch someone",
}


def sample_labels(r, split):
    p_em = 0.42 if split == "test" else 0.45
    u = r.random()
    if u < p_em:
        urgency = "emergency"
        service = r.choice(sorted(EMERG_TRADES))
        scenario = r.choice(EMERG_TRADES[service])
    else:
        urgency = "soon" if u < p_em + (1 - p_em) / 2 else "flexible"
        service = r.choice(TRADES)
        scenario = None
    missing = []
    for k, p in (("address", 0.45), ("phone", 0.4), ("preferred_time", 0.5 if urgency != "emergency" else 0.7),
                 ("problem_details", 0.2 if scenario is None else 0.0)):
        if r.random() < p:
            missing.append(k)
    addr_mode = None
    if "address" in missing:
        addr_mode = r.choice(["none", "city_only", "zip_only"])
    first = r.choice(NAMES) if r.random() < 0.7 else None
    styles = TRAIN_STYLES if split == "train" else TRAIN_STYLES + TEST_ONLY_STYLES * 2
    n_tags = 1 if r.random() < 0.5 else 2
    tags = r.sample(styles, n_tags)
    if split == "test" and not any(t in TEST_ONLY_STYLES for t in tags) and r.random() < 0.6:
        tags[0] = r.choice(TEST_ONLY_STYLES)
    return {"service": service, "urgency": urgency, "missing_info": sorted(missing), "first_name": first,
            "scenario": scenario, "addr_mode": addr_mode, "tags": tags, "channel": r.choice(CHANNELS),
            "city": r.choice(CITIES), "street": f"{r.randint(12, 9890)} {r.choice(STREETS)}",
            "zip": f"{r.randint(10000, 99899)}", "phone": f"{r.choice([214,312,480,503,615,702,813,919])}-555-01{r.randint(0,99):02d}"}


def writer_prompt(L, split):
    given = [k for k in MISS_DEF if k not in L["missing_info"]]
    lines = [
        "Write ONE realistic message that a homeowner sends to a local home-services business.",
        f"Channel: {L['channel']} (match how people write there; voicemail = spoken transcript).",
        f"Trade the message is about: {L['service'].replace('_', ' ')}.",
        f"Urgency: {L['urgency']}. Definitions: {URG_DEF}.",
    ]
    if L["scenario"]:
        lines.append(f"The situation: {L['scenario']}. Make the urgency obvious from the facts, not only from words like 'urgent'.")
    lines.append(f"Writing style: {'; '.join(L['tags'])}.")
    lines.append("MUST include: " + ("; ".join(MISS_DEF[k] for k in given) if given else "nothing in particular") + ".")
    lines.append("MUST NOT include: " + ("; ".join(MISS_DEF[k] for k in L["missing_info"]) if L["missing_info"] else "(no restriction)") + ".")
    if "address" not in L["missing_info"]:
        lines.append(f"Address to use: {L['street']}, {L['city']} {L['zip']} (may be written casually).")
    if "phone" not in L["missing_info"]:
        lines.append(f"Phone to use: {L['phone']} (any format).")
    if L["addr_mode"] == "city_only":
        lines.append(f"Mention only the town ({L['city']}), no street address.")
    elif L["addr_mode"] == "zip_only":
        lines.append(f"Mention only the ZIP code {L['zip']}, no street address.")
    if "problem_details" in L["missing_info"]:
        lines.append("Keep the problem description too vague to dispatch (e.g. 'something's wrong with the ...').")
    lines.append(f"Name: {'sign as ' + L['first_name'] if L['first_name'] else 'do NOT give any name'}.")
    lines.append("Use fake details only: phone numbers in the 555-01xx range, emails at example.com.")
    lines.append('Return only JSON: {"lead": "<the message>"}')
    return "\n".join(lines)


CHECK_SYSTEM = (
    "You label messages sent to a local home-services business. Answer with ONE JSON object only:\n"
    '{"service": "...", "urgency": "...", "missing_info": [...], "first_name": "... or null"}\n'
    "service: exactly one of " + ", ".join(TRADES) + " (the MAIN request).\n"
    "urgency: " + URG_DEF + ".\n"
    "missing_info: the items NOT given in the message, from: address (no street address; a ZIP code or city alone "
    "is not enough), phone (no callback phone number), preferred_time (no day or time they are available), "
    "problem_details (problem too vague to dispatch). [] if nothing is missing.\n"
    "first_name: the customer's own first name if they give it, else null.")


class HardStop(Exception):
    pass


def chat(spec, system, user, max_tokens=900):
    prov, model = spec.split(":", 1)
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    for attempt in range(3):
        try:
            if prov == "oa":
                body = {"model": model, "messages": msgs, "max_completion_tokens": max_tokens + 1500}
                if model.startswith("gpt-5"):
                    body["reasoning_effort"] = "low"
                d = oa_call.call("POST", "/v1/chat/completions", body)
            else:
                d = or_call.call("POST", "/api/v1/chat/completions", {"model": model, "messages": msgs,
                                                                      "max_tokens": max_tokens, "temperature": 1.0})
            return (d["choices"][0]["message"].get("content") or "").strip(), d.get("usage") or {}
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code in (401, 402, 403, 429) or "quota" in msg.lower():
                raise HardStop(f"HTTP {e.code} from {prov}: {msg[:160]}")
            time.sleep(2 + attempt * 3)
        except Exception:
            time.sleep(2 + attempt * 3)
    return None, {}


def parse_json(t):
    if not t:
        return None
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t.strip(), flags=re.S)
    m = re.search(r"\{.*\}", t, flags=re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def one(args):
    idx, L, a = args
    out = {"idx": idx, "labels": L}
    text, u1 = chat(a.writer, None, writer_prompt(L, a.split))
    j = parse_json(text)
    lead = (j or {}).get("lead")
    if not isinstance(lead, str) or len(lead.split()) < 3:
        out["drop"] = "writer_bad"
        return out
    out["lead"] = lead.strip()
    ctext, u2 = chat(a.checker, CHECK_SYSTEM, f"Channel: {L['channel']}\nMessage:\n\"\"\"\n{lead}\n\"\"\"", 300)
    c = parse_json(ctext) or {}
    out["check"] = c
    out["usage"] = [u1, u2]
    ok = (c.get("service") == L["service"] and c.get("urgency") == L["urgency"]
          and sorted(c.get("missing_info") or []) == L["missing_info"])
    if not ok:
        out["drop"] = "label_disagree"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "test"], required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--writer", required=True)
    ap.add_argument("--checker", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    r = random.Random(a.seed)
    labels = [sample_labels(r, a.split) for _ in range(a.n)]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    kept, raw = [], []
    try:
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for res in ex.map(one, [(i, L, a) for i, L in enumerate(labels)]):
                raw.append(res)
                if len(raw) % 50 == 0:
                    print(f"{len(raw)}/{a.n} kept={sum(1 for x in raw if 'drop' not in x)}", flush=True)
    except HardStop as e:
        print("HARD STOP:", e, flush=True)
    pre = "h" if a.split == "test" else "x"
    for res in sorted(raw, key=lambda x: x["idx"]):
        if "drop" in res:
            continue
        L = res["labels"]
        name = res["check"].get("first_name") if isinstance(res["check"].get("first_name"), str) else None
        kept.append({"id": f"{pre}{a.seed}-{res['idx']:05d}", "seed": a.seed, "channel": L["channel"], "lead": res["lead"],
                     "truth": {"service": L["service"], "urgency": L["urgency"], "missing_info": L["missing_info"],
                               "first_name": name},
                     "meta": {"gen_version": GEN_VERSION, "split": a.split, "writer": a.writer, "checker": a.checker,
                              "tags": L["tags"], "scenario": L["scenario"], "addr_mode": L["addr_mode"]}})
    with open(a.out, "w") as f:
        f.writelines(json.dumps(k) + "\n" for k in kept)
    with open(a.out.replace(".jsonl", "_raw.jsonl"), "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in raw)
    from collections import Counter
    drops = Counter(x.get("drop", "kept") for x in raw)
    usage = Counter()
    for x in raw:
        for u in x.get("usage", []):
            usage["prompt_tokens"] += u.get("prompt_tokens", 0) or 0
            usage["completion_tokens"] += u.get("completion_tokens", 0) or 0
            usage["or_cost"] += u.get("cost", 0) or 0
    rep = {"n": a.n, "done": len(raw), "kept": len(kept), "drops": dict(drops), "usage": dict(usage),
           "urgency": dict(Counter(k["truth"]["urgency"] for k in kept)), "writer": a.writer, "checker": a.checker}
    json.dump(rep, open(a.out.replace(".jsonl", "_report.json"), "w"), indent=2)
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
