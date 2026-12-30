# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SPDX 3 object set that asks once for each class, not for each object,
which types the class is of.

``SHACLObjectSet.add_index`` of :mod:`spdx_python_model` tests an object against
every class of the bindings, each time. The library itself is left as it is, for
any other user of it in the process.
"""

from __future__ import annotations

from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

__all__ = ["PitloomObjectSet"]

_Types = tuple[tuple[str, bool], ...]

#: What a set of the library holds; one with more may index more.
_KNOWN_FIELDS: Final = frozenset(
    {"objects", "missing_ids", "obj_by_id", "obj_by_type", "context"}
)

#: The keys of ``obj_by_type`` an object of a class is under, each with whether
#: the class is that very type; ``None`` for a class the library is to index.
#: With the number of classes registered, as one more may be a type of it.
_types_of: dict[tuple[type[spdx3.SHACLObject], int], _Types | None] = {}


class PitloomObjectSet(spdx3.SHACLObjectSet):
    """The library's object set, with the same index made sooner."""

    def add_index(self, obj: spdx3.SHACLObject) -> None:
        """Add *obj* to the index, as the library does."""
        key = (type(obj), len(spdx3.SHACLObject.CLASSES))
        types = _types_of.get(key)
        if types is None:
            super().add_index(obj)
            if key not in _types_of:
                _types_of[key] = _read_types(obj)
            return
        for name, exact in types:
            self.obj_by_type.setdefault(name, set()).add((exact, obj))
        spdx_id = getattr(obj, "_id", None)
        if spdx_id:
            self.missing_ids.discard(spdx_id)
            self.obj_by_id.setdefault(spdx_id, obj)


def _read_types(obj: spdx3.SHACLObject) -> _Types | None:
    """What the library's own index of *obj* alone says of its class; ``None``
    when an object has a type of its own, or the index is not as known here."""
    cls, base = type(obj), spdx3.SHACLObject
    if (cls.get_type, cls.get_compact_type) != (base.get_type, base.get_compact_type):
        return None
    alone = spdx3.SHACLObjectSet()
    alone.add_index(obj)
    spdx_id = getattr(obj, "_id", None)
    entries = [
        (name, *entry) for name, held in alone.obj_by_type.items() for entry in held
    ]
    if (
        vars(alone).keys() != _KNOWN_FIELDS
        or alone.obj_by_id != ({spdx_id: obj} if spdx_id else {})
        or any(entry[2:] != (obj,) for entry in entries)
    ):
        return None
    return tuple((entry[0], entry[1]) for entry in entries)
