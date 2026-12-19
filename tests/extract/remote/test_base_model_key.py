# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract.remote.base_model_key: which spellings name one
base model (the scheme and host of a URL in any case, a default port, a Hub
URL and its id) and which name two (a revision, a query that is no
credential), and the Hub model id a base model text names.

See also: :mod:`tests.assemble.test_ai_base_model` (the packages) and
:mod:`tests.assemble.test_ai_base_models_several` (the fold, said).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.extract.remote.base_model_key import (
    base_model_identity,
    base_model_key,
    hub_model_of,
    package_key,
)

#: A bare id is a path asked of the file system.
pytestmark = pytest.mark.platform

_HUB = "https://huggingface.co"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("https://EXAMPLE.org/m", "https://example.org/m"),
        ("HTTPS://example.org/m", "https://example.org/m"),
        ("https://example.org:443/m", "https://example.org/m"),
        ("http://example.org:80/m/", "http://example.org/m"),
        ("https://[::1]:443/m", "https://[::1]/m"),
        (f"{_HUB}:443/org/a", "org/a"),
        (f"{_HUB}/org/a/tree/main", "org/a"),
        ("org/a@main", "org/a"),
        (f"{_HUB}/org/a/tree/v1.0", "ORG/A@v1.0"),
        (f"{_HUB}/org/a/blob/v1.0/README.md", "org/a@v1.0"),
        # A credential's value is never part of a name: two values meet.
        ("https://example.org/dl?key=llama", "https://example.org/dl?key=mistral"),
    ],
    ids=[
        "host-case",
        "scheme-case",
        "https-port",
        "http-port",
        "ipv6-port",
        "hub-port",
        "default-branch",
        "at-default-branch",
        "revision-spellings",
        "revision-file",
        "credential-value",
    ],
)
def test_two_spellings_name_one_model(first: str, second: str) -> None:
    assert base_model_identity(first) & base_model_identity(second)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (f"{_HUB}/org/a/tree/v1.0", f"{_HUB}/org/a/tree/v2.0"),
        (f"{_HUB}/org/a/tree/v1.0", "org/a"),
        ("org/a@v1.0", "org/a"),
        ("https://example.org:8443/m", "https://example.org/m"),
        ("https://[::443]/m", "https://[::]/m"),
        ("https://e.org/dl?x=https://v:q@h/a", "https://e.org/dl?x=https://v:q@h/b"),
        ("https://e.org/dl?x=https://h/a", "https://e.org/dl?x=https://h/b"),
    ],
    ids=[
        "two-revisions",
        "revision-and-model",
        "at-revision-and-model",
        "other-port",
        "ipv6-no-port",
        "nested-userinfo",
        "query",
    ],
)
def test_two_spellings_name_two_models(first: str, second: str) -> None:
    assert not base_model_identity(first) & base_model_identity(second)


@pytest.mark.parametrize(
    ("text", "key"),
    [
        (
            f"{_HUB}/org/a/tree/v1.0",
            ("org/a@v1.0", f"{_HUB}/org/a/tree/v1.0"),
        ),
        (" Org/A@v1.0 ", ("Org/A@v1.0", f"{_HUB}/Org/A/tree/v1.0")),
        ("org/a@main", ("org/a", f"{_HUB}/org/a")),
        # No two-part model id before the "@": a text naming itself.
        ("user@example.com", ("user@example.com", None)),
        ("org/a@", ("org/a@", None)),
        ("datasets/o@v1", ("datasets/o@v1", None)),
        # The name masks a credential; the locator is as written.
        (
            "https://e.org/dl?x=https://v:q@h/a",
            (
                "https://e.org/dl?x=https://***:***@h/a",
                "https://e.org/dl?x=https://v:q@h/a",
            ),
        ),
        ("HTTP://?x", ("HTTP://?x", None)),
    ],
    ids=[
        "page-revision",
        "at-revision",
        "at-default-branch",
        "mail",
        "empty-revision",
        "dataset-revision",
        "nested-userinfo",
        "no-host",
    ],
)
def test_the_name_and_locator(text: str, key: tuple[str, str | None]) -> None:
    assert base_model_key(text) == key


@pytest.mark.parametrize(
    ("text", "hub_id"),
    [
        ("org/a", "org/a"),
        ("https://u:p@hf.co/org/a/", "org/a"),
        (f"{_HUB}/org/a/tree/main", "org/a"),
        (f"{_HUB}/org/a/tree/v1.0", None),
        ("datasets/o/d", None),
        ("Plain Name", None),
        ("https://example.org/org/a", None),
    ],
    ids=["id", "url", "default-branch", "revision", "dataset", "name", "other-site"],
)
def test_the_hub_model_a_text_names(text: str, hub_id: str | None) -> None:
    assert hub_model_of(text) == hub_id


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Org/A", "org/a"),
        ("Org/A@V1", "org/a@V1"),
        ("Plain Name", "Plain Name"),
        ("https://Example.org/m", "https://Example.org/m"),
    ],
    ids=["id", "at-revision", "name", "url"],
)
def test_a_package_name_as_compared(name: str, key: str) -> None:
    assert package_key(name) == key
