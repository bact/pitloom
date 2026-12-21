# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The README's numbers that analyse.py's summary.json does not hold, from
data.jsonl, raw*.jsonl and chain*.jsonl (and the private records when
present): the rule outcome per stratum (Markdown), the commit-date checks,
the header key order, the cause evidence, the count-key and source-url
checks, and Hub relation tags naming no stated base (and how many of those
name a stated base's model under another owner)."""

import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norm import card_entries  # noqa: E402
from paths import DATA, PRIVATE  # noqa: E402

# (raw, chain) per sample, in analyse.py's order (the first-listed is kept).
SAMPLES = [
    (os.path.join(DATA, "raw.jsonl"), os.path.join(DATA, "chain.jsonl")),
    (os.path.join(DATA, "raw-bench.jsonl"), os.path.join(DATA, "chain-bench.jsonl")),
    (
        os.path.join(PRIVATE, "raw-private.jsonl"),
        os.path.join(PRIVATE, "chain-private.jsonl"),
    ),
]

HF = re.compile(r"^https?://huggingface\.co/([^/]+/[^/?#]+?)/?$", re.I)


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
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


def combined(rows, read=lambda r: r["status"] == "read"):
    """De-duplicated by repo id, the first-listed sample's record kept."""
    seen, out = set(), []
    for r in rows:
        k = r["id"].lower()
        if k not in seen:
            seen.add(k)
            out.append(r)
    return [r for r in out if read(r)]


def keys_of(value):
    return set(card_entries(value)[0])


def commit_dates():
    """Per sample read, before de-duplication: the README committed after the
    file; the card's base_model at the file's commit against now; each card
    base's own base_model at the file's date against now."""
    c = Counter()
    for raw, chain in SAMPLES:
        evs = {e["id"]: e for e in load(chain)}
        for r in load(raw):
            if "header" not in r:
                continue
            c["reads"] += 1
            ev = evs.get(r["id"], {})
            f = (ev.get("file_commit") or {}).get("date")
            d = (ev.get("readme_commit") or {}).get("date")
            if f and d:
                c["both_dates"] += 1
                c["readme_after_file"] += d > f
            own = ev.get("own_card_at_file_commit")
            if own and "error" not in own:
                c["readme_at_file_commit"] += 1
                c["base_model_changed_since"] += keys_of(
                    own.get("base_model")
                ) != keys_of(r["card"].get("base_model"))
            for b in (ev.get("bases") or {}).values():
                t, now = b.get("at_file_time"), b.get("now")
                if t and now:
                    c["base_card_checks"] += 1
                    c["base_card_changed"] += keys_of(t["base_model"]) != keys_of(
                        now["base_model"]
                    )
    print("commit dates:", dict(c))


def header_order():
    """Combined: complete headers with a tokenizer, those with base keys after
    the first tokenizer.* key, and incomplete reads that reached it."""
    raws = [r for raw, _ in SAMPLES for r in load(raw)]
    rows = combined(raws, read=lambda r: "header" in r)
    late = 0
    done = [r for r in rows if r["header"]["complete"] and r["header_has_tokenizer"]]
    for r in done:
        ko = r["key_order"]
        i = next(j for j, k in enumerate(ko) if k.startswith("tokenizer."))
        late += any(k.startswith("general.base_model.") for k in ko[i:])
    cut = [r for r in rows if not r["header"]["complete"]]
    print(
        f"header order: {len(done)} complete with a tokenizer, {late} with base"
        f" keys after it; {len(cut)} incomplete,"
        f" {sum(r['header_has_tokenizer'] for r in cut)} reached the tokenizer"
    )


def cause_evidence(rows):
    """Combined: the two-level and root causes, by which of B's cards matched."""
    c = Counter()
    for r in combined(rows):
        if r["cause"] == "a:two_levels":
            c["two_levels:" + ("now" if "current" in r["evidence"] else "file")] += 1
        elif r["cause"] == "a:source_is_root":
            c["root:" + ("now" if "(now)" in r["evidence"] else "file")] += 1
    print("cause evidence:", dict(sorted(c.items())))


def no_count_key(rows):
    """Combined: headers with no general.base_model.count beside card bases."""
    n = sum(
        1 for r in combined(rows) if r["header_base_keys"] is None and r["card_keys"]
    )
    print(f"no count key, card bases: {n}")


def stray_relation_tags(rows):
    """Repos whose Hub relation tag (base_model:<relation>:<id>) names no base
    the card states, and of those, the repos where such a tag names a stated
    base's model under another owner (a Hub owner rename: same model name,
    new owner); public samples, and combined with the private corpus. A
    rename of the model name itself is not detectable from the data."""

    def strays(r):
        stated = {k[3:] for k in r["card_keys"] if k.startswith("hf:")}
        tags = r["card_fields"]["hub_tags"] or []
        named = {t.split(":", 2)[2].lower() for t in tags if t.count(":") == 2}
        return named - stated, stated

    def owner_renamed(r):
        stray, stated = strays(r)
        names = {k.split("/")[-1] for k in stated}
        return any(t.split("/")[-1] in names for t in stray)

    public = [r for r in rows if r["source"] != "sbomminbench-private"]
    for label, rs in (("public", combined(public)), ("combined", combined(rows))):
        print(
            f"relation tag naming no stated base ({label}):",
            sum(bool(strays(r)[0]) for r in rs),
            "repos,",
            sum(map(owner_renamed, rs)),
            "naming a stated base's model under another owner",
        )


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
    commit_dates()
    header_order()
    cause_evidence(rows)
    no_count_key(rows)
    count_zero(rows)
    source_url(rows)
    stray_relation_tags(rows)


if __name__ == "__main__":
    main()
