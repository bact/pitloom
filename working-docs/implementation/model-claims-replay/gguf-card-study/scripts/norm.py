# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Normalise card and header base-model entries the way gguf-py does."""

import re

# gguf-py 0.19.0 (pip install gguf==0.19.0), the converter's own code.
from gguf.metadata import Metadata

HF = re.compile(r"^https?://huggingface\.co/([^/]+/[^/?#]+?)/?$", re.I)

# Base-model families whose own licence travels with derivatives (custom or
# restrictive terms an SBOM consumer must see).
LICENCE_FAMILIES = {
    "llama": "Llama community licence",
    "gemma": "Gemma terms",
    "qwen": "Qwen licence (some sizes)",
    "mistral": "Mistral (some MRL)",
    "codestral": "Mistral MNPL",
    "nemotron": "NVIDIA open model licence",
    "deepseek": "DeepSeek licence",
    "phi": "MIT (Microsoft)",
    "falcon": "Falcon licence",
    "glm": "GLM licence",
    "minimax": "MiniMax licence",
    "flux": "FLUX licence",
    "lfm": "LFM licence",
    "command-r": "CC-BY-NC",
    "olmo": "Apache-2.0 (AI2)",
}

# Model names that name a family without containing its string, or that
# contain a family string without being that family (matched on the name only).
# None: no licence family. TinyLlama is trained from scratch under Apache-2.0;
# CodeLlama is a Llama derivative and stays Llama.
FAMILY_ALIASES = {
    "devstral": "mistral",
    "magistral": "mistral",
    "mathstral": "mistral",
    "ministral": "mistral",
    "mixtral": "mistral",
    "pixtral": "mistral",
    "voxtral": "mistral",
    "tinyllama": None,
}

# Words that only contain a family string ("dolphin" is not Phi, "selfmerge" is
# not LFM): masked before the family strings are matched.
NOT_A_FAMILY = ("dolphin", "selfmerge")

_MASK = re.compile(
    "|".join(
        re.escape(w)
        for w in sorted([*FAMILY_ALIASES, *NOT_A_FAMILY], key=len, reverse=True)
    )
)


def family(key):
    """Every licence family the key's model name (its last path part) names,
    as a set (empty if none). The owner is not matched, so an owner such as
    "unsloth-llama" names none. Aliases and NOT_A_FAMILY words are masked
    first, all at once, so no family takes precedence over another."""
    name = key.lower().split("/")[-1]
    found = set()

    def mask(m):
        f = FAMILY_ALIASES.get(m.group(0))
        if f:
            found.add(f)
        return " "

    rest = _MASK.sub(mask, name)
    found.update(f for f in LICENCE_FAMILIES if f in rest)
    return found


def card_entries(value):
    """Card base_model value -> list of normalised keys, plus loss notes."""
    if value is None:
        return [], []
    vals = (
        [value]
        if isinstance(value, str)
        else value
        if isinstance(value, list)
        else None
    )
    if vals is None:
        return [], [f"unhandled shape {type(value).__name__}"]
    keys, notes = [], []
    for v in vals:
        if isinstance(v, str):
            keys.append(card_key(v, notes))
        else:
            notes.append(f"non-string entry {type(v).__name__}")
    return keys, notes


def card_key(model_id, notes):
    m = HF.match(model_id.strip())
    if m:
        return "hf:" + m.group(1).lower()
    if model_id.startswith(("http://", "https://", "ssh://")):
        notes.append(f"non-HF url {model_id}")
        return "url:" + model_id.lower().rstrip("/")
    if model_id.count("/") == 1 and " " not in model_id:
        return "hf:" + model_id.strip().lower()
    if "/" in model_id or model_id.startswith((".", "~")):
        notes.append(f"path-like id {model_id!r}")
    else:
        notes.append(f"one-part id {model_id!r}")
    # gguf-py: one-part id -> only a title-cased name, no repo_url
    return "name:" + Metadata.id_to_title(model_id).lower()


def header_entries(general):
    n = general.get("general.base_model.count")
    if n is None:
        return None
    out = []
    for i in range(int(n)):
        p = f"general.base_model.{i}."
        repo = general.get(p + "repo_url")
        url = general.get(p + "url")
        name = general.get(p + "name")
        key = None
        for u in (repo, url):
            if isinstance(u, str):
                m = HF.match(u.strip())
                if m:
                    key = "hf:" + m.group(1).lower()
                    break
        if key is None and isinstance(repo, str):
            key = "url:" + repo.lower().rstrip("/")
        if key is None and isinstance(name, str):
            key = "name:" + name.lower()
        if key is None:
            key = f"empty:{i}"
        out.append(key)
    return out


def classify(card, header):
    c, h = set(card), set(header or [])
    if not c and not h:
        return "both_empty"
    if c == h:
        return "same"
    if not h:
        return "header_empty_card_has"
    if not c:
        return "card_empty_header_has"
    if h < c:
        return "header_subset_of_card"
    if c < h:
        return "card_subset_of_header"
    if not (c & h):
        return "disjoint"
    return "overlap_different"
