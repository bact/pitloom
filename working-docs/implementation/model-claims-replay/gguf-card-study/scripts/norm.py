# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Normalise card and header base-model entries the way gguf-py does."""

import re
from itertools import pairwise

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

# Tokens that name a family member without being the family word or starting
# with it, or that start with a family word without being that family (None:
# no licence family). Only glued product names go here. TinyLlama is trained
# from scratch under Apache-2.0; CodeLlama, AlphaLLaMA, CataLlama, GoldenLlama,
# NousLlama and RoLlama are Llama derivatives.
FAMILY_ALIASES = {
    "alphallama": "llama",
    "catallama": "llama",
    "codegemma": "gemma",
    "codellama": "llama",
    "devstral": "mistral",
    "goldenllama": "llama",
    "magistral": "mistral",
    "mathstral": "mistral",
    "ministral": "mistral",
    "mixtral": "mistral",
    "nousllama": "llama",
    "pixtral": "mistral",
    "qwencoder": "qwen",
    "rollama": "llama",
    "tinyllama": None,
    "voxtral": "mistral",
}

# Separators (":" ends a key's "hf:" or "name:" prefix), and every boundary
# between letters and digits.
_SPLIT = re.compile(r"[-_. /:]+|(?<=[a-z])(?=[0-9])|(?<=[0-9])(?=[a-z])")

# Each family as its token sequence ("command-r" is "command", "r").
_FAMILY_TOKENS = {f: tuple(t for t in _SPLIT.split(f) if t) for f in LICENCE_FAMILIES}

# A token starting with a one-token family word of at least this length names
# that family ("qwenm", "llamafoo"). Shorter words (phi, glm, lfm) would take
# unrelated words ("phind", "philosophy"), so they match whole tokens only.
_PREFIX_MIN = 4
_PREFIX_WORDS = tuple(
    ft[0]
    for ft in _FAMILY_TOKENS.values()
    if len(ft) == 1 and len(ft[0]) >= _PREFIX_MIN
)


def tokens(name):
    """A model name, lower-cased, split on separators (- _ . / : space) and
    between letters and digits: "Qwen2.5-7B" -> qwen, 2, 5, 7, b."""
    return [t for t in _SPLIT.split(name.lower()) if t]


def _millions_only(toks):
    """True if the name gives a size in millions of parameters ("125m") and
    none in billions."""
    sizes = {b for a, b in pairwise(toks) if a.isdigit() and b in ("m", "b")}
    return sizes == {"m"}


def family(key):
    """Every licence family the key's model name (its last path part) names,
    as a set (empty if none); no family takes precedence over another.

    A family matches when a token, or a run of tokens, equals the family's
    tokens, a token is in FAMILY_ALIASES, or a token not in FAMILY_ALIASES
    starts with a one-token family word of _PREFIX_MIN letters or more
    ("qwenm"). A family word elsewhere inside a longer token does not match
    ("dolphin" is not Phi), nor does a prefix of a multi-token family
    ("commander" is not Command R). The owner is not matched, so
    an owner such as "unsloth-llama" names none. A name sized in millions only
    names no Llama: the smallest Llama release is 1B, so "llama" there names
    the architecture of a model trained from scratch, not the release."""
    toks = tokens(key.split("/")[-1])
    found = {FAMILY_ALIASES[t] for t in toks if FAMILY_ALIASES.get(t)}
    found.update(
        w
        for t in toks
        if t not in FAMILY_ALIASES
        for w in _PREFIX_WORDS
        if t.startswith(w)
    )
    for f, ft in _FAMILY_TOKENS.items():
        n = len(ft)
        if any(tuple(toks[i : i + n]) == ft for i in range(len(toks) - n + 1)):
            found.add(f)
    if "llama" in found and _millions_only(toks):
        found.discard("llama")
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
