#!/usr/bin/env python3
"""Seeded synthetic lead generator for Halo Coach (v2).

Usage:
  python3 gen_leads.py --seed 1 --n 100 [--out leads.jsonl]
  python3 gen_leads.py --stats            # phrasing counts per trade+urgency

Each output line:
  {"id", "seed", "channel", "lead" (text the model sees),
   "truth": {"service", "urgency", "missing_info", "first_name"},
   "meta": {"gen_version", "style", "template"}}
`truth` is the label (schema unchanged from v1). `meta` is for analysis only;
eval/score.py ignores it.

Deterministic per (seed, n): only random.Random(seed) is used and every choice
is made from a list in a fixed order. Judges can regenerate any seed, or draw a
brand-new seed for fresh items. All people, phones and addresses are made up;
phones use the fictional 555-01xx range, emails use example.com.

v2 (2026-12-03): many more problem phrasings per trade+urgency (alternation
templates in phrasebank.py), 4 new trades (chimney, pool_spa, window_glass,
fencing), customer styles (neutral, terse, chatty, typos, panicked, formal),
email subject lines, and harder missing-info cases (city-only location,
"call me back" with no number, email but no phone, ZIP-only, street-only).
v2.1 (2026-12-03): ZIP-only and city-only locations are NOT an address any more
(a crew can't be dispatched to a ZIP): "address" stays in missing_info and the
reply must ask for the street address. Street-only still counts as an address.
"""
import argparse, json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from phrasebank import (PROBLEMS, VAGUE, VAGUE_URG, FIRST, LAST, STREETS, CITIES, TIMES,  # noqa: E402
                        TIMES_EMERG, OPENERS, CLOSERS, FILLER, PANIC, CHANNELS, STYLES, MISSPELL,
                        TRADES)

GEN_VERSION = "v2.1"
URGENCIES = ("emergency", "soon", "flexible")
_ALT = re.compile(r"\{([^{}]*)\}")


# ---------------------------------------------------------------- templates
def expand(template, r):
    """Fill every {a|b|c} slot with one option (seeded)."""
    out = _ALT.sub(lambda m: r.choice(m.group(1).split("|")), template)
    return re.sub(r"\s+", " ", out).strip()


def all_expansions(template):
    """Every distinct expansion of one template."""
    outs, pos = [""], 0
    for m in _ALT.finditer(template):
        lit = template[pos:m.start()]
        outs = [o + lit + opt for o in outs for opt in m.group(1).split("|")]
        pos = m.end()
    return sorted({re.sub(r"\s+", " ", o + template[pos:]).strip() for o in outs})


def phrasing_counts():
    """trade -> urgency -> {templates, phrasings} (distinct problem sentences, before styles)."""
    res = {}
    for t in TRADES:
        res[t] = {}
        for u in URGENCIES:
            uniq = set()
            for tpl in PROBLEMS[t][u]:
                uniq.update(all_expansions(tpl))
            res[t][u] = {"templates": len(PROBLEMS[t][u]), "phrasings": len(uniq)}
    return res


# ---------------------------------------------------------------- noise
def add_typos(text, r, rate=0.12):
    out = []
    for w in text.split(" "):
        core = w.strip(".,!?:").lower()
        if core in MISSPELL and r.random() < 0.5:
            w = w.lower().replace(core, MISSPELL[core], 1)
        elif len(core) > 4 and not any(c.isdigit() for c in w) and r.random() < rate:
            i = r.randrange(1, len(w) - 2)
            op = r.randrange(3)
            if op == 0:
                w = w[:i] + w[i + 1] + w[i] + w[i + 2:]   # swap adjacent letters
            elif op == 1:
                w = w[:i] + w[i + 1:]                     # drop a letter
            else:
                w = w[:i] + w[i] + w[i:]                  # double a letter
        out.append(w)
    return " ".join(out)


def make_phone(r):
    area, last = r.randint(201, 989), f"01{r.randint(0, 99):02d}"
    return [f"({area}) 555-{last}", f"{area}-555-{last}", f"{area}.555.{last}",
            f"{area} 555 {last}"][r.randrange(4)]


