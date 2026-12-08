# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The flip rule of a merge (:mod:`pitloom.assemble.spdx3._fragments_flip`)
for project metadata: which claims stand for an entry of today's form when
the claim form names a field, a source or a value otherwise.

The claim form of a main package's metadata differs from today's in three
ways a merge has to read through:

- names: ``authors`` is ``author``; the URL table ``urls`` is one entry per
  label the package uses (``project_url.<label>``), none when it uses none;
- fields no element holds (``readme``, ``keywords``, ``requires_python``)
  have no entry: such an old entry is lost by ruling, not by the merge;
- labels: a Core Metadata file is the label and its archive or folder the
  container (``sdist PKG-INFO | File: x.tar.gz`` is ``PKG-INFO`` in
  ``x.tar.gz``; ``x.egg-info | File: PKG-INFO`` is ``PKG-INFO`` in
  ``x.egg-info``); a value from two files is two claims, one per file; a
  stand-in is a mark of its technique, no claim.

Read here only, to compare an earlier release's entry with a claim; no
writer uses these spellings.

See also: :mod:`pitloom.assemble.spdx3._main_package_provenance` (the
writer of the claim form).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.legacy_entry import states_same_fact

__all__ = ["claims_standing_for", "entry_kept", "same_fact"]

#: Today's field name -> the claim form's.
_RENAMED: Final = {"authors": "author"}
#: Today's URL table, and the prefix of its parts in the claim form.
_URLS: Final = "urls"
_URL_PART: Final = "project_url."
#: Fields whose value no element holds: the claim form writes no entry.
_NOT_HELD: Final = frozenset({"readme", "keywords", "requires_python"})
#: Today's label of an archive's Core Metadata file -> the file's name.
_ARCHIVE_FILES: Final = {"sdist PKG-INFO": "PKG-INFO", "wheel METADATA": "METADATA"}
#: The suffixes of a metadata folder today's label names.
_FOLDERS: Final = (".egg-info", ".dist-info")


def claims_standing_for(name: str, names: Iterable[str]) -> list[str]:
    """The fields of *names* (the claim form's) that stand for today's
    field *name*: the URL parts for ``urls``, the renamed field, else
    *name* itself."""
    if name == _URLS:
        return [field for field in names if field.startswith(_URL_PART)]
    new = _RENAMED.get(name, name)
    return [field for field in names if field == new]


def _labels(entry: Mapping[str, str]) -> list[str]:
    """The labels a claim may give for the source of today's *entry*: its
    file for a metadata folder, the file's name for an archive's Core
    Metadata, each file of two joined by a comma, else its label."""
    label = entry.get("source", "")
    if label.endswith(_FOLDERS) and "file" in entry:
        return [entry["file"]]
    if label in _ARCHIVE_FILES:
        return [_ARCHIVE_FILES[label]]
    return list(dict.fromkeys([label, *(part.strip() for part in label.split(","))]))


def same_fact(entry: Mapping[str, str], claims: Iterable[cm.Claim]) -> bool:
    """Whether *claims*, the claim form of one field, state the fact of
    today's *entry*: each states it from one of its labels
    (:func:`pitloom.core.legacy_entry.states_same_fact`), and there is
    one."""
    labels = _labels(entry)
    found = list(claims)
    return bool(found) and all(
        any(states_same_fact({**entry, "source": label}, claim) for label in labels)
        for claim in found
    )


def _marked(entry: Mapping[str, str], technique: str) -> bool:
    """Whether a stand-in mark of *technique* stands for today's *entry*:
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
    keeps what today's *entry* of the field *name* says: a field no element
    holds is kept by ruling; a stand-in by its mark; the URL table by its
    parts, none when the package uses no label; any other field by the
    claims of its name (:func:`same_fact`)."""
    if name in _NOT_HELD:
        return True
    if name in stand_ins:
        return _marked(entry, stand_ins[name])
    standing = claims_standing_for(name, claims)
    if name == _URLS and not standing:
        return True
    return bool(standing) and all(same_fact(entry, claims[f]) for f in standing)
