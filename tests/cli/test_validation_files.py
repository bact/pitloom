# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A validation whose SPDX files were replaced on the way (a sign-in page with
status 200) says "not checked", never "valid" and never "invalid".

A server on this machine answers for ``spdx.org`` with the vendored files, one
of them replaced.

See also: :mod:`tests.cli.test_validation_not_run` (a file that did not
arrive), :mod:`tests.cli.test_validation_files_judged`,
:mod:`pitloom.cli.commands._spdx3_validation`.
"""

from __future__ import annotations

import codecs
import errno
import functools
import http.client
import http.server
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import spdx3_validate

from pitloom import __main__
from pitloom.cli.commands import _spdx3_validation as checking
from pitloom.messages.fragments import (
    ValidationFileReplacedError,
    was_not_downloaded,
)
from tests._loopback_server import ThreadingLoopbackHTTPServer
from tests._small_sbom import CONTEXT, small_sbom, write_json
from tests._spdx3_validate import SPDX_MODEL_DIR
from tests.assemble.conftest import _embed_sbom_entry, _make_dummy_wheel

# pylint: disable=protected-access,redefined-outer-name

pytestmark = [pytest.mark.loopback, pytest.mark.platform]

_CORE: Any = spdx3_validate.core
_FILES = {
    "context": ("spdx-context.jsonld", "application/ld+json"),
    "schema": ("spdx-json-schema.json", "application/json"),
    "shapes": ("spdx-model.ttl", "text/turtle"),
}
_PAGE = b"<!DOCTYPE html><html><body>Sign in to this network</body></html>"
#: What comes in place of a file: its body, and its type when not the file's.
_FAULTS: dict[str, Callable[[bytes], tuple[bytes, str | None]]] = {
    "page": lambda _: (_PAGE, "text/html"),
    "page-typed-as-the-file": lambda _: (_PAGE, None),
    "empty": lambda _: (b"", None),
    "other-json": lambda _: (b'{"error": "sign in"}', None),
    "list": lambda _: (b"[]", None),
    "import": lambda _: (b'{"@context": {"@import": "x"}}', None),
    # rdflib and jsonschema fail with an AttributeError or a TypeError.
    "query": lambda _: (b"<a>?</a>", None),
    "odd-schema": lambda _: (b'{"$schema": 5}', None),
    "cut": lambda whole: (whole[: len(whole) // 2], None),
}
_CODE = "[validation-network-failed/replaced]"
_CAUSE = "not checked, what spdx.org returned is not the SPDX 3 file needed"
_WHO = f"a sign-in or proxy page may have answered {_CODE}"


class _Site:  # pylint: disable=too-few-public-methods
    """What the server returns, and the files it was asked for."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        #: What is wrong with a file: a name of :data:`_FAULTS`, or "gone"
        #: (404); as a list, with its first, second... answer (``""``: nothing).
        self.faults: dict[str, str | list[str]] = {}
        #: The errors raised for a 404, closed at the end.
        self.errors: list[urllib.error.HTTPError] = []

    def answer(self, path: str) -> tuple[bytes, str]:
        name = next(k for k, (end, _) in _FILES.items() if path.endswith(end))
        self.asked.append(name)
        end, kind = _FILES[name]
        body = (SPDX_MODEL_DIR / "v3.0.1" / end).read_bytes()
        fault = self.faults.get(name, "")
        if isinstance(fault, list):
            fault = (fault + [""] * 9)[self.asked.count(name) - 1]
        if fault == "gone":
            return b"", ""
        if fault:
            body, other = _FAULTS[fault](body)
            kind = other or kind
        return body, kind


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[_Site]:
    """The server that answers every ``https`` request of ``urllib``."""
    made = _Site()

    class Handler(http.server.BaseHTTPRequestHandler):
        """Answers from *made*."""

        def do_GET(self) -> None:  # pylint: disable=invalid-name
            """One of the three files."""
            body, kind = made.answer(self.path)
            if not kind:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        # pylint: disable-next=redefined-builtin
        def log_message(self, format: str, *args: object) -> None:
            """Say nothing."""

    server = ThreadingLoopbackHTTPServer(("127.0.0.1", 0), Handler)

    class ToServer(urllib.request.HTTPSHandler):
        """Sends every request to *server*."""

        def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
            """Its answer."""

            def connect(_host: str, **_: object) -> http.client.HTTPConnection:
                port = server.server_address[1]
                return http.client.HTTPConnection("127.0.0.1", port, timeout=30)

            return self.do_open(connect, req)

    class Kept(urllib.request.HTTPDefaultErrorHandler):
        """Keeps each error raised, so that its socket is closed."""

        def http_error_default(self, *args: Any) -> Any:
            """Raise it."""
            req, file, code, text, headers = args
            error = urllib.error.HTTPError(req.full_url, code, text, headers, file)
            made.errors.append(error)
            raise error

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), ToServer(), Kept()
    )
    monkeypatch.setattr(urllib.request, "_opener", opener)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield made
    finally:
        for error in made.errors:
            error.close()
        server.shutdown()
        server.server_close()
        thread.join(30)


