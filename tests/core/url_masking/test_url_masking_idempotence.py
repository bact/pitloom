# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Masking a masked text changes nothing, for every public masker over the
parameter values of the other masking tests.

See also: ``test_url_masking_query.py``.
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable, Iterable, Iterator
from functools import partial
from pathlib import Path

import pytest

from pitloom.core.url_masking import (
    mask_checkout,
    mask_free_params,
    masked_given_path,
    sanitize_url,
    sanitize_url_credentials,
)

pytestmark = pytest.mark.platform

_MASKERS: dict[str, Callable[[str], str]] = {
    "given": masked_given_path,
    "line": partial(masked_given_path, line=True),
    "free": partial(masked_given_path, free_params=True),
    "line-free": partial(masked_given_path, line=True, free_params=True),
    "url": sanitize_url,
    "url-strict": partial(sanitize_url, weak=False),
    "credentials": sanitize_url_credentials,
    "params": mask_free_params,
    "checkout": mask_checkout,
}


def _strings(value: object) -> Iterator[str]:
    """Each string in *value*, a ``parametrize`` argument."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, Iterable) and not isinstance(value, bytes):
        for item in value:
            yield from _strings(getattr(item, "values", item))


def _cases() -> list[str]:
    """The strings the masking tests are parametrized with."""
    found: dict[str, None] = {}
    for path in sorted(Path(__file__).parent.glob("test_url_masking_*.py")):
        if path == Path(__file__):
            continue
        spec = importlib.util.spec_from_file_location(f"_cases_{path.stem}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for item in vars(module).values():
            for mark in getattr(item, "pytestmark", []):
                if mark.name == "parametrize":
                    found.update(dict.fromkeys(_strings(mark.args[1])))
    return list(found)


@pytest.mark.parametrize("name", _MASKERS)
def test_masking_twice_is_masking_once(name: str) -> None:
    mask = _MASKERS[name]
    cases = _cases()
    assert len(cases) > 500 and any("token=" in case for case in cases)
    changed = {}
    for case in cases:
        once = mask(case)
        # Also stable when a ``;`` follows, which a secret's value is read
        # over.
        for text in (once, mask(f"{once};")):
            if mask(text) != text:
                changed[case] = (text, mask(text))
    assert not changed


@pytest.mark.parametrize("name", _MASKERS)
@pytest.mark.parametrize(
    "text",
    [
        "?private_token=***;",
        "https://h/?private_token=***;",
        "https://h/#access_token=***;;",
        "https://h/?private_token=***;).",
        "https://h/?private_token=***;&a=1",
    ],
)
def test_a_masked_value_keeps_its_semicolon(name: str, text: str) -> None:
    assert _MASKERS[name](text) == text


@pytest.mark.parametrize(
    ("url", "masked"),
    [
        ("https:\\u:p@h\\dir\\a@b", "https://***:***@h\\dir\\a@b"),
        ("https:\\u:p?token=a/b&u@h\\r@v1", "https://***:***@h\\r@v1"),
        ("https:\\u:p@h\\x?e=me@x.org", "https://***:***@h\\x?e=me@x.org"),
        ("https://u:p?token=a/b&u@h2", "https://***:***@h2"),
        ("https://u:p@h/x?token=a/b&u@h2", "https://***:***@h/x?token=***&u@h2"),
    ],
)
def test_one_url_keeps_its_host_and_path(url: str, masked: str) -> None:
    assert sanitize_url(url) == masked


@pytest.mark.parametrize("name", [n for n in _MASKERS if n != "checkout"])
@pytest.mark.parametrize("secret", ["***;S3CRET", "***S3CRET", "S3CRET;***"])
def test_a_value_that_only_starts_like_a_mask_is_masked(name: str, secret: str) -> None:
    masked = _MASKERS[name](f"https://h/?private_token={secret}")
    assert masked == "https://h/?private_token=***"
