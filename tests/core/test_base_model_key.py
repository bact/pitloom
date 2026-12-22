# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.base_model_key: which spellings name one
base model (the scheme and host of a URL in any case, a default port, a Hub
URL and its id) and which name two (a revision, a query that is no
credential), and the Hub model id a base model text names.

See also: :mod:`tests.assemble.test_ai_base_model` (the packages) and
:mod:`tests.assemble.test_ai_base_models_several` (the fold, said).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core.base_model_key import (
    base_model_identity,
    base_model_key,
    dot_segment_part,
    hub_model_of,
    is_hub_url,
    names_hub_model,
    names_hub_revision,
    package_key,
)
from pitloom.core.url_masking import (
    mask_named_params,
    sanitize_url,
    strip_named_params,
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
        # A definite credential's value is never part of a name: two meet.
        ("https://e.org/dl?token=llama", "https://e.org/dl?token=mistral"),
        ("https://e.org/dl?key=llama", "https://e.org/dl?key=mistral"),
        ("https://u:p@e.org/dl", "https://v:q@e.org/dl"),
        (f"{_HUB}/org/m/tree/refs%2Fpr%2F1", "org/m@refs/pr/1"),
        ("org/m@v%31", "org/m@v1"),
        ("org/a@refs%2Fheads%2Fmain", "org/a"),
        (f"{_HUB}/gpt2/tree/v1", "gpt2@v1"),
        ("gpt2@main", f"{_HUB}/gpt2"),
        ("gpt2@refs/heads/main", "gpt2"),
        ("gpt2@refs%2Fheads%2Fmain", "gpt2"),
        (f"{_HUB}:/org/m", "org/m"),
        ("https://e.org:/m", "https://e.org/m"),
        ("https://e.org/m?", "https://e.org/m"),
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
        "credential-key",
        "userinfo",
        "revision-encoded",
        "revision-encoded-letter",
        "default-branch-encoded",
        "one-part-revision",
        "one-part-default-branch",
        "one-part-default-branch-ref",
        "one-part-default-branch-encoded",
        "hub-empty-port",
        "empty-port",
        "empty-query",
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
        (f"{_HUB}/org/m/tree/refs/heads/v1", "org/m@v1"),
        (f"{_HUB}/org/m/../../evil/x", "org/m"),
        (f"{_HUB}/org/m/tree/v1/../../../../evil/x", "org/m@v1"),
        ("org/m@v1/../../../evil/x", "org/m@v1"),
        ("gpt2@v1", "gpt2"),
    ],
    ids=[
        "two-revisions",
        "revision-and-model",
        "at-revision-and-model",
        "other-port",
        "ipv6-no-port",
        "nested-userinfo",
        "query",
        "branch-and-tag",
        "dot-segment",
        "dot-segment-revision",
        "dot-segment-at",
        "one-part-revision-and-model",
    ],
)
def test_two_spellings_name_two_models(first: str, second: str) -> None:
    assert not base_model_identity(first) & base_model_identity(second)


@pytest.mark.parametrize(
    ("name", "two"),
    [
        *((name, True) for name in ("sort-key", "session", "sid", "ticket", "otp")),
        *((name, False) for name in ("model_key", "modelKey", "code", "Code")),
    ],
)
def test_a_parameter_only_possibly_a_credential_tells_two_models_apart(
    name: str, two: bool
) -> None:
    """Its value is no proof two URLs name one model, so it is part of the
    identity; the name written out still leaves it out. ``code`` and
    ``model_key`` are no part of it (owner ruling R-05): the name shows two
    values alike. (A name the detector refuses, ``key`` or ``sig`` whole,
    is a credential: its value is left out of both.)"""
    llama, mistral = (f"https://e.org/get?{name}={v}" for v in ("llama", "mistral"))
    assert bool(base_model_identity(llama) & base_model_identity(mistral)) is not two
    assert base_model_key(llama)[0] == base_model_key(mistral)[0]
    assert "llama" not in base_model_key(llama)[0]
    assert base_model_identity(llama) == base_model_identity(f" {llama} ")


_GET = "https://e.org/get"


@pytest.mark.parametrize(
    ("first", "second", "one"),
    [
        ("#code=A", "#code=B", True),
        ("?%63ode=A", "?%63ode=B", True),
        ("?code=A&code=B", "?code=B&code=A", True),
        ("?Code=A", "?code=B", False),
        ("?modelKey=a", "?model_key=b", False),
        ("?a=b?code=A", "?a=b?code=B", True),
    ],
    ids=[
        "fragment",
        "encoded-name",
        "repeated",
        "name-case",
        "name-spelling",
        "nested",
    ],
)
def test_the_boundaries_of_a_value_left_out_of_the_identity(
    first: str, second: str, one: bool
) -> None:
    """Owner ruling R-05: a ``code`` or ``model_key`` value is no part of
    the identity wherever the parameter stands, however its name is
    encoded and in whatever order its values come; its name stays part of
    it, spelt as stated."""
    shared = base_model_identity(_GET + first) & base_model_identity(_GET + second)
    assert bool(shared) is one


