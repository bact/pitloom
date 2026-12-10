# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``attribution_text`` of a dependency whose author is a contributor
group ("et al.", "see AUTHORS"): what its provenance says in each case of
the run. A text fetched from the repository is a ``read`` claim of that
file; a sentence Pitloom composes (offline, not fetched, or after a failed
fetch) has no entry, and a failed fetch is a ``failed`` source outcome.
Nothing says "Fetched" unless the text was.

No network: ``urllib.request.urlopen`` is replaced in every test.

See also: test_deps_originator_claims.py (the ``author`` entry),
test_deps_enrichment_prefetch.py (the locator of each host).
"""

from __future__ import annotations

import io
import json
import logging
import urllib.request
from collections.abc import Callable, Iterator
from email.message import Message
from typing import Any
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import logging_config
from pitloom.assemble.spdx3 import deps_originator
from pitloom.assemble.spdx3._deps_authors_file import (
    AUTHORS_FILE_CAP,
    AuthorsFile,
    attribution,
    authors_file_claim,
    resolve_remote_authors_file,
)
from pitloom.assemble.spdx3.provenance import INSTALLED_DEPENDENCY_SOURCE
from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid, generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter

from .conftest import _make_ci

_REPO = "https://github.com/o/r"
_GROUP = "Ada Lovelace et al."
_COMPOSED = (
    "Attribution: This package includes contributions from additional "
    f"authors detailed in the AUTHORS file at {_REPO}."
)
_SOURCE = cm.SourceRef(label="AUTHORS", kind=cm.KIND_REPOSITORY, container=_REPO)


@pytest.fixture(autouse=True)
def _fresh_cache() -> Iterator[None]:
    """The fetch is memoised per process: clear it around each test."""
    resolve_remote_authors_file.cache_clear()
    yield
    resolve_remote_authors_file.cache_clear()


def _response(body: bytes, left: object = None) -> MagicMock:
    """An answer of *body*; *left*: what ``http.client`` still expects after
    the read (``length``), ``None`` for no declared length."""
    response = MagicMock()
    response.__enter__.return_value.read.side_effect = lambda size=-1: body[:size]
    response.__enter__.return_value.length = left
    return response


# One argument per part of the run.
def _run(
    urlopen: Any,
    *,
    repo_url: str = _REPO,
    offline: bool = False,
    detector: str = "auto",
) -> tuple[spdx3.software_Package, dict[str, Any], str, MagicMock]:
    """Apply the contributor group to a package; return the package, the
    statement of its provenance Annotation, its comment and the spy."""
    doc_uuid = compute_doc_uuid("attrtest", "1.0", [])
    _clear_doc_counters(doc_uuid)
    ci = _make_ci()
    package = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name="attrtest", doc_uuid=doc_uuid),
        name="pkg",
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_package(package)
    spy = MagicMock(spec=urllib.request.urlopen, side_effect=urlopen)
    with patch.object(urllib.request, "urlopen", spy):
        assert deps_originator._apply_originator(  # pylint: disable=protected-access
            [(_GROUP, None)], package, ci, "attrtest", doc_uuid, exporter,
            repo_url=repo_url,
            provenance_config=ProvenanceConfig(format="both", detail="full"),
            author_claim=deps_originator.dependency_author_claim(
                INSTALLED_DEPENDENCY_SOURCE, "pkg"
            ),
            offline=offline,
            content_type_detector=detector,
        )  # fmt: skip
    (annotation,) = [
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Annotation) and o.subject == package.spdxId
    ]
    return package, json.loads(str(annotation.statement)), str(package.comment), spy


def _no_fetch(*_args: Any, **_kwargs: Any) -> None:
    raise AssertionError("fetched")


@pytest.mark.parametrize(
    ("repo_url", "offline", "detector"),
    [
        (_REPO, True, "auto"),
        (_REPO, False, "extension"),
        ("https://example.com/o/r", False, "auto"),
        ("https://github.com/o", False, "auto"),
        ("ssh://gitlab.com/o/r", False, "auto"),
    ],
    ids=["offline", "extension", "other-host", "short-path", "ssh"],
)
def test_composed_text_has_no_entry(
    repo_url: str, offline: bool, detector: str
) -> None:
    """Nothing fetched: the sentence is Pitloom's, with no entry, no
    outcome and no "Fetched" anywhere."""
    package, statement, comment, spy = _run(
        _no_fetch, repo_url=repo_url, offline=offline, detector=detector
    )
    spy.assert_not_called()
    assert package.software_attributionText == [_COMPOSED.replace(_REPO, repo_url)]
    assert set(statement["field"]) == {"author"}
    assert "legacy" not in statement
    assert "outcome" not in json.dumps(statement)
    assert "attribution_text" not in comment
    assert "Fetched" not in json.dumps(statement) + comment


@pytest.mark.parametrize(
    ("size", "cut"),
    [(9, False), (AUTHORS_FILE_CAP, False), (AUTHORS_FILE_CAP + 1, True)],
)
def test_fetched_text_is_a_read_claim(size: int, cut: bool) -> None:
    """The fetched file's text, with a ``read`` claim of it: every facet,
    ``Change: cut`` only past the cap."""
    body = (b"Jane Doe\n" * (size // 9 + 1))[:size]
    package, statement, comment, spy = _run(lambda *_a, **_k: _response(body))
    spy.assert_called_once()
    assert package.software_attributionText == [body[:AUTHORS_FILE_CAP].decode()]
    expected = cm.Claim(
        field="attribution_text",
        source=_SOURCE,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        change=cm.ChangeSteps(kinds=(cm.CHANGE_CUT,)) if cut else None,
        rule=cm.RULE_DEFAULT_BRANCH,
    )
    record: dict[str, Any] = {
        "asserter": "originator",
        "basis": "declared",
        "container": _REPO,
        "kind": "repository",
        "rule": "default-branch",
        "source": "AUTHORS",
    }
    if cut:
        record["change"] = ["cut"]
    assert statement["field"]["attribution_text"] == record
    # The comment keeps a plain read of the repository's file out (the
    # minimal rule); a cut says how, so it stays.
    line = f"attribution_text: {claim_entry(expected)}"
    assert (line in comment) is cut
    assert "Fetched" not in json.dumps(statement) + comment


def _http(code: int) -> Callable[[], Exception]:
    return lambda: HTTPError(_REPO, code, "status", Message(), io.BytesIO(b""))


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (lambda: URLError("down"), cm.REASON_DOWNLOAD_NETWORK_FAILED),
        (lambda: URLError(TimeoutError("slow")), cm.REASON_DOWNLOAD_TIMEOUT),
        (lambda: TimeoutError("slow"), cm.REASON_DOWNLOAD_TIMEOUT),
        (_http(401), cm.REASON_ACCESS_DENIED),
        (_http(403), cm.REASON_ACCESS_DENIED),
        (_http(500), cm.REASON_DOWNLOAD_NETWORK_FAILED),
    ],
    ids=["network", "url-timeout", "timeout", "http-401", "http-403", "http-500"],
)
def test_failed_fetch_is_an_outcome(
    error: Callable[[], Exception], reason: str
) -> None:
    """A failed fetch: the composed sentence, no entry, and a ``failed``
    outcome of the file with its reason."""
    raised = error()

    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise raised

    package, statement, comment, spy = _run(fail)
    spy.assert_called_once()
    assert package.software_attributionText == [_COMPOSED]
    assert set(statement["field"]) == {"author"}
    outcome = cm.SourceOutcome(source=_SOURCE, outcome=cm.OUTCOME_FAILED, reason=reason)
    assert not cm.outcome_problems(outcome)
    written = (
        f"Source: AUTHORS | Kind: repository | Container: {_REPO} | "
        f"Outcome: failed | Reason: {reason}"
    )
    assert statement["source_outcome"] == [written]
    assert f"Source outcome/1: {written}" in comment
    assert "Fetched" not in json.dumps(statement) + comment


def test_http_404_writes_no_record_as_built() -> None:
    """HTTP 404 (no such file, or one a private repository does not
    show): the composed sentence, no entry and no outcome. As built, owner
    to confirm (step 5 page, question (a))."""
    raised = _http(404)()

    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise raised

    package, statement, comment, spy = _run(fail)
    spy.assert_called_once()
    assert package.software_attributionText == [_COMPOSED]
    assert set(statement) == {"field", "kind", "schema"}
    assert set(statement["field"]) == {"author"}
    assert "Source outcome" not in comment


@pytest.mark.parametrize(
    ("char", "before"),
    [("\u00e9", 1), ("\u20ac", 1), ("\u20ac", 2), ("\U0001f600", 2)],
    ids=["two-bytes", "three-bytes-1", "three-bytes-2", "four-bytes"],
)
def test_cut_drops_a_split_character(char: str, before: int) -> None:
    """A character the cut splits is dropped whole, never written as
    U+FFFD; the text up to it is kept."""
    body = b"a" * (AUTHORS_FILE_CAP - before) + char.encode() + b"tail"
    assert len(char.encode()) > before  # the character straddles the cap
    package, statement, _comment, _spy = _run(lambda *_a, **_k: _response(body))
    assert package.software_attributionText == ["a" * (AUTHORS_FILE_CAP - before)]
    assert statement["field"]["attribution_text"]["change"] == ["cut"]


def test_bytes_not_utf8_are_replaced() -> None:
    """A byte that is not UTF-8 inside a text read whole is U+FFFD, as
    any other text read with replacement."""
    package, _statement, _comment, _spy = _run(
        lambda *_a, **_k: _response(b"ab\xffcd\xc3")
    )
    assert package.software_attributionText == ["ab\ufffdcd\ufffd"]


def test_sentence_escapes_controls_in_the_url() -> None:
    """A line break, an ESC and a bidi mark in the repository URL are
    written escaped in the composed sentence."""
    url = _REPO + "/a\nb\x1bc\u202ed"
    package, _statement, _comment, _spy = _run(_no_fetch, repo_url=url, offline=True)
    (sentence,) = package.software_attributionText
    assert not {"\n", "\x1b", "\u202e"} & set(sentence)
    assert f"{_REPO}/a\\u000ab\\u001bc\\u202ed." in sentence


@pytest.mark.parametrize(
    "tail",
    [
        "/a | Evidence: not_measured | Reason: over-cap",
        "/a; Field: b",
        "/a\nb",
        "/a\u202eb",
    ],
    ids=["forged-segments", "semicolon-field", "newline", "bidi"],
)
def test_repository_url_forges_no_segment(tail: str) -> None:
    """A hostile repository URL, written as the claim's ``Container``,
    adds no segment and no line."""
    entry = claim_entry(authors_file_claim("AUTHORS", _REPO + tail, cut=False))
    benign = claim_entry(authors_file_claim("AUTHORS", _REPO, cut=False))
    assert "\n" not in entry
    assert "\u202e" not in entry
    keys = [part.split(":", 1)[0] for part in entry.split(" | ")]
    assert keys == [part.split(":", 1)[0] for part in benign.split(" | ")]
    parsed = cm.parse_claim_string(entry, field="attribution_text")
    assert not parsed.problems


def test_cut_keeps_replacement_of_bad_bytes_elsewhere() -> None:
    """A cut text with a byte that is not UTF-8 inside it: that byte is
    U+FFFD, and only the character the cut split is dropped."""
    body = b"ab\xffc" + b"a" * (AUTHORS_FILE_CAP - 5) + "\u00e9".encode()
    package, _statement, _comment, _spy = _run(lambda *_a, **_k: _response(body))
    assert package.software_attributionText == [
        "ab\ufffdc" + "a" * (AUTHORS_FILE_CAP - 5)
    ]


def test_sentence_escapes_tab_and_lone_surrogate() -> None:
    """A TAB and a lone surrogate in the repository URL are written as
    ``\\uXXXX`` in the composed sentence."""
    url = _REPO + "/a\tb\udcffc"
    package, _statement, _comment, _spy = _run(_no_fetch, repo_url=url, offline=True)
    (sentence,) = package.software_attributionText
    assert "\t" not in sentence
    sentence.encode("utf-8")  # no lone surrogate left
    assert f"{_REPO}/a\\u0009b\\udcffc." in sentence


def test_html_page_is_read_as_built() -> None:
    """A 200 answer that is an HTML page (a login page a redirect led to)
    is a ``read`` claim with the page as the text. As built, owner to
    confirm (step 5 page, question (b))."""
    body = b"<!DOCTYPE html><html><body>Sign in</body></html>"
    package, statement, _comment, _spy = _run(lambda *_a, **_k: _response(body))
    assert package.software_attributionText == [body.decode()]
    assert statement["field"]["attribution_text"]["source"] == "AUTHORS"


def test_empty_body_writes_no_record_as_built() -> None:
    """A 200 with an empty body: the composed sentence, no entry, no
    outcome. As built, owner to confirm (step 5 page, question (c))."""
    package, statement, _comment, _spy = _run(lambda *_a, **_k: _response(b""))
    assert package.software_attributionText == [_COMPOSED]
    assert set(statement) == {"field", "kind", "schema"}
    assert set(statement["field"]) == {"author"}


@pytest.mark.parametrize("size", [AUTHORS_FILE_CAP, AUTHORS_FILE_CAP + 1])
def test_a_cut_file_warns_once(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, size: int
) -> None:
    """Over the cap: one ``[over-cap]`` line for the file, the text cut
    and ``Change: cut``; at the cap: no line."""
    monkeypatch.setattr(logging_config, "_WARNED_ONCE", set())
    found = AuthorsFile("loc", None, "x", cut=size > AUTHORS_FILE_CAP)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        claims = [attribution(_REPO, "AUTHORS", found, "pkg").claim for _ in "ab"]
    expected = (
        "PACKAGE=pkg FILE=AUTHORS: larger than the 65536-byte authors-file cap;"
        " the first 65536 bytes kept"
    )
    over = size > AUTHORS_FILE_CAP
    assert caplog.messages == ([expected] if over else [])
    assert all(c is not None and (c.change is not None) is over for c in claims)


def test_a_bar_in_the_repository_url_is_kept_in_the_claim() -> None:
    """A repository URL holding ``|``: escaped in the claim text (never a
    segment), exact in the JSON record, and kept as it is in the sentence
    (attribution text, not a provenance value)."""
    repo = "https://example.invalid/o/a|b"
    found = attribution(repo, "AUTHORS", AuthorsFile("loc", None, "x"))
    assert found.claim is not None
    text = claim_entry(found.claim)
    assert "Container: https://example.invalid/o/a\\u007cb" in text
    assert cm.claim_record(found.claim)["container"] == repo
    parsed = cm.parse_claim_string(text, field="attribution_text")
    assert parsed.claim.source is not None and parsed.claim.source.container == repo
    sentence = attribution(repo, "AUTHORS", AuthorsFile("loc", None, None)).text
    assert sentence.endswith(f"at {repo}.")
