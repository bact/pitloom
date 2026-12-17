# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entries a model reader writes, as text: each claim string spelt out
here, key by key, so a test compares a reader's entry with the documented
form and not with what the claim model prints.

See also: tests/extract/ai_model/claim_spy.py (the claims themselves).
"""

from __future__ import annotations

from typing import cast


def _source(label: str, location: str | None, kind: str = "artifact-content") -> str:
    text = f"Source: {label} | Kind: {kind}"
    return text if location is None else f"{text} | Location: {location}"


def stated(label: str, location: str | None = None, more: str = "") -> str:
    """The entry of a value the model file *label* states at *location*
    (``None``: no location), read as written; *more*: what follows the
    basis (`` | Change: cut``, `` | Note: kind user_input``)."""
    return f"{_source(label, location)} | Asserter: originator | Basis: declared{more}"


def made(label: str, location: str | None, technique: str, more: str = "") -> str:
    """The entry of a value Pitloom got by reading or counting the things
    themselves in the file *label* at *location*, by *technique* (an
    ``element-count`` of entries, a ``format-signature``): ``sbom-tool``,
    ``derived``, ``measured``."""
    return (
        f"{_source(label, location)} | Asserter: sbom-tool | Method: derived"
        f" | Technique: {technique} | Basis: measured{more}"
    )


def from_stated(label: str, location: str | None, technique: str) -> str:
    """The entry of a value Pitloom worked out from what the file *label*
    states at *location*, by *technique* (``tensor-element-sum``,
    ``code-lookup``, ``packed-version``): ``sbom-tool``, ``derived``,
    ``declared``."""
    return (
        f"{_source(label, location)} | Asserter: sbom-tool | Method: derived"
        f" | Technique: {technique} | Basis: declared"
    )


def stated_count(label: str, location: str | None) -> str:
    """The entry of a count the file *label* states at *location*, taken
    as it is: ``originator``, ``stated-count``, ``declared``."""
    return stated(label, location).replace(
        " | Basis: ", " | Technique: stated-count | Basis: "
    )


def implied(label: str, location: str | None, technique: str) -> str:
    """The entry of a value Pitloom composed from what the file *label*
    holds at *location*, by *technique* (``format-implied``,
    ``label-summary``): ``sbom-tool``, ``synthesized``, ``inferred``."""
    return (
        f"{_source(label, location)} | Asserter: sbom-tool | Method: synthesized"
        f" | Technique: {technique} | Basis: inferred"
    )


def stem_name(label: str, more: str = "") -> str:
    """The entry of a name made from the stem of the file name *label*."""
    return (
        f"{_source(label, None, 'artifact-name')} | Asserter: sbom-tool"
        f" | Method: synthesized | Technique: file-name-stem | Basis: inferred{more}"
    )


def legacy(label: str, field: str, method: str = "") -> str:
    """An entry of today's form: ``Source``, ``Field`` and, with *method*,
    ``Method``."""
    entry = f"Source: {label} | Field: {field}"
    return f"{entry} | Method: {method}" if method else entry


def of_facets(label: str, location: str | None, rest: tuple[object, ...] = ()) -> str:
    """The entry of a claim read in the file *label* at *location* with the
    facets *rest*: the asserter, the class, the technique, the basis and
    the change's kinds (none: a plain read, ``originator``, ``declared``)."""
    asserter, method, technique, basis, kinds = rest or (
        "originator",
        None,
        None,
        "declared",
        (),
    )
    parts = [_source(label, location), f"Asserter: {asserter}"]
    if method is not None:
        parts.append(f"Method: {method}")
    if technique is not None:
        parts.append(f"Technique: {technique}")
    parts.append(f"Basis: {basis}")
    if kinds:
        listed = cast("tuple[object, ...]", kinds)
        parts.append("Change: " + ", ".join(str(kind) for kind in listed))
    return " | ".join(parts)
