# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tables the README adds to analyse.py's summary, from data.jsonl (and the
private records when present): the rule outcome per stratum, the README
commit dates, and the general.source.url check. Prints Markdown."""

import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import DATA, PRIVATE  # noqa: E402

HF = re.compile(r"^https?://huggingface\.co/([^/]+/[^/?#]+?)/?$", re.I)


def load(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(x) for x in fh]


def stratum(r):
    """A Hub stratum as the README groups it; a benchmark one as written."""
    s = r["stratum"]
    if r["source"] == "hub" and s.startswith(("longtail", "top")):
        return s.split(":")[0]
    return s


def per_stratum(rows):
    """Per stratum, before de-duplication: repos read, repos where each rule
    drops the true direct base, where a non-direct base is linked, and where
    file wins loses a licence family from the strong links."""
    out = {}
    for r in rows:
        if r["status"] != "read":
            continue
        c = out.setdefault(stratum(r), Counter())
        ro = r["rule_outcome"]
        c["read"] += 1
        c["file_wins"] += (ro["file_wins"]["true_direct_dropped"] or 0) > 0
        c["union"] += (ro["union"]["true_direct_dropped"] or 0) > 0
        c["level"] += (ro["union"]["nondirect_added"] or 0) > 0
        c["lost"] += bool(r["licence_families"]["file_wins_family_lost"])
    print("| stratum | read | file wins drops | union drops | level | lost |")
    print("|---|---|---|---|---|---|")
    for s, c in out.items():
        print(
            f"| {s} | {c['read']} | {c['file_wins']} | {c['union']} "
            f"| {c['level']} | {c['lost']} |"
        )


def combined(rows):
    """De-duplicated by repo id, the first-listed sample's record kept."""
    seen, out = set(), []
    for r in rows:
        k = r["id"].lower()
        if k not in seen:
            seen.add(k)
            out.append(r)
    return [r for r in out if r["status"] == "read"]


def source_url(rows):
    """general.source.url beside the card's bases (combined)."""
    c = Counter()
    for r in combined(rows):
        u = (r["header_keys"] or {}).get("general.source.url")
        if not isinstance(u, str):
            continue
        m = HF.match(u.strip())
        key = "hf:" + m.group(1).lower() if m else "url:" + u
        c["has"] += 1
        c["names_a_card_base" if key in r["card_keys"] else "other"] += 1
        c["class:" + r["classification"]] += 1
    print("general.source.url:", dict(sorted(c.items())))


def count_zero(rows):
    """Headers that state general.base_model.count 0 (combined)."""
    zero = [
        r
        for r in combined(rows)
        if (r["header_keys"] or {}).get("general.base_model.count") == 0
    ]
    with_card = sum(1 for r in zero if r["card_keys"])
    print(f"count 0: {len(zero)} files, {with_card} beside a card naming bases")


def main():
    public = load(os.path.join(DATA, "data.jsonl"))
    private = load(os.path.join(PRIVATE, "data-private.jsonl"))
    rows = public + private
    print(f"records: {len(public)} public, {len(private)} private")
    per_stratum(rows)
    source_url(rows)
    count_zero(rows)


if __name__ == "__main__":
    main()
