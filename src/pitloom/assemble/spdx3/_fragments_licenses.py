# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Licence unification for a fragment merge: a fragment's licence element
equal to one already in the document, or to an earlier one in the same
fragment, is dropped and its references point at the kept one.

Equal means the same :func:`~pitloom.assemble.spdx3._license_elements.license_key`,
the ``(kind, value)`` a build dedupes by, so an expression and a text of the
same string stay apart. The dropped element's ``name`` and ``comment`` are
not folded into the kept one: a licence element is shared by everything that
uses it, and a unification Annotation records the drop.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the merge that
calls this).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import LICENSE_TYPES, license_key
from pitloom.core.canonical_json import canonical_json
from pitloom.core.license_text_ref import TEXT_REF_PREFIX
from pitloom.core.untrusted_text import unescape_display_controls
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

#: A licence element of the simpleLicensing profile.
LicenseObject = (
    spdx3.simplelicensing_LicenseExpression | spdx3.simplelicensing_SimpleLicensingText
)

#: A licence id, or a reference to one, of an expression.
_TOKEN = re.compile(r"[\w.:-]+")

__all__ = [
    "LICENSE_TYPES",
    "LicenseObject",
    "find_license_survivor",
    "is_another_licence",
    "register_license",
]


def _value(obj: LicenseObject) -> str:
    """The licence *obj* states: its canonical value, and the reference of a
    wrapper that :func:`license_key` leaves blank, as written."""
    found = license_key(obj)[1]
    if not found and isinstance(obj, spdx3.simplelicensing_LicenseExpression):
        expression = obj.simplelicensing_licenseExpression or ""
        return unescape_display_controls(expression).strip()
    return found


def _custom_ids(obj: LicenseObject, resolve: Callable[[str], str]) -> dict[str, str]:
    """What ``customIdToUri`` says each reference in the expression of *obj*
    is, an element by the id *resolve* gives it; not of a reference made of
    the text itself (its hash), which says which text it is."""
    if not isinstance(obj, spdx3.simplelicensing_LicenseExpression):
        return {}
    used = set(_TOKEN.findall(obj.simplelicensing_licenseExpression or ""))
    return {
        str(entry.key): resolve(str(entry.value))
        for entry in obj.simplelicensing_customIdToUri
        if isinstance(entry, spdx3.DictionaryEntry)
        and entry.key in used
        and not str(entry.key).startswith(TEXT_REF_PREFIX)
    }


def _merge_key(obj: LicenseObject, id_map: Mapping[str, str]) -> tuple[str, str]:
    """:func:`license_key`, of an expression with what its references are
    too, by the ids *id_map* gives: ``MIT AND LicenseRef-1`` is another
    licence where the reference is another text."""
    key = license_key(obj)
    custom = _custom_ids(obj, lambda i: id_map.get(i, i))
    return (key[0], canonical_json([_value(obj), custom])) if custom else key


def is_another_licence(
    held: spdx3.SHACLObject,
    obj: spdx3.SHACLObject,
    id_map: Mapping[str, str],
    held_id: Callable[[str], str],
) -> bool:
    """Whether *held* and *obj*, two elements of one id and type, are two
    licences: their canonical values differ, or what a reference in the two
    expressions is (*obj*'s through *id_map*, *held*'s through *held_id*).
    One that states nothing, or not what a reference is, is no other."""
    if not (isinstance(held, LICENSE_TYPES) and isinstance(obj, LICENSE_TYPES)):
        return False
    values = _value(held), _value(obj)
    if not all(values):
        return False
    if values[0] != values[1]:
        return True
    ours = _custom_ids(held, held_id)
    theirs = _custom_ids(obj, lambda i: id_map.get(i, i))
    return any(ours[one] != theirs[one] for one in ours.keys() & theirs.keys())


def find_license_survivor(
    obj: LicenseObject,
    exporter: Spdx3JsonExporter,
    pending: dict[tuple[str, str], LicenseObject],
    id_map: Mapping[str, str],
) -> str | None:
    """The id of the licence *obj* unifies with: one already in *exporter*,
    else an earlier one of the same fragment (*pending*). ``None`` keeps
    *obj*, recorded in *pending* for the rest of its fragment. A blank
    licence never unifies. *id_map*: the id each element of the fragment
    met so far has in the document."""
    key = _merge_key(obj, id_map)
    if not key[1]:
        return None
    found = exporter.find_license(*key)
    if found is None and key in pending:
        # Read now: the merge may have given it a new id since.
        return require_spdx_id(pending[key])
    if found is None:
        pending[key] = obj
    return found


def register_license(obj: LicenseObject, exporter: Spdx3JsonExporter) -> None:
    """Add a kept fragment licence to *exporter*, indexed by its canonical
    key so a later fragment unifies with it; its references name the elements
    kept."""
    key = _merge_key(obj, {})
    exporter.add_license(obj, key=key if key[1] else None)
