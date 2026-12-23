# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values pages: what each ``<name>`` a catalogued line shows stands for.

They are pages of their own, beside the topic pages, so the index stays small
as the catalogue grows (``scripts/generate_message_reference.py``).

See also: tests/messages/test_generated_reference.py (the rest of the
generator).
"""

from __future__ import annotations

import importlib.util
import string
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pitloom.messages import FIELDS, FRAMES, MESSAGES, SUMMARIES, TOPIC_TITLES

pytestmark = pytest.mark.platform  # paths: the pages are files beside an index

_SCRIPT = (
    Path(__file__).resolve().parents[2] / "scripts" / ("generate_message_reference.py")
)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_message_reference", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


gen = _load()


def _used() -> set[str]:
    named = {n for m in MESSAGES.values() for ln in m.lines for n in ln.fields}
    framed = {n for f in FRAMES for n in f.fields}
    return named | framed | {n for s in SUMMARIES for n in s.fields}


@pytest.mark.parametrize("site", gen.SITES, ids=lambda s: s.index.parent.parent.name)
def test_the_values_pages_list_every_name_a_line_uses_once(site: Any) -> None:
    named: list[str] = []
    for part, text in zip(
        gen.VALUE_PARTS, gen.values_pages(site).values(), strict=True
    ):
        rows = [r.split("`")[1] for r in text.splitlines() if r.startswith("| `")]
        first, last = part.split("-")
        assert rows and all(first <= r.lstrip("'<")[0] <= last for r in rows)
        named += rows
    assert sorted(named) == sorted(FIELDS[n].shown for n in _used())


def test_the_parts_cover_the_alphabet_once() -> None:
    """A name of any first letter has one page."""
    letters = [
        chr(code)
        for first, last in (part.split("-") for part in gen.VALUE_PARTS)
        for code in range(ord(first), ord(last) + 1)
    ]
    assert letters == list(string.ascii_lowercase)


@pytest.mark.parametrize("site", gen.SITES, ids=lambda s: s.index.parent.parent.name)
def test_each_values_page_has_room_for_more_rows(site: Any) -> None:
    """Several KB, so a new field does not break an open branch."""
    for path, text in gen.values_pages(site).items():
        assert len(text.encode()) < gen.MAX_BYTES - 6_000, path.name


@pytest.mark.parametrize("site", gen.SITES, ids=lambda s: s.index.parent.parent.name)
def test_the_index_links_the_values_pages_and_holds_no_values_table(
    site: Any,
) -> None:
    body = gen.render(site)
    for part in gen.VALUE_PARTS:
        assert f"]({site.values_path(part).name})" in body
    assert "| Value | What it is |" not in body


def test_a_topic_is_never_named_as_a_values_page() -> None:
    """A topic of that name would write the page a values page owns."""
    assert not [t for t in TOPIC_TITLES if t.startswith(gen.VALUES_TOPIC)]


def test_the_values_pages_are_expected_pages_and_never_orphans() -> None:
    for site in gen.SITES:
        for part in gen.VALUE_PARTS:
            assert site.values_path(part) in gen.expected_pages(site)
            assert site.values_path(part) not in gen.orphans(site)


def test_a_name_no_page_takes_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    name = sorted(_used())[0]
    odd = {**FIELDS, name: replace(FIELDS[name], shown="<URL>")}
    monkeypatch.setattr(sys.modules[gen.values_blocks.__module__], "FIELDS", odd)
    with pytest.raises(ValueError, match=name):
        gen.values_pages(gen.SITES[0])
