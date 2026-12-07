# real_test_v1: real human-written test set (153)

Questions homeowners posted on Home Improvement Stack Exchange (diy.stackexchange.com), taken from the public dump
flax-sentence-embeddings/stackexchange_title_body_jsonl (diy.stackexchange.com.jsonl.gz). Stack Exchange user
content is licensed CC BY-SA; every row keeps its source, source index and tags. Title + body are used verbatim as
the customer message (links, e-mails and phone-like numbers removed; the dump carries no usernames).

Built by generator/build_real_test.py --per-trade 30 --seed 9001: 480 candidates (30 per trade, picked by tags),
each labelled by gpt-5.5 and gpt-5.4 with the student's rules; kept only when both say it is a real job request
and agree on service, urgency and missing_info. Kept 153 (289 not a request, 38 label disagreements).
leads_labels_raw.jsonl holds both models' raw labels for all 480. contamination.json: 0 exact and 0 shared 8-grams
with all 4,858 training leads. Only 6 emergencies, so the safety line is not measured on this set.
