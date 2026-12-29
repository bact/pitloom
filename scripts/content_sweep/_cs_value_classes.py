# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value changes of the AI model readers' output change that are no
provenance entry, each in a named class or ``UNEXPLAINED``: Pitloom's own
key names made singular inside a value it writes (owner, 2026-12-09).

- ``io-keys-singular``: an ``ai_AIPackage``'s
  ``ai_informationAboutApplication`` whose JSON differs only by the keys
  ``inputs`` and ``outputs`` written ``input`` and ``output``;
- ``metadata-keys-singular``: an artifact-metadata statement whose
  ``metadata`` (and ``valueTypes``) differ only by the property names
  ``labels`` and ``archive_contents`` written ``label`` and
  ``archive_content``;
- ``metadata-record``: an artifact-metadata statement of 0.25.2
  (``artifact-metadata/2``) written as today's: its own keys renamed, its two
  limits gone (:data:`RECORD_KEYS`), and nothing else.

Any other difference of either value is ``UNEXPLAINED``; an element
whose value is equal is not counted. Read by ``_cs_entry_classes.py``,
which reports these counts beside the entries' classes.

See also: ``working-docs/design/provenance-taxonomy/wiring-step-3/output-change.md``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from _cs_facts import usable_sbom
from _cs_project_rules import UNEXPLAINED

IO_KEYS_SINGULAR = "io-keys-singular"
METADATA_KEYS_SINGULAR = "metadata-keys-singular"
METADATA_RECORD = "metadata-record"
CLASSES = (IO_KEYS_SINGULAR, METADATA_KEYS_SINGULAR, METADATA_RECORD)
#: The JSON keys of ``ai_informationAboutApplication``, older -> singular.
IO_KEYS = {"inputs": "input", "outputs": "output"}
#: The artifact metadata's property names, older -> singular.
METADATA_KEYS = {"labels": "label", "archive_contents": "archive_content"}
#: The artifact-metadata statement's own keys, 0.25.2's -> today's.
RECORD_KEYS = {
    "valueTypes": "value_type",
    "truncatedKeyCount": "truncated_key_count",
    "truncatedKeys": "truncated_key",
}
_RECORD_LIMITS = ("maxEntries", "maxMetadataBytes")
_IO_PROPERTY = "ai_informationAboutApplication"
_METADATA_KIND = "artifact-metadata"


def renamed(value: Any, names: dict[str, str]) -> Any:
    """*value* (a JSON object), its top-level keys in *names* renamed."""
    if not isinstance(value, dict):
        return value
    return {names.get(key, key): item for key, item in value.items()}


def _loads(text: Any) -> Any:
    try:
        return json.loads(str(text))
    except ValueError:
        return text


def io_class(base: Any, head: Any) -> str | None:
    """The class of the two ``ai_informationAboutApplication`` texts, or
    ``None`` when equal."""
    if base == head:
        return None
    if renamed(_loads(base), IO_KEYS) == _loads(head):
        return IO_KEYS_SINGULAR
    return UNEXPLAINED


def metadata_class(base: Any, head: Any) -> str | None:
    """The class of two Annotation statements of artifact metadata, or
    ``None`` when equal or not artifact metadata."""
    if base == head:
        return None
    old, new = _loads(base), _loads(head)
    if not isinstance(old, dict) or old.get("kind") != _METADATA_KIND:
        return None
    moved = dict(old)
    for key in ("metadata", "valueTypes"):
        if key in moved:
            moved[key] = renamed(moved[key], METADATA_KEYS)
    if moved == new:
        return METADATA_KEYS_SINGULAR
    # As text: ``1 == True`` and ``1 == 1.0`` in Python.
    same = json.dumps(_as_record(old), sort_keys=True) == json.dumps(
        new, sort_keys=True
    )
    return METADATA_RECORD if same else UNEXPLAINED


def _as_record(old: dict[str, Any]) -> dict[str, Any] | None:
    """The ``artifact-metadata/2`` statement *old* as today's record writes it. Its
    limits are left out unread: that the run record and the source outcome
    of the head hold them is for the tests of those to say."""
    base, _, version = str(old.get("schema")).rpartition("/")
    if version != "2":
        return None
    moved: dict[str, Any] = renamed(old, RECORD_KEYS)
    kept = {key: item for key, item in moved.items() if key not in _RECORD_LIMITS}
    return {**kept, "schema": f"{base}/1"}


def _graph(path: Path) -> dict[str, Any]:
    sbom = usable_sbom(path.read_bytes())
    if not isinstance(sbom, dict):
        return {}
    return {
        str(e.get("spdxId")): e
        for e in sbom.get("@graph", [])
        if isinstance(e, dict) and "spdxId" in e
    }


def value_classes(out: Path) -> Iterator[tuple[str, str, str]]:
    """``(class, run, element)`` for each value of a saved base run that
    differs in its head run."""
    for path in sorted((out / "base").glob("*/*/sbom.json")):
        run = f"{path.parent.parent.name}/{path.parent.name}"
        head_path = out / "head" / path.relative_to(out / "base")
        if not head_path.is_file():
            continue
        base, head = _graph(path), _graph(head_path)
        for ident, old in base.items():
            new = head.get(ident, {})
            found = io_class(old.get(_IO_PROPERTY), new.get(_IO_PROPERTY))
            if old.get("type") == "Annotation":
                found = metadata_class(old.get("statement"), new.get("statement"))
            if found is not None:
                yield found, run, ident


def count_values(out: Path) -> Counter[str]:
    """How many values of each class (:func:`value_classes`)."""
    return Counter(name for name, _, _ in value_classes(out))
