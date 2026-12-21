# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the two local benchmark corpora (read-only) into pinned samples.
The private sample is written under private/ and never committed."""

import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import DATA, PRIVATE  # noqa: E402


def corpora():
    """Usage: bench_sample.py PUBLIC_ENTRIES_DIR [PRIVATE_ENTRIES_DIR], each a
    checkout's data/entries/huggingface/ folder."""
    out = {"sbomminbench": os.path.join(sys.argv[1], "")}
    if len(sys.argv) > 2:
        out["sbomminbench-private"] = os.path.join(sys.argv[2], "")
    return out


def main():
    for name, root in corpora().items():
        out = []
        files = sorted(
            f
            for f in glob.glob(root + "**/*.json", recursive=True)
            if "gguf" in os.path.relpath(f, root).lower()
        )
        for i, f in enumerate(files):
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            purl = d["id"]
            repo, rev = purl[len("pkg:huggingface/") :].rsplit("@", 1)
            rec = {
                "id": repo,
                "rev": d["platform"].get("version") or rev,
                "stratum": f"{name}:{d.get('stratum')}",
                "bench_rank": d.get("rank"),
                "bench_retrieved_at": d["platform"].get("retrieved_at"),
                "bench_base_model_facts": (
                    "none recorded (no base_model in observations/expected)"
                ),
            }
            if name.endswith("private"):
                rec["label"] = f"private-{i + 1:03d}"
            out.append(rec)
        if name.endswith("private"):
            os.makedirs(PRIVATE, exist_ok=True)
            dst = os.path.join(PRIVATE, "sample-private.json")
        else:
            dst = os.path.join(DATA, "sample-bench.json")
        with open(dst, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1)
        print(name, len(out))


if __name__ == "__main__":
    main()