def make_address(r):
    """Address PRESENT = a street address (with or without city/ZIP). SPEC.md v2.1:
    a ZIP code or city alone is NOT enough to dispatch, so those go through
    address_distractor() and the label keeps "address" missing."""
    num, street = r.randint(10, 9899), r.choice(STREETS)
    city, zipc = r.choice(CITIES), r.randint(10000, 99899)
    kind = r.choices(["full", "street_city", "street_zip", "street_only"], [5, 2, 1, 1])[0]
    lead = r.choice(["We're at", "Address is", "I'm at", "Located at", "The house is at", "Address:"])
    if kind == "full":
        return f"{lead} {num} {street}, {city} {zipc}."
    if kind == "street_city":
        return f"{lead} {num} {street} in {city}."
    if kind == "street_zip":
        return f"{lead} {num} {street}, {zipc}."
    return f"{lead} {num} {street}."


def address_distractor(r):
    """Location-ish text that is NOT a full address (address stays missing):
    city-only or ZIP-only (v2.1: ZIP-only no longer counts as an address)."""
    city, zipc = r.choice(CITIES), r.randint(10000, 99899)
    return r.choice([f"We're in {city}.", f"Out in the {city} area.", f"We live near downtown {city}.",
                     f"I'm on the north side of {city}.",
                     f"Zip is {zipc}.", f"We're in the {zipc} zip code.", f"ZIP {zipc}."])


def phone_distractor(r, first, last):
    """Contact-ish text with NO phone number (phone stays missing)."""
    user = (first or "home").lower() + (last or "owner").lower()[:3]
    return r.choice(["Please call me back.", "Call me when you can.", "Give me a ring.",
                     f"My email is {user}@example.com.", "You can message me here.", "Text me back please."])


