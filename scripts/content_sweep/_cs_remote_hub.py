# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hugging Face Hub answers of the remote-route sweep (``--remote``).

A named corpus of what a stand-in Hub answers: for each repository of
:data:`MODELS` its ``/api/models/<id>`` answer (keys spelt as the real API
spells them) and its files; for each of :data:`DATASETS` the same under
``/api/datasets/<id>``. :func:`hub_routes` turns them into the routes of
the loopback server of ``tests/_fake_pypi_server.py``: an API answer, and
each file as the Hub serves one kept in Git (``/<id>/resolve/<rev>/<file>``
redirects to ``/api/resolve-cache/...``), at the stated commit and at
``main``. Every byte is written here: no model file, no weights.

See also: ``_cs_remote_corpus.py`` (the cases), ``_cs_remote_fake.py``
(the server), ``working-docs/implementation/remote-routes-sweep.md``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[2]))

# pylint: disable-next=wrong-import-position
from tests._fake_pypi_server import Route, redirect  # noqa: E402

__all__ = ["DATASETS", "MODELS", "SHA", "hub_routes"]

#: The commit every model answer states, and every dataset answer.
SHA = "0123456789abcdef0123456789abcdef01234567"
DATA_SHA = "89abcdef0123456789abcdef0123456789abcdef"
#: The card's size cap is 1 MiB: one byte over it.
_CARD_OVER_CAP = 1024 * 1024 + 1
_JSON = (("Content-Type", "application/json"),)
#: How long a route that never answers holds its connection, at most: it
#: ends when the client hangs up or the server stops, whichever is first.
_HOLD_SECONDS = 120.0

_CONFIG = {
    "model_type": "bert",
    "architectures": ["BertForMaskedLM"],
    "hidden_size": 8,
    "num_hidden_layers": 2,
    "vocab_size": 32,
}
_TOKENIZER = {"tokenizer_class": "BertTokenizer", "model_max_length": 128}
_GENERATION = {"temperature": 0.7, "top_p": 0.9}
_FRONT = (
    "---\nlicense: mit\nlanguage:\n- en\n- th\ntags:\n- demo\n- text-classification\n"
    "pipeline_tag: text-generation\nbase_model:\n- sweep/base-one\n{more}---\n\n"
)
_BODY = "# Demo\n\nA small model of the remote-route sweep.\n\nSecond paragraph.\n"
_CARD_DATASETS = (
    "datasets:\n- org/data-one\n- https://huggingface.co/datasets/org/data-two\n"
)
_MANY = "datasets:\n" + "".join(f"- org/many-{i:02d}\n" for i in range(21))
_LONG = (
    "# Long\n\n"
    + " ".join(f"word{i:03d}" for i in range(90))
    + ".\n\nSecond paragraph.\n"
)
_TAGS = [
    "transformers",
    "safetensors",
    "en",
    "arxiv:1234.5678",
    "doi:10.1234/demo.5678",
    "base_model:sweep/base-one",
    "base_model:finetune:sweep/base-one",
    "license:mit",
    "region:us",
]
_FILES = {
    "config.json": json.dumps(_CONFIG).encode("ascii"),
    "tokenizer_config.json": json.dumps(_TOKENIZER).encode("ascii"),
    "generation_config.json": json.dumps(_GENERATION).encode("ascii"),
}


def _card(more: str = "", body: str = _BODY) -> bytes:
    return (_FRONT.format(more=more) + body).encode("ascii")


def _answer(repo: str, **changes: Any) -> dict[str, Any]:
    """The API answer of the model *repo*, with *changes* (``None`` drops
    a key)."""
    answer: dict[str, Any] = {
        "_id": "0123456789abcdef01234567",
        "id": repo,
        "modelId": repo,
        "author": repo.split("/", 1)[0],
        "sha": SHA,
        "lastModified": "2026-01-02T03:04:05.000Z",
        "createdAt": "2025-06-07T08:09:10.000Z",
        "private": False,
        "gated": False,
        "disabled": False,
        "downloads": 12,
        "likes": 3,
        "library_name": "transformers",
        "pipeline_tag": "text-generation",
        "tags": list(_TAGS),
        "siblings": [{"rfilename": name} for name in ("README.md", *sorted(_FILES))],
        "safetensors": {"parameters": {"F32": 4096}, "total": 4096},
    }
    answer.update(changes)
    return {key: value for key, value in answer.items() if value is not None}


def _model(repo: str, card: bytes | None = None, **changes: Any) -> dict[str, Any]:
    """One repository: its API answer and its files (*card* ``None``: the
    repository holds no card)."""
    files = dict(_FILES)
    if card is not None:
        files["README.md"] = card
    return {"answer": _answer(repo, **changes), "files": files}


