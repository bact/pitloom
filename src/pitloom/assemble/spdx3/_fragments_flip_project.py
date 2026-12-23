# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The flip rule of a merge (:mod:`pitloom.assemble.spdx3._fragments_flip`)
for project metadata: which claims stand for an entry of the legacy form
when the claim form names a field, a source or a value otherwise.

The claim form of a main package's metadata differs from the legacy form
in four ways a merge has to read through:

- names: ``authors`` is ``author``; the URL table ``urls`` is one entry per
  label the package uses (``project_url.<label>``), none when it uses none;
- fields no element holds (``readme``, ``keywords``, ``requires_python``)
  have no entry: such an old entry is lost by ruling, not by the merge;
- labels: a Core Metadata file is the label and its archive or folder the
  container (``sdist PKG-INFO | File: x.tar.gz`` is ``PKG-INFO`` in
  ``x.tar.gz``; ``x.egg-info | File: PKG-INFO`` is ``PKG-INFO`` in
  ``x.egg-info``); a value from two files is two claims, one per file; a
  stand-in is a mark of its technique, no claim;
- a loom call's caller: its script's label is user text, compared whole;
  its function, named in the old ``Method``, is the claim's ``Location``.

Read here only, to compare an earlier release's entry with a claim; no
writer uses these spellings.

See also: :mod:`pitloom.assemble.spdx3._main_package_provenance` (the
writer of the claim form).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from pitloom.assemble.spdx3._main_package_provenance import (
    RETIRED_FIELDS,
    SBOM_FIELD_NAMES,
    URLS,
)
from pitloom.core import claim as cm
from pitloom.core.field_origin import project_url_field
from pitloom.core.legacy_entry import states_same_fact

__all__ = ["claims_standing_for", "entry_kept", "same_fact"]

#: The prefix of a URL table part in the claim form.
_URL_PART: Final = project_url_field("")
#: The legacy label of an archive's Core Metadata file -> the file's name.
_ARCHIVE_FILES: Final = {"sdist PKG-INFO": "PKG-INFO", "wheel METADATA": "METADATA"}
#: The suffixes of a metadata folder the legacy label names.
_FOLDERS: Final = (".egg-info", ".dist-info")
#: The legacy ``Method`` of a loom call's caller, and what stands before the
#: function in it.
_CALLER_METHOD: Final = "inspect_caller"
_FUNCTION: Final = ", function: "


def claims_standing_for(name: str, names: Iterable[str]) -> list[str]:
    """The fields of *names* (the claim form's) that stand for the legacy
    field *name*: the URL parts for ``urls``, the renamed field, else
    *name* itself."""
    if name == URLS:
        return [field for field in names if field.startswith(_URL_PART)]
    new = SBOM_FIELD_NAMES.get(name, name)
    return [field for field in names if field == new]


def _is_caller(entry: Mapping[str, str]) -> bool:
    """Whether the legacy *entry* is of a loom call's caller."""
    return cm.normalise_legacy_method(entry.get("method", "")) == _CALLER_METHOD


def _labels(entry: Mapping[str, str]) -> list[str]:
    """The labels a claim may give for the source of the legacy *entry*: the
    label alone for a loom call's caller (a script may have any name); its
    file for a metadata folder, the file's name for an archive's Core
    Metadata, each file of two joined by a comma, else its label."""
    label = entry.get("source", "")
    if _is_caller(entry):
        return [label]
    if label.endswith(_FOLDERS) and "file" in entry:
        return [entry["file"]]
    if label in _ARCHIVE_FILES:
        return [_ARCHIVE_FILES[label]]
    return list(dict.fromkeys([label, *(part.strip() for part in label.split(","))]))


def _same_function(entry: Mapping[str, str], claim: cm.Claim) -> bool:
    """Whether *claim* names the function the legacy *entry* of a loom
    call's caller names in its ``Method``: one script's functions are
    different callers. Any other entry names none."""
    if not _is_caller(entry):
        return True
    _, named, function = entry["method"].partition(_FUNCTION)
    location = None if claim.source is None else claim.source.location
    return bool(named) and function.removesuffix(")") == location


def same_fact(entry: Mapping[str, str], claims: Iterable[cm.Claim]) -> bool:
    """Whether *claims*, the claim form of one field, state the fact of
    the legacy *entry*: each states it from one of its labels
    (:func:`pitloom.core.legacy_entry.states_same_fact`), and there is
    one."""
    labels = _labels(entry)
    found = list(claims)
    return bool(found) and all(
        _same_function(entry, claim)
        and any(states_same_fact({**entry, "source": label}, claim) for label in labels)
        for claim in found
    )


def _marked(entry: Mapping[str, str], technique: str) -> bool:
    """Whether a stand-in mark of *technique* stands for the legacy *entry*:
    its ``Method`` word is the old word of that technique."""
    found = cm.technique_for_was(entry.get("method", ""))
    return found is not None and found.name == technique


def entry_kept(
    name: str,
    entry: Mapping[str, str],
    claims: Mapping[str, tuple[cm.Claim, ...]],
    stand_ins: Mapping[str, str],
) -> bool:
    """Whether the claim form (*claims* by field, *stand_ins* by field)
    keeps what the legacy *entry* of the field *name* says: a field no element
    holds is kept by ruling; a stand-in by its mark; the URL table by its
    parts, none when the package uses no label; any other field by the
    claims of its name (:func:`same_fact`)."""
    if name in RETIRED_FIELDS:
        return True
    if name in stand_ins:
        return _marked(entry, stand_ins[name])
    standing = claims_standing_for(name, claims)
    if name == URLS and not standing:
        return True
    return bool(standing) and all(same_fact(entry, claims[f]) for f in standing)