# ---------------------------------------------------------------- lead
def make_lead(r, idx, seed):
    trade = r.choice(TRADES)
    urgency = r.choice([u for u in URGENCIES if PROBLEMS[trade][u]])
    first, last = r.choice(FIRST), r.choice(LAST)
    channel = r.choice(CHANNELS)
    style = r.choice([s for s in STYLES if s != "panicked" or urgency == "emergency"])
    vague = r.random() < 0.18
    has_address = r.random() < 0.55
    has_phone = r.random() < (0.8 if channel in ("sms", "voicemail") else 0.55)
    has_time = r.random() < (0.45 if urgency != "emergency" else 0.25)
    give_name = r.random() < 0.85
    distract_addr = (not has_address) and r.random() < 0.45
    distract_phone = (not has_phone) and r.random() < 0.35

    missing = []
    if not has_address: missing.append("address")
    if not has_phone: missing.append("phone")
    if not has_time: missing.append("preferred_time")
    if vague: missing.append("problem_details")

    # --- problem segment (only this part gets typos)
    template = None
    if vague:
        body = [r.choice(VAGUE[trade]) + ".", r.choice(VAGUE_URG[urgency]).capitalize() + "."]
    else:
        template = r.choice(PROBLEMS[trade][urgency])
        prob = expand(template, r)
        if style == "formal":
            pre = (["I am writing because ", "I would like to report that ", ""] if urgency != "flexible"
                   else ["I am writing to ask about this: ", "We are interested in the following: ", ""])
        elif urgency != "flexible":
            pre = ["", "Help, ", "Hoping you can help, ", "So ", "Basically ", "Ugh, "]
        else:
            pre = ["", "Quick question, ", "Hi, ", "Wondering about this: ", "Not urgent but "]
        body = [r.choice(pre) + prob + "."]
        if urgency == "emergency" and r.random() < 0.5:
            body.append(r.choice(["Please come ASAP.", "This is urgent!", "Can someone come right now?",
                                  "It's getting worse.", "We need help now."]))
        if urgency == "soon" and r.random() < 0.3:
            body.append(r.choice(["Not an emergency but it needs fixing.", "Can wait a day or two.",
                                  "Hoping to get it sorted this week."]))
        if urgency == "flexible" and r.random() < 0.5:
            body.append(r.choice(["No rush.", "Just getting quotes for now.", "Not urgent.",
                                  "Planning ahead.", "Whenever works."]))
    if style == "chatty":
        fill = [FILLER[i] for i in sorted(r.sample(range(len(FILLER)), r.choice([1, 2])))]
        body = ([fill[0]] + body + fill[1:]) if r.random() < 0.5 else (body + fill)
    body_text = " ".join(body)
    if style == "typos":
        body_text = add_typos(body_text, r)

    # --- greeting / name
    parts = []
    if style == "panicked":
        parts.append(r.choice(PANIC))
    elif style == "formal":
        parts.append(r.choice(["Hello,", "Good morning,", "Dear team,"]))
    elif style != "terse":
        parts.append(r.choice(OPENERS))
    if give_name:
        if style == "terse":
            parts.append(r.choice([f"{first} here.", f"{first}:", f"- {first}"]))
        elif style == "formal":
            parts.append(f"My name is {first} {last}.")
        else:
            parts.append(r.choice([f"this is {first}.", f"my name is {first} {last}.", f"{first} here.",
                                   f"it's {first}.", f"{first} {last} here."]))
    parts.append(body_text)

    # --- contact details (kept clean so labels stay exact), shuffled order
    contact = []
    if has_address:
        contact.append(make_address(r))
    elif distract_addr:
        contact.append(address_distractor(r))
    if has_phone:
        contact.append(r.choice(["Call me at", "My number is", "Text or call", "Reach me at", "Cell:",
                                 "You can call", "Phone"]) + f" {make_phone(r)}.")
    elif distract_phone:
        contact.append(phone_distractor(r, first if give_name else None, last if give_name else None))
    if has_time:
        pool = TIMES_EMERG if (urgency == "emergency" and r.random() < 0.5) else TIMES
        contact.append(r.choice(pool) + ".")
    r.shuffle(contact)
    parts += contact

    if style == "formal":
        parts.append(r.choice(["Thank you for your time.", "Kind regards.", "I look forward to your reply."]))
        if give_name and r.random() < 0.6:
            parts.append(f"{first} {last}")
    elif style != "terse":
        parts.append(r.choice(CLOSERS))

    text = " ".join(p.strip() for p in parts if p and p.strip())
    if style == "terse":
        text = re.sub(r"\b(hi|hello|hey|please|thanks|thank you)\b[,.!]?\s*", "", text, flags=re.I).strip()
    if style == "panicked":
        text = re.sub(r"\.(\s|$)", lambda m: r.choice([".", "!", "!!"]) + m.group(1), text)
    text = text[0].upper() + text[1:]
    if channel in ("sms", "facebook_dm", "instagram_dm") and r.random() < 0.4:
        text = text.lower()
    if channel == "voicemail":
        text = "[Voicemail transcript] " + text.replace("!!", ".").replace("!", ".")
    if channel == "email" and r.random() < 0.5:
        subj = r.choice(["Service request", "Quote request", "Need help",
                         trade.replace("_", " ") + " question", "Request", "Inquiry"])
        text = f"Subject: {subj}\n\n{text}"

    tpl_id = None if vague else f"{trade}/{urgency}/{PROBLEMS[trade][urgency].index(template)}"
    return {"id": f"s{seed}-{idx:05d}", "seed": seed, "channel": channel, "lead": text,
            "truth": {"service": trade, "urgency": urgency, "missing_info": sorted(missing),
                      "first_name": first if give_name else None},
            "meta": {"gen_version": GEN_VERSION, "style": style, "template": tpl_id}}


def generate(seed, n):
    r = random.Random(seed)
    return [make_lead(r, i, seed) for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", default="-")
    ap.add_argument("--stats", action="store_true", help="print phrasing counts per trade+urgency")
    a = ap.parse_args()
    if a.stats:
        print(json.dumps(phrasing_counts(), indent=1))
        return
    if a.seed is None:
        ap.error("--seed is required")
    out = sys.stdout if a.out == "-" else open(a.out, "w")
    for item in generate(a.seed, a.n):
        out.write(json.dumps(item) + "\n")
    if out is not sys.stdout:
        out.close()


if __name__ == "__main__":
    main()
