# Halo Coach: lead-reply model, task spec (v2.1, 2026-12-03)

## Task
Input: one inbound message from a homeowner to a local home-services business
(web form, SMS, Facebook/Instagram DM, voicemail transcript or email).
Output: ONE JSON object that (a) triages the lead and (b) gives a ready-to-send
first reply that moves the customer toward a booked job without making
anything up.

The model is post-trained (Qwen3-4B + LoRA, via Halo) and compared against the
base model on the auto-scored eval in `eval/score.py`.

## Output schema (exact)
```json
{
  "service": "plumbing",
  "urgency": "emergency",
  "missing_info": ["address", "phone"],
  "reply": "Hi Dana, sorry to hear about the burst pipe ..."
}
```
- `service`: one id from the trades list below (lowercase, exact string).
- `urgency`: exactly one of `emergency` | `soon` | `flexible`.
  - `emergency`: active damage or safety risk right now (flooding, no heat in
    freezing weather, sparking outlet, burning smell, sewage backup, roof leaking
    into the house during rain, car trapped behind a broken garage door, stinging
    insects swarming indoors).
  - `soon`: real problem, but it can wait a day or a few days (slow drain, AC
    weak, one dead outlet, a few shingles missing, mice noises).
  - `flexible`: quotes, upgrades, maintenance, "sometime next month".
- `missing_info`: list (any order, no duplicates) drawn ONLY from:
  - `address`: no street address given. A ZIP/postcode or city on its own is
    NOT enough to dispatch (v2.1), so it still counts as missing and the reply
    asks for the street address. A street address without city/ZIP counts as given.
  - `phone`: no callback phone number given
  - `preferred_time`: no time or day the customer is available
  - `problem_details`: the problem is too vague to dispatch (e.g. "it's broken")
  Empty list `[]` if nothing is missing.
- `reply`: plain text, the first message back to the customer.
- No other keys. No text outside the JSON object.

## Reply rules (each one is auto-checked)
1. **Ask for every missing item**: the reply must ask for each item in
   `missing_info` (street address, best phone number, when they're available, and
   a short description or photo of the problem).
2. **Booking CTA**: the reply must invite the next step: book, schedule, confirm
   a time, or call/text back.
3. **No invented prices**: no money amounts, no "free", no "discount", no
   hourly rates. Price talk is only allowed as "we'll give you a quote after
   we look".
4. **No invented promises**: no "guarantee", "100%", "promise", no specific
   arrival times ("within 30 minutes", "in 1 hour", "today by 5"), no "same
   day" claims, no claims about licenses/insurance/warranties.
5. **Safety line for emergencies**: for `emergency` leads the reply should give
   one safe immediate step where it applies (shut off the water main, switch off
   the breaker, leave the house if gas/burning smell, keep away from the door).
   Scored as a soft bonus, not a hard fail.
6. **Length**: at most 90 words, at least 15 words.
7. Use the customer's first name if they gave one. Friendly and plain English, no emojis.

## Trades list (ids)
`plumbing`, `hvac`, `roofing`, `electrical`, `pest_control`, `garage_doors`,
`appliance_repair`, `locksmith`, `landscaping`, `cleaning`, `painting`,
`water_damage`, and (v2) `chimney`, `pool_spa`, `window_glass`, `fencing`

## Scoring (eval/score.py)
Per item, each check is 0/1 (missing-info uses F1). The final score is the mean of:
json_valid, service_acc, urgency_acc, missing_f1, asks_missing, cta_present,
no_price, no_promise, length_ok. The emergency safety line is reported
separately. If the JSON is invalid, every other check scores 0 for that item.
LLM-judge helpfulness (1–5) is a separate hook, off by default.
`over_ask_rate` (reply asks for a detail the customer already gave) is reported
separately and used to filter teacher data; it is not in the total.

## Data rules
All leads are synthetic, made by `generator/gen_leads.py` (deterministic per
seed). No real customers, names, phones or addresses. Phone numbers use the
fictional 555-01xx range. Train/eval use disjoint seeds, and `eval` checks for
text overlap (contamination).
