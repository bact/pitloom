# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The hand-edited files of the old-form corpus: a generated file with one
change no release makes from the fixtures.

See also: :mod:`scripts.old_form_corpus`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, NamedTuple

#: A clearly fake credential.
FAKE_URL = "https://user:not-a-secret@example.org/model.bin"
#: Two declared requirements as one note, the first with the fake URL.
_NOTE = "idna @ https://user:not-a-secret@example.org/idna.tar.gz | idna>=4"
_OLD_NOTE = "idna>=4 | idna[all]>=5"


def _dumps(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _model_of(doc: dict[str, Any]) -> dict[str, Any]:
    (model,) = (e for e in doc["@graph"] if e["type"] == "ai_AIPackage")
    found: dict[str, Any] = model
    return found


def _add_line(doc: dict[str, Any]) -> None:
    """Add to the model's comment an old provenance line with the fake URL."""
    model = _model_of(doc)
    line = f"download_location: Source: {FAKE_URL} | Method: hf_hub_api"
    model["comment"] = f"{model['comment']}; {line}"


def _add_statement(host: str) -> Callable[[dict[str, Any]], None]:
    """Add a ``fields/1`` statement under *host* on the model, with the fake
    URL."""

    def edit(doc: dict[str, Any]) -> None:
        model = _model_of(doc)
        claim = {"method": "hf_hub_api", "source": FAKE_URL}
        statement = {
            "fields": {"download_location": claim},
            "kind": "fields",
            "schema": f"{host}fields/1",
        }
        doc["@graph"].append(
            {
                "annotationType": "other",
                "contentType": "application/json",
                "creationInfo": model["creationInfo"],
                "spdxId": model["spdxId"] + "-hand-made",
                "statement": _dumps(statement),
                "subject": model["spdxId"],
                "type": "Annotation",
            }
        )

    return edit


def _credential_note(doc: dict[str, Any]) -> None:
    """Put the fake URL in one of two declared requirements of a dependency,
    in its statement and its comment."""
    for element in doc["@graph"]:
        for key in ("comment", "statement"):
            if _OLD_NOTE in element.get(key, ""):
                element[key] = element[key].replace(_OLD_NOTE, _NOTE)


def _other_domain(doc: dict[str, Any]) -> None:
    """State another domain for the model, as a fragment that knows it does."""
    _model_of(doc)["ai_domain"] = ["sentiment analysis"]


class HandFile(NamedTuple):
    """One hand-edited file: the generated file it starts from, the edit and
    the forms it holds."""

    base: str
    edit: Callable[[dict[str, Any]], None]
    forms: tuple[str, ...]

    def make(self, base: bytes) -> bytes:
        """*base* with the edit applied."""
        doc = json.loads(base)
        self.edit(doc)
        return _dumps(doc).encode()


_OLD_HOST = "https://pitloom.dev/provenance/"
_NEW_HOST = "https://bact.github.io/pitloom/provenance/"

HAND = {
    "credential-line": HandFile(
        "v0.25.2/data",
        _add_line,
        ("caller-entry", "comment-line", "credential-in-line", "fields/1", "old-host"),
    ),
    "credential-statement": HandFile(
        "v0.25.2/data",
        _add_statement(_OLD_HOST),
        (
            "caller-entry",
            "comment-line",
            "credential-in-statement",
            "fields/1",
            "old-host",
        ),
    ),
    "credential-statement-step-2a": HandFile(
        "step-2a/data",
        _add_statement(_NEW_HOST),
        (
            "caller-entry",
            "comment-line",
            "credential-in-statement",
            "fields/1",
            "new-host",
        ),
    ),
    "credential-note": HandFile(
        "step-2a/project",
        _credential_note,
        (
            "comment-line",
            "conflict/1",
            "credential-in-line",
            "credential-in-statement",
            "fields/1",
            "new-host",
        ),
    ),
    "other-domain": HandFile(
        "v0.25.2/fasttext",
        _other_domain,
        (
            "artifact-metadata/2",
            "comment-line",
            "fields/1",
            "generated-name",
            "old-host",
        ),
    ),
}
