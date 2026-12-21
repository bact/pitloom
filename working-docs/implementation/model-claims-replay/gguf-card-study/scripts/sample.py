# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Build the stratified sample of GGUF repos. Writes sample.json."""

import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hub import get_json  # noqa: E402

API = "https://huggingface.co/api/models"
from paths import DATA  # noqa: E402

OUT = os.path.join(DATA, "sample.json")
SEED = 761

QUANTISERS = [
    "bartowski",
    "TheBloke",
    "unsloth",
    "lmstudio-community",
    "QuantFactory",
    "mradermacher",
    "MaziyarPanahi",
]
ORIGINALS = ["Qwen", "google", "microsoft", "meta-llama", "mistralai", "ggml-org"]


def ids(url):
    return [m["id"] for m in get_json(url) if not m.get("private")]


def main():
    sample = []
    seen = set()

    def add(lst, stratum, n):
        k = 0
        for i in lst:
            if k >= n:
                break
            if i in seen:
                continue
            seen.add(i)
            sample.append({"id": i, "stratum": stratum})
            k += 1

    top = ids(f"{API}?filter=gguf&sort=downloads&direction=-1&limit=1000")
    add(top[:40], "top_downloads", 40)
    for a in QUANTISERS:
        add(
            ids(f"{API}?author={a}&filter=gguf&sort=downloads&direction=-1&limit=30"),
            f"quantiser:{a}",
            6,
        )
    for a in ORIGINALS:
        add(
            ids(f"{API}?author={a}&filter=gguf&sort=downloads&direction=-1&limit=30"),
            f"original:{a}",
            5,
        )
    rng = random.Random(SEED)
    deep = [i for i in top[200:1000] if i not in seen]
    add(rng.sample(deep, min(25, len(deep))), "longtail:downloads_rank_200_1000", 25)
    recent = ids(f"{API}?filter=gguf&sort=createdAt&direction=-1&limit=1000")
    recent = [i for i in recent if i not in seen]
    add(rng.sample(recent, min(25, len(recent))), "longtail:recent_created", 25)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(sample, fh, indent=1)
    from collections import Counter

    print(len(sample), Counter(s["stratum"].split(":")[0] for s in sample))
    print(Counter(s["stratum"] for s in sample))


if __name__ == "__main__":
    main()
