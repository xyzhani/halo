# train_v1
GitHub's upload limit forces the SFT set into two parts. Rebuild it with:

    cat train.part1.jsonl train.part2.jsonl > train.jsonl

train.jsonl: 3,723 examples (seeds 1000-1037). val.jsonl: 196 (held-out seeds 1038-1039).
raw.jsonl is the unfiltered teacher output; see filter_report.json for how 3,919 of 4,000 were kept.