#: A repository id -> its API answer (``answer``), or the status and
#: headers of an API failure (``status``, ``headers``, ``body``), or
#: ``silent`` (the API never answers), and its files (``files``).
MODELS: dict[str, dict[str, Any]] = {
    "sweep/full": _model("sweep/full", _card(_CARD_DATASETS)),
    # The id typed in another letter case: the Hub answers with its own.
    "Sweep/Full": _model("sweep/full", _card(_CARD_DATASETS)),
    "sweep/no-card": _model("sweep/no-card"),
    "sweep/long-description": _model("sweep/long-description", _card(body=_LONG)),
    "sweep/dataset-tags": _model(
        "sweep/dataset-tags",
        _card(),
        tags=[
            *_TAGS,
            "dataset:org/data-one",
            "dataset:https://huggingface.co/datasets/org/data-two",
        ],
    ),
    "sweep/card-datasets": _model("sweep/card-datasets", _card(_CARD_DATASETS)),
    "sweep/many-datasets": _model("sweep/many-datasets", _card(_MANY)),
    "sweep/dataset-failure": _model(
        "sweep/dataset-failure", _card("datasets:\n- org/broken\n")
    ),
    "sweep/no-sha": _model("sweep/no-sha", _card(), sha=None),
    "sweep/gguf-total": _model(
        "sweep/gguf-total",
        _card(),
        safetensors=None,
        gguf={"total": 1024, "architecture": "llama", "context_length": 64},
    ),
    # Two tags give one base model two relations.
    "sweep/relation-tags": _model(
        "sweep/relation-tags",
        _card(),
        tags=[*_TAGS, "base_model:quantized:sweep/base-one"],
    ),
    "sweep/over-limit": _model("sweep/over-limit", b"x" * _CARD_OVER_CAP),
    "sweep/old-name": _model("sweep/new-name", _card()),
    "sweep/secret-401": {
        "status": 401,
        "body": b'{"error": "Invalid credentials in Authorization header"}',
        "files": {},
    },
    "sweep/secret-403": {
        "status": 403,
        "body": b'{"error": "Forbidden"}',
        "files": {},
    },
    "sweep/gated-403": {
        "status": 403,
        "headers": (("X-Error-Code", "GatedRepo"),),
        "body": b'{"error": "Access to this model is restricted"}',
        "files": {},
    },
    "sweep/missing-404": {
        "status": 404,
        "body": b'{"error": "Not Found"}',
        "files": {},
    },
    "sweep/unknown-404": {
        "status": 404,
        "headers": (("X-Error-Code", "RepoNotFound"),),
        "body": b'{"error": "Repository not found"}',
        "files": {},
    },
    "sweep/unreadable": {"status": 200, "body": b"{not json", "files": dict(_FILES)},
    "sweep/silent": {"silent": True, "files": {}},
}

_DATA_CARD = (
    b"---\nlicense: cc-by-4.0\ntags:\n- demo\n---\n\n# Data\n\nA small dataset.\n"
)


def _dataset(repo: str) -> dict[str, Any]:
    return {
        "answer": {
            "id": repo,
            "author": repo.split("/", 1)[0],
            "sha": DATA_SHA,
            "lastModified": "2026-02-03T04:05:06.000Z",
            "createdAt": "2025-07-08T09:10:11.000Z",
            "private": False,
            "gated": False,
            "tags": ["license:cc-by-4.0", "demo"],
        },
        "files": {"README.md": _DATA_CARD},
    }


#: A dataset id -> its answer and files, as :data:`MODELS`.
DATASETS: dict[str, dict[str, Any]] = {
    "org/data-one": _dataset("org/data-one"),
    "org/data-two": _dataset("org/data-two"),
    "org/broken": {"status": 500, "body": b"oops", "files": {}},
    **{f"org/many-{i:02d}": _dataset(f"org/many-{i:02d}") for i in range(21)},
}


def _api_route(entry: dict[str, Any]) -> Route:
    if entry.get("silent"):
        # Nothing is sent: the one byte waits for the server to stop.
        return Route(body=b"H", drip=_HOLD_SECONDS, drip_head=True)
    if "answer" in entry:
        return Route(body=json.dumps(entry["answer"]).encode("ascii"), headers=_JSON)
    headers = (*_JSON, *entry.get("headers", ()))
    return Route(status=entry["status"], body=entry["body"], headers=headers)


def _file_routes(repo: str, entry: dict[str, Any], kind: str) -> dict[str, Route]:
    """The routes of the files of *repo* (*kind*: ``models`` or
    ``datasets``), at the commit its answer states and at ``main``."""
    prefix = "/datasets" if kind == "datasets" else ""
    stated = entry.get("answer", {}).get("sha")
    routes: dict[str, Route] = {}
    for revision in sorted({"main", stated} - {None}):
        for name, body in sorted(entry["files"].items()):
            cache = f"/api/resolve-cache/{kind}/{repo}/{revision}/{name}"
            routes[f"{prefix}/{repo}/resolve/{revision}/{name}"] = redirect(
                cache, status=307
            )
            routes[cache] = Route(body=body)
    return routes


def hub_routes() -> dict[str, Route]:
    """Every route of the stand-in Hub, by path."""
    routes: dict[str, Route] = {}
    for kind, repos in (("models", MODELS), ("datasets", DATASETS)):
        for repo, entry in sorted(repos.items()):
            routes[f"/api/{kind}/{repo}"] = _api_route(entry)
            routes.update(_file_routes(repo, entry, kind))
    return routes