def test_an_identity_keeps_no_secret_value() -> None:
    identity = base_model_identity(f"{_GET}?code=SECRETVAL&token=TOKENVAL")
    assert identity
    assert not any("SECRETVAL" in k or "TOKENVAL" in k for k in identity)


def test_a_named_parameter_alone_loses_its_value() -> None:
    """``strip_named_params`` leaves user information and any other
    parameter as they are, for ``sanitize_url`` to mask."""
    url = "https://u:pw@e.org/get?code=A&id=3&token=T#code=B"
    stripped = strip_named_params(url, frozenset({"code"}))
    assert stripped == "https://u:pw@e.org/get?code&id=3&token=T#code"
    assert (
        sanitize_url(stripped) == "https://***:***@e.org/get?code&id=3&token=***#code"
    )
    masked = mask_named_params(url, frozenset({"code"}))
    assert masked == "https://u:pw@e.org/get?code=***&id=3&token=T#code=***"


@pytest.mark.parametrize(
    "query",
    ["?code=SECRETVAL", "?model_key=SECRETVAL", "?id=1#modelKey=SECRETVAL"],
)
def test_a_written_locator_masks_a_code_or_model_key_value(query: str) -> None:
    """Owner ruling R-05 (2026-12-21): the value is masked where the
    locator is written too, in the style of a secret's; the name keeps
    neither."""
    name, locator = base_model_key(f" {_GET}{query} ")
    assert locator is not None
    assert "SECRETVAL" not in name
    assert "SECRETVAL" not in locator
    assert locator.endswith("=***")


@pytest.mark.parametrize(
    "url",
    [
        f"{_GET}?code=SECRETVAL&token=T0K",
        "https://u:pw@e.org/get?code=SECRETVAL",
        "https://bob@e.org/get?model_key=SECRETVAL",
    ],
    ids=["token", "password", "user"],
)
def test_a_locator_holding_a_credential_is_written_as_stated(url: str) -> None:
    """A URL that holds a credential besides its ``code`` is stated as the
    source states it (the one value, of one fingerprint, an acceptance
    names): masking its ``code`` alone would give it a second fingerprint
    an accepted one does not match. The name keeps neither value."""
    name, locator = base_model_key(url)
    assert locator == url
    assert "SECRETVAL" not in name


@pytest.mark.parametrize(
    ("text", "key"),
    [
        (
            f"{_HUB}/org/a/tree/v1.0",
            ("org/a@v1.0", f"{_HUB}/org/a/tree/v1.0"),
        ),
        (" Org/A@v1.0 ", ("Org/A@v1.0", f"{_HUB}/Org/A/tree/v1.0")),
        ("org/a@main", ("org/a", f"{_HUB}/org/a")),
        ("gpt2@main", ("gpt2", f"{_HUB}/gpt2")),
        (f"{_HUB}/gpt2/tree/v1", ("gpt2@v1", f"{_HUB}/gpt2/tree/v1")),
        # No model id before the "@", or a revision with "?" or "#": a text
        # naming itself.
        ("org/a@", ("org/a@", None)),
        ("datasets/o@v1", ("datasets/o@v1", None)),
        ("org/a@v1?x", ("org/a@v1?x", None)),
        ("org/a@v1#x", ("org/a@v1#x", None)),
        # A dot segment names no Hub model: as stated, no locator.
        ("org/m@../../evil/m", ("org/m@../../evil/m", None)),
        (
            f"{_HUB}/org/m/%2e%2e/%2E%2E/evil/x",
            (f"{_HUB}/org/m/%2e%2e/%2E%2E/evil/x", None),
        ),
        (
            "https://u:p@hf.co/org/m/tree/refs%2F..%2Fx",
            ("https://hf.co/org/m/tree/refs%2F..%2Fx", None),
        ),
        # The name leaves out a possible credential's value; the locator is
        # as written.
        (
            "https://e.org/get?model_key=llama",
            # Owner ruling R-05 (2026-12-21): its value masked when written.
            ("https://e.org/get?model_key", "https://e.org/get?model_key=***"),
        ),
        # The name masks a credential; the locator is as written.
        (
            "https://e.org/dl?x=https://v:q@h/a",
            (
                "https://e.org/dl?x=https://***:***@h/a",
                "https://e.org/dl?x=https://v:q@h/a",
            ),
        ),
        ("HTTP://?x", ("HTTP://?x", None)),
        # No parser takes it: a URL as written, never an error.
        ("https://[x/m", ("https://[x/m", "https://[x/m")),
        ("https://h::/m", ("https://h::/m", "https://h::/m")),
        # A percent-encoded revision is kept as written, in both.
        (
            "org/m@refs%2Fpr%2F1",
            ("org/m@refs%2Fpr%2F1", f"{_HUB}/org/m/tree/refs%2Fpr%2F1"),
        ),
        (f"{_HUB}/org/m/tree/v%31", ("org/m@v%31", f"{_HUB}/org/m/tree/v%31")),
    ],
    ids=[
        "page-revision",
        "at-revision",
        "at-default-branch",
        "one-part-at-default-branch",
        "one-part-page-revision",
        "empty-revision",
        "dataset-revision",
        "revision-query",
        "revision-fragment",
        "dot-segment-at",
        "dot-segment-encoded",
        "dot-segment-in-revision",
        "weak-credential",
        "nested-userinfo",
        "no-host",
        "unparsed-host",
        "empty-port-host",
        "encoded-at-revision",
        "encoded-page-revision",
    ],
)
def test_the_name_and_locator(text: str, key: tuple[str, str | None]) -> None:
    assert base_model_key(text) == key


