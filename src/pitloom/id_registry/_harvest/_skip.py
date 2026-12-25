# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The elements a harvest leaves out of the ID registry for their key or id,
as a base-model stub or (``id import``) as a root package of placeholder
identity, and the registry file refused (or, in the ``warn``
mode, loaded with a ``WARNING:``) when an entry of it holds a credential.

See also: :mod:`pitloom.id_registry._harvest` (its user) and
:mod:`pitloom.id_registry._credentials` (the credential rule).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Iterable
from typing import Any

from pitloom.core.document import placeholder_identity
from pitloom.core.model_stub import is_base_model_stub
from pitloom.id_registry._ambiguous import compact_type_of
from pitloom.id_registry._credentials import (
    id_holds_credentials,
    key_holds_credentials,
)
from pitloom.id_registry._types import PACKAGE_TYPE, RegistryEntry, is_utf8_text
from pitloom.logging_config import loggable
from pitloom.messages import emit
from pitloom.messages.id_registry_ids import (
    IDENTITY_UNKNOWN_IMPORT_LINE,
    REGISTRY_IDENTITY_MISSING,
)
from pitloom.messages.text import warn_registry_name_skipped
from pitloom.messages.url_credentials import (
    registry_file_refused_error,
    warn_registry_file_entry_kept,
    warn_registry_key_credentials_skipped,
)

log = logging.getLogger("pitloom.id_registry")

_STUB_DEBUG = "ID registry: base-model stub %s not harvested: no model of its own"


def without_base_stubs(
    objects: Iterable[Any], reserve_id: Callable[[str], None]
) -> list[Any]:
    """*objects* less each base-model stub
    (:func:`~pitloom.core.model_stub.is_base_model_stub`), its id passed to
    *reserve_id*. A stub is named as the model it stands for and lives in
    another model's document: under that name it would take the real
    model's entry, and the id ``loom.use_model`` gives that model."""
    kept = []
    for obj in objects:
        if is_base_model_stub(obj):
            spdx_id = str(getattr(obj, "spdxId", None))
            reserve_id(spdx_id)
            log.debug(_STUB_DEBUG, loggable(spdx_id))
        else:
            kept.append(obj)
    return kept


def _root_ids(objects: Iterable[Any]) -> set[str]:
    """The spdxIds every ``rootElement`` of *objects* names (an element, or
    an IRI the SBOM does not resolve)."""
    return {
        str(getattr(root, "spdxId", root))
        for obj in objects
        for root in getattr(obj, "rootElement", None) or ()
    }


def without_placeholder_roots(
    objects: Iterable[Any], reserve_id: Callable[[str], None]
) -> list[Any]:
    """*objects* less each root ``software_Package`` of placeholder identity
    (:func:`~pitloom.core.document.placeholder_identity`), its id passed to
    *reserve_id*, with one ``registry-identity-missing`` ``INFO:``: the
    main package of an archive that states no name would take the entry of
    the real package ``unknown``, as a run's harvest never records it."""
    objects = list(objects)
    roots = _root_ids(objects)
    kept = []
    for obj in objects:
        spdx_id = str(getattr(obj, "spdxId", None))
        if (
            spdx_id in roots
            and compact_type_of(obj) == PACKAGE_TYPE
            and placeholder_identity(
                getattr(obj, "name", None), getattr(obj, "software_packageUrl", None)
            )
        ):
            reserve_id(spdx_id)
            emit(
                log,
                REGISTRY_IDENTITY_MISSING,
                logging.INFO,
                line=IDENTITY_UNKNOWN_IMPORT_LINE,
                spdx_id=spdx_id,
            )
        else:
            kept.append(obj)
    return kept


def unrecordable(
    label: str, key: tuple[str, str], spdx_id: str, said: set[tuple[str, str]]
) -> bool:
    """Whether the element, its *key* (type and name, called *label*) or
    *spdx_id* is left out of the registry: a text its UTF-8 file cannot
    hold, or one holding credentials; says so with one ``WARNING:`` for all the
    elements of one name in a pass (*said*: what it said before)."""
    for what, text in ((label, key[1]), ("spdxId", spdx_id)):
        if not is_utf8_text(text):
            if (what, text) not in said:
                said.add((what, text))
                warn_registry_name_skipped(log, what, text)
            return True
    for text, holds in (
        (key[1], key_holds_credentials(*key)),
        (spdx_id, id_holds_credentials(spdx_id)),
    ):
        if holds:
            warn_registry_key_credentials_skipped(log, text)
            return True
    return False


def check_entries_credentials(
    elements: dict[tuple[str, str], RegistryEntry],
    file: str | os.PathLike[str],
    *,
    refuse: bool,
) -> None:
    """Check each entry of *elements* (as the registry *file* holds them)
    for a key or id that holds credentials, named (masked), the key's when
    both hold one. With *refuse* (the ``refuse`` mode) the first in key
    order refuses the file, never rewritten; else each is one ``WARNING:``
    and the file is loaded as it is.

    Raises:
        pitloom.messages.CodedValueError: ``credentials-unsafe/registry``,
            with *refuse* only.
    """
    for key, entry in sorted(elements.items()):
        text = next(
            (
                text
                for text, holds in (
                    (key[1], key_holds_credentials(*key)),
                    (entry.spdx_id, id_holds_credentials(entry.spdx_id)),
                )
                if holds
            ),
            None,
        )
        if text is None:
            continue
        if refuse:
            raise registry_file_refused_error(file, text) from None
        warn_registry_file_entry_kept(log, file, text)
