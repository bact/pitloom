# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Classify each repo, attribute a cause, score the two rules.

Writes data.jsonl (own Hub sample + public sbomminbench), private/
data-private.jsonl, and summary.json (aggregates only). Without the private
records it writes summary-public.json instead, so the committed summary.json
keeps its private and combined parts."""

import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from norm import card_entries, classify, family, header_entries  # noqa: E402

GENERIC_NAMES = {
    "merged",
    "out",
    "output",
    "model",
    "hf",
    "hf_snapshot",
    "snapshot",
    "tmp",
    "final",
    "checkpoint",
}
from paths import DATA as ROOT  # noqa: E402
from paths import PRIVATE  # noqa: E402

SETS = [
    ("raw.jsonl", "chain.jsonl", "hub"),
    ("raw-bench.jsonl", "chain-bench.jsonl", "sbomminbench"),
    (
        os.path.join(PRIVATE, "raw-private.jsonl"),
        os.path.join(PRIVATE, "chain-private.jsonl"),
        "sbomminbench-private",
    ),
]


def load(p):
    p = os.path.join(ROOT, p)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh]


def keys_of(value):
    return set(card_entries(value)[0])


def base_view(ev, b):
    """B's card base set at file time (preferred) and now."""
    d = (ev.get("bases") or {}).get(b) or {}
    t = d.get("at_file_time")
    now = d.get("now")
    return (
        keys_of(t["base_model"]) if t else None,
        keys_of(now["base_model"]) if now else None,
        d,
    )


def attribute(rec, ev, card, header, cls, notes):  # noqa: C901
    """Return (cause, evidence, truth) for a differing repo.

    truth: 'card_direct' when the card's base is the file's direct parent,
    'header_direct' when the header's is, 'unknown'."""
    g = rec.get("header_general", {})
    complete = rec["header"].get("complete")
    hset, cset = set(header or []), set(card)
    bm = rec["card"].get("base_model")
    bases = [bm] if isinstance(bm, str) else bm if isinstance(bm, list) else []
    hfb = [
        b
        for b in bases
        if isinstance(b, str) and b.count("/") == 1 and not b.startswith("http")
    ]
    if notes:
        loss = "; ".join(notes)
    else:
        loss = None
    if cls == "header_empty_card_has":
        if "general.type" not in g:
            w = (
                "no general.type/name: converter predates general.base_model (2024)"
                " or non-gguf-py writer"
            )
            if "general.name" in g:
                w = (
                    "general.name but no general.type: gguf-py before the 2024"
                    " metadata heuristics (no base_model support)"
                )
            return "e:old_or_foreign_writer", w, "card_direct"
        if g.get("general.type") in ("imatrix", "adapter"):
            return (
                "d:file_not_the_model",
                f"chosen file is general.type={g['general.type']}",
                "card_direct",
            )
        if loss and len(cset) == 1 and next(iter(cset)).startswith("name:"):
            return "c:converter_loss", loss, "card_direct"
        roots, nonroots = [], []
        for b in hfb:
            t, now, d = base_view(ev, b)
            ref = t if t is not None else now
            if ref is None:
                continue
            (roots if not ref else nonroots).append(
                (b, sorted(ref), "at_file_time" if t is not None else "now")
            )
        caveat = (
            ""
            if complete
            else (
                " [header read incomplete at 8 MiB cap:"
                " keys after the tokenizer unseen]"
            )
        )
        if roots and not nonroots:
            return (
                "a:source_is_root",
                f"card base(s) {[r[0] for r in roots]} have no base_model of "
                f"their own ({roots[0][2]}): gguf-py copies the SOURCE card, "
                "which names no parent; "
                f"it never records the conversion source itself" + caveat,
                "card_direct",
            )
        if nonroots:
            nm = str(g.get("general.name"))
            hint = ""
            if nm.lower().split("_")[0] in GENERIC_NAMES or "\\" in nm or ":" in nm:
                hint = (
                    f" general.name {nm!r} is a local directory name:"
                    " converted from a local dir without the README"
                )
            return (
                "c:converter_did_not_read_source_card",
                f"source card(s) name {nonroots}; header has none: converter "
                "input lacked the source README's base_model (local/AWQ/merged "
                f"dir, or stripped).{hint}{caveat}",
                "card_direct",
            )
        return (
            "e:unverified",
            "base card not readable (gated/removed/non-HF id)" + caveat,
            "card_direct",
        )
    if cls == "card_empty_header_has":
        own = ev.get("own_card_at_file_commit") or {}
        if own.get("base_model"):
            return (
                "b:card_edited_after_file",
                f"own card at file commit had {own['base_model']}",
                "header_direct",
            )
        return (
            "d:card_silent",
            f"repo card has no base_model (YAML present: {rec.get('card_has_yaml')}); "
            "header came from the source card",
            "unknown",
        )
    # both non-empty, differ
    for b in hfb:
        t, now, d = base_view(ev, b)
        if t is not None and hset and hset <= (t | cset) and hset & t:
            ed = ""
            if now is not None and now != t:
                ed = f"; B's card changed since (now {sorted(now)}) -> also (b)"
            return (
                "a:two_levels",
                f"header = base(s) of card base {b} as of the file's date "
                f"({sorted(t)}){ed}",
                "card_direct",
            )
        if now is not None and hset and hset <= (now | cset) and hset & now:
            return (
                "a:two_levels",
                f"header = current base(s) of card base {b} ({sorted(now)}); "
                "README history before the file not listed",
                "card_direct",
            )
    own = ev.get("own_card_at_file_commit") or {}
    if own.get("base_model") and keys_of(own["base_model"]) == hset:
        return (
            "b:card_edited_after_file",
            f"own card at file commit = header ({own['base_model']})",
            "unknown",
        )
    if loss:
        return "c:converter_loss", loss, "card_direct"
    gone = [b for b in hfb if not ((ev.get("bases") or {}).get(b) or {}).get("now")]
    if hfb and len(gone) == len(hfb):
        return (
            "a?:two_levels_unverifiable",
            f"card base(s) {hfb} no longer readable on the Hub (removed/renamed), "
            "so the chain "
            f"cannot be checked; header {sorted(hset)} names the likely upstream",
            "unknown",
        )
    for b in hfb:
        bk = b.lower().split("/")[-1]
        if any(h.split("/")[-1] in bk or bk in h.split("/")[-1] for h in hset):
            return (
                "e:sibling_variant",
                f"header {sorted(hset)} is a name-variant sibling of card base {b} "
                "(e.g. BF16 vs plain repo)",
                "unknown",
            )
    det = {
        b: {
            k: ((ev.get("bases") or {}).get(b) or {}).get(k)
            for k in ("now", "at_file_time")
        }
        for b in hfb
    }
    return (
        "e:other",
        f"header {sorted(hset)} vs card {sorted(cset)}; base cards {det}",
        "unknown",
    )