@pytest.fixture(params=["pinned", "released"])
def _build(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each build of the validator: the released one lets a parser's and a
    download's own error through, where the pinned one wraps it."""
    if request.param == "pinned":
        return

    def unwrapped(whole: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(whole)
        def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return whole(*args, **kwargs)
            except _CORE.SpdxValidateError as exc:
                if exc.__cause__ is not None:
                    raise exc.__cause__ from None
                raise

        return run

    monkeypatch.setattr(
        _CORE, "load_validation_data", unwrapped(_CORE.load_validation_data)
    )
    for name in ("load", "from_text"):
        whole = getattr(_CORE.Document, name)
        monkeypatch.setattr(_CORE.Document, name, unwrapped(whole))


def _loom(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *args: str
) -> tuple[int, str, list[str]]:
    monkeypatch.setattr("sys.argv", ["loom", *args])
    code = __main__.main()
    done = capsys.readouterr()
    return code, done.out, done.err.splitlines()


@pytest.mark.usefixtures("_build")
@pytest.mark.parametrize("kind", ["valid", "shacl"])
@pytest.mark.parametrize(
    "replaced", [(n, f) for n in _FILES for f in _FAULTS], ids="-".join
)
def test_a_replaced_file_is_no_verdict(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    replaced: tuple[str, str],
    kind: str,
) -> None:
    """One line, whatever the SBOM: nothing of the page, and no line of
    another library."""
    name, fault = replaced
    site.faults[name] = fault
    file = write_json(tmp_path, "a.spdx3.json", small_sbom(kind))
    code, out, err = _loom(monkeypatch, capsys, "fragment", "validate", file)
    assert (code, out) == (1, "")
    assert err == [f"ERROR: loom fragment validate: FILE={file}: {_CAUSE}; {_WHO}"]


@pytest.mark.usefixtures("_build")
@pytest.mark.parametrize("name", _FILES)
def test_a_file_that_is_not_there_is_no_verdict(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
) -> None:
    """Coded with each build of the validator, its own words before."""
    site.faults[name] = "gone"
    file = write_json(tmp_path, "a.spdx3.json", small_sbom())
    code, _, err = _loom(monkeypatch, capsys, "fragment", "validate", file)
    assert code == 1
    assert "HTTP Error 404" in err[0]
    assert len(err) == 2 and err[1].endswith("[validation-network-failed]")


@pytest.mark.usefixtures("_build")
@pytest.mark.parametrize(
    ("kind", "code"), [("valid", None), ("shacl", "[sbom-invalid]")]
)
def test_the_real_files_give_a_verdict_and_come_once(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    code: str | None,
) -> None:
    file = write_json(tmp_path, "a.spdx3.json", small_sbom(kind))
    status, _, err = _loom(monkeypatch, capsys, "fragment", "validate", file)
    assert status == (code is not None)
    assert err[-1].endswith(code or "1 document(s) valid")
    assert site.asked == ["context", "schema", "shapes"]


@pytest.mark.parametrize("merge", [[], ["--no-merge"]], ids=["merged", "no-merge"])
def test_several_sboms_are_not_checked_together(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    merge: list[str],
) -> None:
    site.faults["shapes"] = "page"
    files = [write_json(tmp_path, f"{n}.json", small_sbom()) for n in "ab"]
    code, out, err = _loom(monkeypatch, capsys, "fragment", "validate", *merge, *files)
    assert (code, out) == (1, "")
    assert err == [f"ERROR: loom fragment validate: the SBOMs were {_CAUSE}; {_WHO}"]


def test_validate_wheel_says_it_for_each_wheel(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    site.faults["context"] = "page"
    wheels = [_make_dummy_wheel(tmp_path, name, "1.0.0") for name in ("p", "q")]
    for wheel in wheels:
        _embed_sbom_entry(wheel, "s.spdx3.json", json.dumps(small_sbom("shacl")))
    code, out, err = _loom(monkeypatch, capsys, "validate-wheel", *map(str, wheels))
    assert code == 1
    assert out.count("STATUS=failed") == 2
    assert [line.endswith(_WHO) for line in err] == [True, True]


@pytest.mark.parametrize("given", [True, False], ids=["given", "generated"])
def test_embed_wheel_does_not_take_a_page_for_a_check(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    given: bool,
) -> None:
    """An SBOM given is not embedded; one generated is in the wheel already."""
    site.faults["context"] = "page"
    wheel = _make_dummy_wheel(tmp_path, "p", "1.0.0")
    before = wheel.read_bytes()
    file = write_json(tmp_path, "s.spdx3.json", small_sbom())
    sbom = ["--sbom", file] if given else []
    code, _, err = _loom(
        monkeypatch, capsys, "embed-wheel", str(wheel), *sbom, "--validate"
    )
    assert code == 1
    assert (wheel.read_bytes() == before) is given
    if given:
        end = f"FILE={file}: {_CAUSE}; no wheel was written {_CODE}"
        assert err[-1] == f"ERROR: loom embed-wheel: {end}"
    else:
        assert err[-1].endswith(_WHO)
    assert not any("sbom-invalid" in line for line in err)


@pytest.mark.parametrize("fault", ["page", "cut"], ids=["no-types", "no-parse"])
@pytest.mark.parametrize("kind", ["valid", "shacl"])
def test_a_context_replaced_only_once_is_read_again(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    fault: str,
) -> None:
    """The document is not judged by the graph the page gave."""
    site.faults["context"] = [fault]
    file = write_json(tmp_path, "a.spdx3.json", small_sbom(kind))
    code, _, err = _loom(monkeypatch, capsys, "fragment", "validate", file)
    assert code == (kind == "shacl")
    assert "validation-network-failed" not in err[-1]


def _with_context(context: object) -> bytes:
    """An SBOM with an element that has a *context* of its own, which
    ``rdflib`` reads as a file."""
    sbom = small_sbom()
    sbom["@graph"][-1]["@context"] = context
    return json.dumps(sbom).encode()


def _deep(levels: int) -> bytes:
    """An SBOM of elements inline in one another, too deep for the schema."""
    sbom = small_sbom()
    within: object = "https://example.org/a"
    for level in range(levels):
        info = {**sbom["@graph"][0], "@id": f"_:n{level}", "createdBy": [within]}
        within = {"type": "Person", "spdxId": f"urn:p{level}", "creationInfo": info}
    sbom["@graph"][0]["createdBy"] = [within]
    return json.dumps(sbom).encode()


_VALID = json.dumps(small_sbom()).encode()


@pytest.mark.usefixtures("site")
@pytest.mark.parametrize("bad", [_with_context("x"), _deep(20)], ids=["file", "deep"])
def test_a_wheel_not_loadable_does_not_end_the_batch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    bad: bytes,
) -> None:
    wheels = []
    for name, content in (("a", _VALID), ("b", bad), ("c", _VALID)):
        wheels.append(_make_dummy_wheel(tmp_path, name, "1.0.0"))
        _embed_sbom_entry(wheels[-1], "s.spdx3.json", content.decode())
    code, out, err = _loom(monkeypatch, capsys, "validate-wheel", *map(str, wheels))
    assert code == 1
    assert [line.split("STATUS=")[1] for line in out.splitlines()] == [
        "valid",
        "failed",
        "valid",
    ]
    assert err[-1].endswith("[sbom-invalid]") or err[-2].endswith("[sbom-invalid]")


@pytest.mark.usefixtures("_build", "site")
@pytest.mark.parametrize(
    "content",
    [
        b'{"@graph": []}',
        b'{"@context": "https://example.org/other", "@graph": []}',
        b'{"@context": ["' + CONTEXT.encode() + b'"], "@graph": []}',
        json.dumps(small_sbom("schema")).encode(),
        b'{"@context": "'
        + CONTEXT.encode()
        + b'", "@graph": [{"@id": 5, "@type": 5}]}',
        json.dumps({"@context": CONTEXT, "@graph": [{"@reverse": 5}]}).encode(),
        _with_context("x"),
        _with_context({"@import": "x"}),
        _deep(20),
    ],
    ids=[
        "no-context",
        "unknown",
        "two",
        "bad-type",
        "bad-id",
        "no-parse",
        "file",
        "import",
        "deep",
    ],
)
def test_a_fault_of_the_document_stays_its_own(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: bytes,
) -> None:
    path = tmp_path / "a.spdx3.json"
    path.write_bytes(content)
    code, _, err = _loom(monkeypatch, capsys, "fragment", "validate", str(path))
    assert code == 1
    assert err[-1].endswith("[sbom-invalid]")


def test_every_file_that_is_no_json_object_is_named(
    site: _Site,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Coded, before anything is downloaded; a byte order mark is no fault."""
    bad = {
        "text": (b"not JSON", "json-malformed"),
        "list": (b"[]", "json-malformed"),
        "deep": (b"[" * 100_000, "json-malformed"),
        "utf16": ('{"a": 1}'.encode("utf-16"), "file-unreadable/not-utf8"),
        "latin": (b'{"a": "\xe9"}', "file-unreadable/not-utf8"),
        "refused": (b"{}", "file-unreadable"),
    }
    files: list[str] = []
    for name, (content, _) in bad.items():
        (tmp_path / name).write_bytes(content)
        files.append(str(tmp_path / name))
    whole = Path.read_bytes

    def read_bytes(path: Path) -> bytes:
        if path.name == "refused":
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return whole(path)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    marked = tmp_path / "marked"
    marked.write_bytes(codecs.BOM_UTF8 + json.dumps(small_sbom()).encode())
    code, out, err = _loom(
        monkeypatch, capsys, "fragment", "validate", str(marked), *files, *files
    )
    assert (code, out, site.asked) == (1, "", [])
    assert len(err) == len(files)
    for line, file, (_, said) in zip(err, files, bad.values(), strict=True):
        assert f"FILE={file}: " in line
        assert line.endswith(f"[{said}]")


@pytest.mark.usefixtures("site")
def test_an_empty_sbom_is_valid_by_the_real_context_only(tmp_path: Path) -> None:
    """It names no type, so its graph shows nothing of the context."""
    file = write_json(tmp_path, "a.json", {"@context": CONTEXT, "@graph": []})
    assert not checking.validate_documents(_CORE, [file], check_merged=True)


def test_an_empty_sbom_is_not_checked_by_a_page(site: _Site, tmp_path: Path) -> None:
    site.faults["context"] = "page"
    file = write_json(tmp_path, "a.json", {"@context": CONTEXT, "@graph": []})
    with pytest.raises(ValidationFileReplacedError):
        checking.validate_documents(_CORE, [file], check_merged=True)


def test_a_document_that_is_not_json_needs_no_context(
    site: _Site, tmp_path: Path
) -> None:
    file = tmp_path / "a.json"
    file.write_bytes(b"not JSON")
    with pytest.raises(checking.DocumentsNotLoadedError, match="Invalid JSON"):
        checking.validate_documents(_CORE, [str(file)], check_merged=True)
    assert not site.asked


@pytest.mark.usefixtures("site")
def test_nothing_to_check_gives_nothing() -> None:
    assert not checking.validate_documents(_CORE, [], check_merged=True)


@pytest.mark.usefixtures("_build")
@pytest.mark.parametrize(
    ("answers", "raised"),
    [
        (["page", "gone"], urllib.error.HTTPError),
        (["page", "", "list"], ValidationFileReplacedError),
        (["page", "", "page"], ValidationFileReplacedError),
        (["cut", "", "page"], ValidationFileReplacedError),
        (["page", "", "cut"], ValidationFileReplacedError),
        (["cut", "", "gone"], urllib.error.HTTPError),
        (["", "", "cut"], ValidationFileReplacedError),
        (["", "", "cut", ""], ValidationFileReplacedError),
    ],
)
@pytest.mark.parametrize("kind", ["valid", "shacl"])
def test_a_context_that_comes_and_goes_is_no_verdict(
    site: _Site, tmp_path: Path, answers: list[str], raised: type[Exception], kind: str
) -> None:
    site.faults["context"] = [*answers, *answers[-1:]][:4]
    sbom = small_sbom(kind) if answers[0] else {"@context": CONTEXT, "@graph": []}
    file = write_json(tmp_path, "a.json", sbom)
    with pytest.raises(Exception) as caught:
        checking.validate_documents(_CORE, [file], check_merged=False)
    if raised is ValidationFileReplacedError:
        assert isinstance(caught.value, raised)
    else:
        assert was_not_downloaded(caught.value)


@pytest.mark.usefixtures("_build", "site")
def test_a_byte_order_mark_is_no_fault(tmp_path: Path) -> None:
    file = tmp_path / "a.json"
    file.write_bytes(codecs.BOM_UTF8 + json.dumps(small_sbom()).encode())
    assert not checking.validate_documents(_CORE, [str(file)], check_merged=False)
    file.write_bytes(json.dumps(small_sbom()).encode("utf-16"))
    with pytest.raises(checking.DocumentsNotLoadedError, match="utf-8"):
        checking.validate_documents(_CORE, [str(file)], check_merged=False)


@pytest.mark.usefixtures("site")
@pytest.mark.uncoded_output(r"^ERROR: loom embed-wheel: ")
@pytest.mark.parametrize(
    ("step", "gives", "said"),
    [
        *(
            (step, fault, str(fault))
            for step in (
                "Document.from_text",
                "load_validation_data",
                "schema_validator",
                "check_graph",
            )
            for fault in (MemoryError("m"), OSError(errno.EMFILE, "Too many files"))
        ),
        ("load_validation_data", (1, 2, 3), "too many values to unpack (expected 2)"),
        ("schema_validator", None, "'NoneType' object has no attribute 'is_valid'"),
        ("check_graph", None, "'NoneType' object is not iterable"),
    ],
    ids=lambda value: value if isinstance(value, str) else type(value).__name__,
)
def test_a_fault_of_the_program_is_said_as_itself(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    step: str,
    gives: object,
    said: str,
) -> None:
    """Neither the network's fault nor the SBOM's, with its traceback: want of
    memory or files, and a validator whose functions give something else."""

    def other(*_args: object, **_keywords: object) -> object:
        if isinstance(gives, Exception):
            raise gives
        return gives

    monkeypatch.setattr(f"spdx3_validate.core.{step}", other)
    wheel = _make_dummy_wheel(tmp_path, "p", "1.0.0")
    code, _, err = _loom(
        monkeypatch, capsys, "embed-wheel", str(wheel), "--validate", "-v"
    )
    assert code == 1
    assert any(line.startswith(f"ERROR: loom embed-wheel: {said}") for line in err)
    assert any("Traceback" in line for line in err)
    assert not any("sbom-invalid" in line or _CAUSE in line for line in err)
