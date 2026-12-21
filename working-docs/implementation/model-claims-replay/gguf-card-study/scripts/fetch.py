# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""For each sampled repo: card fields, chosen GGUF file, header keys -> raw.jsonl."""

import json
import os
import re
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gguf_header import read_header  # noqa: E402
from hub import get_json  # noqa: E402
from paths import DATA as ROOT  # noqa: E402

SPLIT = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", re.I)


AUX = re.compile(
    r"imatrix|mmproj|lora|adapter|mtp|vae|refusal|patch|draft|"
    r"projector|encoder",
    re.I,
)


def candidates(siblings):
    """Model .gguf files in a deterministic order: non-auxiliary paths first
    (imatrix, mmproj, LoRA, MTP, VAE ... anywhere in the path, folders
    included, last), then size, then name. Non-first
    split shards are excluded (they carry no general.* metadata)."""
    cands = []
    for s in siblings:
        n = s["rfilename"]
        if not n.lower().endswith(".gguf"):
            continue
        m = SPLIT.search(n)
        if m and m.group(1) != "00001":
            continue
        size = s.get("size") or (s.get("lfs") or {}).get("size") or 0
        cands.append((bool(AUX.search(n)), size, n))
    cands.sort()
    return cands


def one(entry):
    rid = entry["id"]
    rev = entry.get("rev", "main")
    rec = dict(entry)
    try:
        info = get_json(
            "https://huggingface.co/api/models/"
            + rid
            + ("" if rev == "main" else "/revision/" + rev)
            + "?blobs=true"
        )
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"model api: {e}"
        return rec
    rec["sha"] = info.get("sha")
    rec["gated"] = info.get("gated")
    rec["lastModified"] = info.get("lastModified")
    rec["createdAt"] = info.get("createdAt")
    rec["downloads"] = info.get("downloads")
    cd = info.get("cardData") or {}
    rec["card"] = {
        k: cd.get(k)
        for k in ("base_model", "base_model_relation", "license", "license_name")
        if k in cd
    }
    rec["card_has_yaml"] = bool(cd)
    rec["hub_base_tags"] = [
        t for t in info.get("tags", []) if t.startswith("base_model:")
    ]
    gg = info.get("gguf") or {}
    rec["hub_gguf_summary"] = {
        k: gg.get(k) for k in ("architecture", "total") if k in gg
    }
    cands = candidates(info.get("siblings", []))
    rec["n_gguf_candidates"] = len(cands)
    rec["file"] = cands[0][2] if cands else None
    if info.get("gated"):
        rec["error"] = "gated: skipped"
        return rec
    if not cands:
        rec["error"] = "no gguf file"
        return rec
    try:
        rec["files_skipped"] = []
        # aux and size are read after the loop, for the file it stops at.
        for aux, size, fn in cands[:4]:  # noqa: B007
            h = read_header(rid, fn, rev)
            kv = h.pop("kv")
            gtype = kv.get("general.type")
            if (
                gtype in ("imatrix", "adapter")
                and fn != cands[min(3, len(cands) - 1)][2]
            ):
                rec["files_skipped"].append(f"{fn} (general.type={gtype})")
                continue
            break
        rec["file"], rec["file_size"], rec["file_aux_name"] = fn, size, aux
        rec["header"] = h
        rec["header_general"] = {
            k: v for k, v in kv.items() if k.startswith("general.")
        }
        rec["header_has_tokenizer"] = any(k.startswith("tokenizer.") for k in kv)
        rec["key_order"] = list(kv)
    except Exception as e:  # noqa: BLE001
        rec["error"] = f"header: {type(e).__name__}: {e}"
        rec["trace"] = traceback.format_exc()[-400:]
    return rec


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "sample.json"
    dst = sys.argv[2] if len(sys.argv) > 2 else "raw.jsonl"
    with open(os.path.join(ROOT, src), encoding="utf-8") as fh:
        sample = json.load(fh)
    with ThreadPoolExecutor(8) as ex:
        recs = list(ex.map(one, sample))
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        for r in recs:
            fh.write(json.dumps(r, default=str) + "\n")
    ok = sum(1 for r in recs if "header" in r)
    print("records", len(recs), "headers read", ok)
    if "private" not in dst:
        for r in recs:
            if "error" in r:
                print(r["id"], r["error"])
    else:
        from collections import Counter

        print(Counter(r.get("error", "ok")[:40] for r in recs))


if __name__ == "__main__":
    main()