def score(cls, truth, card, header):
    """Per rule: (true direct base demoted/dropped, non-direct base linked as
    direct)."""
    c, h = set(card), set(header or [])
    out = {}
    if cls in ("same", "both_empty"):
        return {"union": (0, 0), "file_wins": (0, 0)}
    if truth == "card_direct":
        # true direct = card set; header-only = ancestors one level up (or other)
        out["union"] = (0, len(h - c))
        out["file_wins"] = (len(c - h), len(h - c))
    elif truth == "header_direct":
        out["union"] = (0, len(c - h))
        out["file_wins"] = (0, 0)
    else:
        out["union"] = (None, None)
        out["file_wins"] = (None, None)
    return out


def lic(keys):
    return set().union(*(family(k) for k in keys))


def main():  # noqa: C901
    rows = defaultdict(list)
    for raw, chain, src in SETS:
        evs = {e["id"]: e for e in load(chain)}
        for rec in load(raw):
            r = {"id": rec["id"], "source": src, "stratum": rec["stratum"]}
            if rec.get("label"):
                r["label"] = rec["label"]
            if rec.get("rev"):
                r["revision"] = rec["rev"]
            r["file"] = rec.get("file")
            r["files_skipped"] = rec.get("files_skipped")
            if "header" not in rec:
                r["status"] = "skipped: " + rec.get("error", "?")[:60]
                rows[src].append(r)
                continue
            card, notes = card_entries(rec["card"].get("base_model"))
            header = header_entries(rec["header_general"])
            cls = classify(card, header)
            r.update(
                status="read",
                header_complete=rec["header"]["complete"],
                header_keys={
                    k: v
                    for k, v in rec["header_general"].items()
                    if k.startswith(("general.base_model", "general.source"))
                    or k
                    in (
                        "general.name",
                        "general.organization",
                        "general.basename",
                        "general.size_label",
                        "general.version",
                        "general.type",
                        "general.repo_url",
                        "general.quantized_by",
                    )
                },
                card_fields={
                    "base_model": rec["card"].get("base_model"),
                    "shape": type(rec["card"].get("base_model")).__name__,
                    "base_model_relation": rec["card"].get("base_model_relation"),
                    "hub_tags": rec.get("hub_base_tags"),
                },
                card_keys=sorted(card),
                header_base_keys=header,
                card_norm_notes=notes,
                classification=cls,
            )
            if cls not in ("same", "both_empty"):
                cause, evid, truth = attribute(
                    rec, evs.get(rec["id"], {}), card, header, cls, notes
                )
            else:
                cause, evid, truth = None, None, None
            r.update(cause=cause, evidence=evid, truth_estimate=truth)
            sc = score(cls, truth, card, header)
            r["rule_outcome"] = {
                k: {"true_direct_dropped": v[0], "nondirect_added": v[1]}
                for k, v in sc.items()
            }
            c, h = set(card), set(header or [])
            r["licence_families"] = {
                "file_wins_demotes": sorted(lic(c - h)),
                "file_wins_family_lost": sorted(lic(c - h) - lic(h)),
                "union_adds": sorted(lic(h - c)),
                "union_family_new": sorted(lic(h - c) - lic(c)),
            }
            ev = evs.get(rec["id"], {})
            r["dates"] = {
                "file_commit": (ev.get("file_commit") or {}).get("date"),
                "readme_commit": (ev.get("readme_commit") or {}).get("date"),
            }
            rows[src].append(r)
    with open(os.path.join(ROOT, "data.jsonl"), "w", encoding="utf-8") as fh:
        for src in ("hub", "sbomminbench"):
            for r in rows.get(src, []):
                fh.write(json.dumps(r, default=str) + "\n")
    private = rows.get("sbomminbench-private", [])
    if private:
        with open(
            os.path.join(PRIVATE, "data-private.jsonl"), "w", encoding="utf-8"
        ) as fh:
            for r in private:
                fh.write(json.dumps(r, default=str) + "\n")
    # combined: dedupe by repo id, hub record first
    seen, comb = set(), []
    for src in ("hub", "sbomminbench", "sbomminbench-private"):
        for r in rows.get(src, []):
            k = r["id"].lower()
            if k in seen:
                continue
            seen.add(k)
            comb.append(r)
    # Only the samples present: no empty private group without its records.
    groups = {g: rs for g, rs in rows.items() if rs}
    groups["combined"] = comb
    summ = {}
    for g, rs in groups.items():
        read = [r for r in rs if r["status"] == "read"]
        s = {
            "n": len(rs),
            "read": len(read),
            "skipped": Counter(r["status"] for r in rs if r["status"] != "read"),
            "class": Counter(r["classification"] for r in read),
            "cause": Counter(r["cause"] for r in read if r["cause"]),
            "class_x_cause": Counter(
                f"{r['classification']} | {r['cause']}" for r in read if r["cause"]
            ),
            "incomplete_header": sum(1 for r in read if not r["header_complete"]),
            "incomplete_and_header_empty": sum(
                1
                for r in read
                if not r["header_complete"] and not r["header_base_keys"]
            ),
            "header_has_base_keys": sum(
                1 for r in read if r["header_base_keys"] is not None
            ),
            "card_has_base": sum(1 for r in read if r["card_keys"]),
            "relation": Counter(
                str(r["card_fields"]["base_model_relation"]) for r in read
            ),
            "shape": Counter(r["card_fields"]["shape"] for r in read),
        }
        for rule in ("union", "file_wins"):
            drop = sum(
                r["rule_outcome"][rule]["true_direct_dropped"] or 0 for r in read
            )
            add = sum(r["rule_outcome"][rule]["nondirect_added"] or 0 for r in read)
            rd = sum(
                1
                for r in read
                if (r["rule_outcome"][rule]["true_direct_dropped"] or 0) > 0
            )
            ra = sum(
                1 for r in read if (r["rule_outcome"][rule]["nondirect_added"] or 0) > 0
            )
            s[rule] = {
                "repos_dropping_true_direct": rd,
                "true_direct_dropped": drop,
                "repos_adding_nondirect": ra,
                "nondirect_added": add,
                "undecidable": sum(
                    1
                    for r in read
                    if r["rule_outcome"][rule]["true_direct_dropped"] is None
                ),
            }
        s["lic_file_wins_demotes_repos"] = sum(
            1 for r in read if r["licence_families"]["file_wins_demotes"]
        )
        s["lic_file_wins_family_lost_repos"] = sum(
            1 for r in read if r["licence_families"]["file_wins_family_lost"]
        )
        s["lic_file_wins_family_lost"] = Counter(
            f for r in read for f in r["licence_families"]["file_wins_family_lost"]
        )
        s["lic_union_family_new_repos"] = sum(
            1 for r in read if r["licence_families"]["union_family_new"]
        )
        s["lic_union_family_new"] = Counter(
            f for r in read for f in r["licence_families"]["union_family_new"]
        )
        s["by_stratum"] = {}
        for st in sorted(
            {r["stratum"].split(":")[0] if g == "hub" else r["stratum"] for r in rs}
        ):
            sub = [
                r
                for r in read
                if (r["stratum"].split(":")[0] if g == "hub" else r["stratum"]) == st
            ]
            s["by_stratum"][st] = {
                "n": sum(
                    1
                    for r in rs
                    if (r["stratum"].split(":")[0] if g == "hub" else r["stratum"])
                    == st
                ),
                "read": len(sub),
                "class": Counter(r["classification"] for r in sub),
            }
        summ[g] = s
    name = "summary.json" if private else "summary-public.json"
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=1, default=str)
    print("wrote", name)
    for g in ("hub", "sbomminbench", "sbomminbench-private", "combined"):
        s = summ.get(g)
        if not s:
            continue
        print("==", g, "n", s["n"], "read", s["read"], dict(s["skipped"]))
        print(" class", dict(s["class"]))
        print(" cause", dict(s["cause"]))
        print(" union", s["union"], "\n file_wins", s["file_wins"])
        print(
            " lic",
            s["lic_file_wins_demotes_repos"],
            s["lic_file_wins_family_lost_repos"],
            dict(s["lic_file_wins_family_lost"]),
            s["lic_union_family_new_repos"],
            dict(s["lic_union_family_new"]),
        )
        print(
            " incomplete",
            s["incomplete_header"],
            "incomplete&empty",
            s["incomplete_and_header_empty"],
        )


if __name__ == "__main__":
    main()
