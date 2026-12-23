# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the old-form corpus tests share: the script, loaded by path, and the
reading of a document's provenance forms.

See also: tests/scripts/test_old_form_corpus.py,
tests/scripts/test_old_form_corpus_merge.py.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType
from typing import Any

_PACKAGE = Path(__file__).resolve().parents[2] / "scripts" / "old_form_corpus"


def _load_package() -> ModuleType:
    """``scripts/old_form_corpus`` as ``old_form_corpus`` (``scripts/`` is no
    package on ``sys.path``)."""
    name = "old_form_corpus"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(
        name, _PACKAGE / "__init__.py", submodule_search_locations=[str(_PACKAGE)]
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {_PACKAGE}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


corpus = _load_package()
#: Where git is run, for a test that stands in for it.
release = sys.modules["old_form_corpus._release"]

OLD_HOST = "https://pitloom.dev/provenance/"
NEW_HOST = "https://bact.github.io/pitloom/provenance/"
SECRET = "not-a-secret"


def load(path: str) -> dict[str, Any]:
    """The corpus document *path*."""
    doc: dict[str, Any] = json.loads((corpus.CORPUS / path).read_bytes())
    return doc


def statements(doc: dict[str, Any]) -> list[str]:
    """The statement of each Annotation of *doc*."""
    return [e["statement"] for e in doc["@graph"] if e["type"] == "Annotation"]


def lines(doc: dict[str, Any]) -> list[str]:
    """Each provenance comment line of *doc*."""
    return [
        line
        for e in doc["@graph"]
        for line in e.get("comment", "").split("\n")
        if line.startswith("Metadata provenance")
    ]


def kinds(doc: dict[str, Any]) -> Counter[str]:
    """How many statements of each schema *doc* holds, ``fields/1`` etc."""
    return Counter(
        json.loads(s)["schema"].split("/provenance/")[1] for s in statements(doc)
    )


def forms(doc: dict[str, Any]) -> set[str]:
    """The forms of provenance *doc* holds."""
    comment_lines, texts = lines(doc), statements(doc)
    found = set(kinds(doc))
    for statement in map(json.loads, texts):
        schema = statement["schema"]
        found |= {"old-host"} if schema.startswith(OLD_HOST) else set()
        found |= {"new-host"} if schema.startswith(NEW_HOST) else set()
        if schema == NEW_HOST + "fields/2":
            found |= {"legacy-map"} if statement.get("legacy") else set()
            found |= {"typed-claim"} if statement.get("field") else set()
    probes = (
        ("comment-line", comment_lines, "Metadata provenance: "),
        ("comment-line/2", comment_lines, "Metadata provenance/2: "),
        ("caller-entry", comment_lines, "inspect_caller"),
        ("not-measured-entry", comment_lines, "Evidence: not_measured"),
        ("generated-name", comment_lines, "Method: file_name_stem"),
        ("credential-in-line", comment_lines, SECRET),
        ("credential-in-statement", texts, SECRET),
    )
    found |= {form for form, held, part in probes if any(part in t for t in held)}
    return found