@pytest.mark.parametrize(
    "text",
    [
        "user@example.com",
        "gpt2@v1",
        "llama@3.1",
        "pkg@^1.0.0",
        "git@hf.co:meta-llama/Llama-3.1-8B",
        "gpt2@..",
        "gpt2@refs%2Fpr%2F1",
    ],
    ids=["email", "revision", "version", "range", "ssh", "dots", "encoded"],
)
def test_a_one_part_text_with_an_at_is_a_plain_name(text: str) -> None:
    """Only ``<id>@main`` (and its spellings) is a Hub id; any other one-part
    text with ``@`` names itself, with no locator, no revision, no dot
    segment."""
    assert base_model_key(text) == (text, None)
    assert not names_hub_revision(text) and dot_segment_part(text) is None
    assert hub_model_of(text) is None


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
    ("text", "dotted", "revision"),
    [
        ("org/m", False, False),
        ("org/m@v1", False, True),
        (f"{_HUB}/gpt2/tree/v1", False, True),
        (f"{_HUB}/org/m/tree/main", False, False),
        ("org/m@./v1", True, False),
        (f"{_HUB}/org/./m", True, False),
        ("https://e.org/a/../b", False, False),
        ("Plain Name", False, False),
        (f"{_HUB}/org\\..\\evil", True, False),
        (f"{_HUB}/org/m\\..\\..\\evil\\x", True, False),
        (f"{_HUB}/org/..;/evil", True, False),
        (f"{_HUB}/org/m/tree/x%5C..%5Cy", True, False),
        ("org/m@x\\..\\y", True, False),
        ("org/m@..;x", True, False),
        (f"{_HUB}/org/m;x/tree/v1", False, False),
        ("https://huggingface.co:8443/org/../x", True, False),
        (f"{_HUB}/org/m?next=/../x", False, False),
    ],
    ids=[
        "id",
        "at",
        "page",
        "main",
        "dot-at",
        "dot-url",
        "other-site",
        "name",
        "backslash",
        "backslash-path",
        "path-parameter",
        "encoded-backslash-revision",
        "backslash-at",
        "path-parameter-at",
        "parameter-no-dot",
        "other-port",
        "dots-in-query",
    ],
)
def test_a_dot_segment_and_a_revision(text: str, dotted: bool, revision: bool) -> None:
    assert (dot_segment_part(text) is not None) is dotted
    assert names_hub_revision(text) is revision


@pytest.mark.parametrize(
    ("text", "part"),
    [
        (f"{_HUB}/org/m/tree/refs%2F..%2Fx", "revision"),
        ("org/m@../x", "revision"),
        (f"{_HUB}/org/../x", "path"),
        # A whole segment of %2E%2E is ``..`` to a browser (WHATWG URL),
        # resolved before the Hub reads a revision: a path part.
        (f"{_HUB}/org/m/tree/%2E%2E", "path"),
        ("org/m", None),
    ],
    ids=["encoded-revision", "at-revision", "path", "encoded-tree-segment", "none"],
)
def test_where_a_dot_segment_stands(text: str, part: str | None) -> None:
    assert dot_segment_part(text) == part


@pytest.mark.parametrize(
    ("text", "hub", "model"),
    [
        (f"{_HUB}/org/m", True, True),
        (f" {_HUB}/org/m/tree/v1 ", True, True),
        ("https://u:p@HF.CO/datasets/o/d", True, False),
        (f"{_HUB}/org/../x", True, False),
        (f"{_HUB}/", True, False),
        ("https://github.com/org/m", False, False),
        ("org/m", False, True),
        ("org/m@v1", False, True),
        ("Plain Name", False, False),
    ],
    ids=[
        "model",
        "revision",
        "dataset",
        "dotted",
        "root",
        "other-site",
        "id",
        "id-at",
        "name",
    ],
)
def test_a_hub_url_and_a_hub_model(text: str, hub: bool, model: bool) -> None:
    """A Hub host's URL is one whatever page it names; only a model's
    id, page or revision names a Hub model."""
    assert is_hub_url(text) is hub
    assert names_hub_model(text) is model


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Org/A", "org/a"),
        ("Org/A@V1", "org/a@V1"),
        ("Org/A@refs%2Fpr%2F1", "org/a@refs/pr/1"),
        ("GPT2@v1", "GPT2@v1"),
        ("Org/A@..", "Org/A@.."),
        ("Plain Name", "Plain Name"),
        ("https://Example.org/m", "https://Example.org/m"),
    ],
    ids=["id", "at-revision", "encoded-revision", "one-part", "dotted", "name", "url"],
)
def test_a_package_name_as_compared(name: str, key: str) -> None:
    assert package_key(name) == key
