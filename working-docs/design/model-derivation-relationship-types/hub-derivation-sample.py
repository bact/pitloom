# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Count, from the public Hugging Face Hub API, the models that name each of
a few base models under each ``base_model_relation``, and sample the cards of
adapters and fine-tunes: does the card state the relation, or does the Hub
infer it; does an adapter repository hold ``adapter_config.json``.

Anonymous requests only, with a generic client name, a pause between
requests and a page cap. Standard library only. Run:

    python hub-derivation-sample.py data/hub-sample.json

See also: ../model-derivation-relationship-types.md (the proposal this
evidence is for).
"""

from __future__ import annotations

import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API = "https://huggingface.co/api/models"
USER_AGENT = "spdx-lineage-research/0.1"
PAUSE_S = 1.5
RETRIES = 4
PAGE_LIMIT = 1000
MAX_PAGES = 5  # at most 5,000 models counted per base and relation
SAMPLE_PER_BASE = 5  # cards sampled per base, for adapters and fine-tunes

BASES = [
    "meta-llama/Llama-3.1-8B-Instruct",
    "meta-llama/Llama-3.2-1B-Instruct",
    "Qwen/Qwen2.5-7B-Instruct",
    "mistralai/Mistral-7B-Instruct-v0.2",
    "google/gemma-2-9b-it",
    "microsoft/Phi-3-mini-4k-instruct",
    "google-bert/bert-base-uncased",
    "openai/whisper-large-v3",
    "google/vit-base-patch16-224-in21k",
    "stabilityai/stable-diffusion-xl-base-1.0",
]
RELATIONS = ["finetune", "adapter", "quantized", "merge"]

requests_made = 0
rate_limit_waits = 0


def _wait_s(err: urllib.error.HTTPError) -> int:
    """Seconds until the rate-limit window *err* names resets."""
    match = re.search(r";t=(\d+)", err.headers.get("RateLimit") or "")
    return int(match.group(1)) + 5 if match else 120


def _get(url: str) -> tuple[Any, str | None]:
    """GET *url* as JSON; return the body and the ``rel="next"`` link. On
    HTTP 429, wait for the window the server names, then retry."""
    global requests_made, rate_limit_waits
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(RETRIES + 1):
        time.sleep(PAUSE_S)
        requests_made += 1
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                link = resp.headers.get("Link") or ""
                body = json.load(resp)
            break
        except urllib.error.HTTPError as err:
            with err:
                if err.code != 429 or attempt == RETRIES:
                    raise
                wait = _wait_s(err)
            rate_limit_waits += 1
            print(f"rate-limited; waiting {wait} s", file=sys.stderr)
            time.sleep(wait)
    nxt = None
    for part in link.split(","):
        if 'rel="next"' in part:
            nxt = part.split(";")[0].strip().strip("<>")
    return body, nxt


def _list_url(base: str, relation: str) -> str:
    query = {
        "filter": f"base_model:{relation}:{base}",
        "limit": str(PAGE_LIMIT),
        "sort": "downloads",
        "direction": "-1",
    }
    return f"{API}?{urllib.parse.urlencode(query)}"


def count(base: str, relation: str) -> tuple[int, bool, list[str]]:
    """The number of models naming *base* under *relation* (capped), whether
    the cap was hit, and the ids of the most downloaded few."""
    url: str | None = _list_url(base, relation)
    total, pages, top = 0, 0, []
    while url and pages < MAX_PAGES:
        body, url = _get(url)
        pages += 1
        total += len(body)
        if pages == 1:
            top = [m["id"] for m in body[:SAMPLE_PER_BASE]]
    return total, url is not None, top


def _relation_tags(tags: list[str]) -> list[str]:
    return sorted({t.split(":")[1] for t in tags if t.count(":") >= 2})


def card(model_id: str) -> dict[str, Any]:
    """What the card and the files of *model_id* say."""
    body, _ = _get(f"{API}/{urllib.parse.quote(model_id, safe='/')}")
    data = body.get("cardData") or {}
    files = {s.get("rfilename", "") for s in body.get("siblings") or []}
    return {
        "id": model_id,
        "card_relation": data.get("base_model_relation"),
        "card_states_base": bool(data.get("base_model")),
        "hub_relations": _relation_tags(
            [t for t in body.get("tags") or [] if t.startswith("base_model:")]
        ),
        "adapter_config": "adapter_config.json" in files,
        "license_tag": next(
            (t[8:] for t in body.get("tags") or [] if t.startswith("license:")),
            None,
        ),
    }


def main(out_path: str) -> None:
    started = datetime.datetime.now(datetime.timezone.utc)
    counts: dict[str, dict[str, Any]] = {}
    sample_ids: dict[str, list[str]] = {"adapter": [], "finetune": []}
    for base in BASES:
        counts[base] = {}
        for relation in RELATIONS:
            n, capped, top = count(base, relation)
            counts[base][relation] = {"count": n, "capped": capped}
            if relation in sample_ids:
                sample_ids[relation] += top
    samples = {rel: [card(m) for m in ids] for rel, ids in sample_ids.items()}
    result = {
        "queried_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "api": API,
        "list_query": "filter=base_model:<relation>:<base>&limit=1000"
        "&sort=downloads&direction=-1, following Link rel=next",
        "page_cap": MAX_PAGES * PAGE_LIMIT,
        "requests": requests_made,
        "rate_limit_waits": rate_limit_waits,
        "counts": counts,
        "samples": samples,
    }
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
        fh.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
