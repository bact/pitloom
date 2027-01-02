# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whose the numbers in a document's ids are, when threads make them.

See also: ``tests/core/test_models.py`` (the numbers in one thread),
``tests/test_same_document_threads.py`` (whole SBOMs).
"""

# pylint: disable=protected-access

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from pitloom.core import models
from pitloom.core.models import (
    _clear_doc_counters,
    _forget_shared_counters,
    compute_doc_uuid,
    generate_spdx_id,
    reserve_spdx_ids,
)
from tests._other_thread import TableReadTwice


def _in_another_thread(call: Callable[[], str]) -> str:
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(call).result(30)


def test_a_document_two_threads_begin_is_numbered_in_each() -> None:
    """One's numbers and reservations are not the other's, whichever begins
    or goes on last."""
    doc_uuid = compute_doc_uuid("begun-twice", "1.0", [])
    namespace = f"https://spdx.org/spdxdocs/begun-twice-{doc_uuid}"

    def mint() -> str:
        spdx_id = generate_spdx_id("File", doc_name="begun-twice", doc_uuid=doc_uuid)
        return spdx_id.rpartition("#")[2]

    def begin() -> str:
        _clear_doc_counters(doc_uuid)
        return mint()

    _clear_doc_counters(doc_uuid)
    reserve_spdx_ids("begun-twice", doc_uuid, [f"{namespace}#File-2"])
    assert mint() == "File-1"
    assert _in_another_thread(begin) == "File-1"
    assert mint() == "File-3"


def test_beginning_a_document_leaves_the_others_alone() -> None:
    """Neither one this thread has begun nor one it shares starts anew."""
    begun, other = (compute_doc_uuid(name, "1.0", []) for name in ("one", "two"))
    shared = str(uuid4())

    def mint(doc_uuid: str) -> str:
        spdx_id = generate_spdx_id("File", doc_name="any", doc_uuid=doc_uuid)
        return spdx_id.rpartition("#")[2]

    _clear_doc_counters(begun)
    assert [mint(begun), mint(shared)] == ["File-1", "File-1"]
    _clear_doc_counters(other)
    assert [mint(begun), mint(shared), mint(other)] == ["File-2", "File-2", "File-1"]
    _forget_shared_counters(shared)


def test_a_document_no_thread_has_begun_is_numbered_for_all() -> None:
    """As a ``loom.run()``'s, whose elements any thread may add."""
    doc_uuid = str(uuid4())
    namespace = f"https://spdx.org/spdxdocs/shared-{doc_uuid}"

    def mint() -> str:
        spdx_id = generate_spdx_id("File", doc_name="shared", doc_uuid=doc_uuid)
        return spdx_id.rpartition("#")[2]

    reserve_spdx_ids("shared", doc_uuid, [f"{namespace}#File-2"])
    assert mint() == "File-1"
    assert _in_another_thread(mint) == "File-3"
    assert mint() == "File-4"
    _forget_shared_counters(doc_uuid)
    assert mint() == "File-1"
    _forget_shared_counters(doc_uuid)


def test_two_threads_never_get_one_number(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second asks as the first has read the table, before it writes."""
    doc_uuid = str(uuid4())
    left = TableReadTwice()
    monkeypatch.setitem(models._SHARED, doc_uuid, models._Numbers(left))

    def mint() -> str:
        return generate_spdx_id("File", doc_name="shared", doc_uuid=doc_uuid)

    left.let_in(mint)
    ids = [mint(), left.others(), mint()]
    numbers = sorted(str(spdx_id).rpartition("#")[2] for spdx_id in ids)
    assert numbers == ["File-1", "File-2", "File-3"]
