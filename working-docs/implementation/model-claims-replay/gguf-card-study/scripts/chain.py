# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Evidence for causes: file/README commit dates, each card base's own card
(now and as of the GGUF file's commit). Writes chain.jsonl."""

import json
import os
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hub import get, get_json  # noqa: E402
from paths import DATA as ROOT  # noqa: E402

API = "https://huggingface.co/api/models/"


def front_matter(text):
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    try:
        d = yaml.safe_load(text[3:end])
        return d if isinstance(d, dict) else {}
    except yaml.YAMLError:
        return {"_yaml_error": True}


def last_commit(repo, path, rev="main"):
    """path's last commit, from the first page of its folder's tree listing."""
    d = os.path.dirname(path)
    url = (
        API
        + repo
        + "/tree/"
        + rev
        + ("/" + urllib.parse.quote(d) if d else "")
        + "?expand=true"
    )
    try:
        for e in get_json(url):
            if e.get("path") == path:
                lc = e.get("lastCommit") or {}
                return {
                    "date": lc.get("date"),
                    "id": lc.get("id"),
                    "title": lc.get("title"),
                }
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}
    return None


def commits(repo):
    """The first page of the commit list only (the Link header is not followed)."""
    try:
        return get_json(API + repo + "/commits/main")
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def card_at(repo, before):
    """Base-model fields of repo's README now and at the last commit <= before."""
    out = {}
    try:
        info = get_json(API + repo)
        cd = info.get("cardData") or {}
        out["now"] = {
            "base_model": cd.get("base_model"),
            "relation": cd.get("base_model_relation"),
            "license": cd.get("license"),
            "gated": info.get("gated"),
        }
    except Exception as e:  # noqa: BLE001
        out["now_error"] = str(e)[:120]
        return out
    cs = commits(repo)
    if isinstance(cs, list) and before:
        older = [c for c in cs if c.get("date") and c["date"] <= before]
        out["n_commits_listed"] = len(cs)
        if older:
            sha = older[0]["id"]
            try:
                txt = get(f"https://huggingface.co/{repo}/raw/{sha}/README.md")
                fm = front_matter(txt)
                out["at_file_time"] = {
                    "commit": sha,
                    "date": older[0]["date"],
                    "base_model": fm.get("base_model"),
                    "relation": fm.get("base_model_relation"),
                }
            except Exception as e:  # noqa: BLE001
                out["at_file_time_error"] = str(e)[:120]
        else:
            out["at_file_time_error"] = (
                "no listed commit before file date (list truncated?)"
            )
    return out


def one(rec):
    if "header" not in rec:
        return {"id": rec["id"]}
    rid = rec["id"]
    ev = {"id": rid}
    rev = rec.get("rev", "main")
    ev["file_commit"] = last_commit(rid, rec["file"], rev)
    ev["readme_commit"] = last_commit(rid, "README.md", rev)
    fdate = (ev["file_commit"] or {}).get("date")
    # GGUF repo's own README as of the file's commit
    fc = (ev["file_commit"] or {}).get("id")
    if fc:
        try:
            fm = front_matter(get(f"https://huggingface.co/{rid}/raw/{fc}/README.md"))
            ev["own_card_at_file_commit"] = {
                "base_model": fm.get("base_model"),
                "relation": fm.get("base_model_relation"),
            }
        except Exception as e:  # noqa: BLE001
            ev["own_card_at_file_commit"] = {"error": str(e)[:120]}
    bm = rec.get("card", {}).get("base_model")
    bases = [bm] if isinstance(bm, str) else bm if isinstance(bm, list) else []
    ev["bases"] = {}
    for b in bases[:5]:
        if isinstance(b, str) and b.count("/") == 1 and not b.startswith("http"):
            ev["bases"][b] = card_at(b, fdate)
    return ev


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "raw.jsonl"
    dst = sys.argv[2] if len(sys.argv) > 2 else "chain.jsonl"
    with open(os.path.join(ROOT, src), encoding="utf-8") as fh:
        recs = [json.loads(x) for x in fh]
    with ThreadPoolExecutor(8) as ex:
        evs = list(ex.map(one, recs))
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        for e in evs:
            fh.write(json.dumps(e, default=str) + "\n")
    print("done", len(evs))


if __name__ == "__main__":
    main()
