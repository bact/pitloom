# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A validation whose SPDX files were replaced on the way (a sign-in page with
status 200) says "not checked", never "valid" and never "invalid".

A server on this machine answers for ``spdx.org`` with the vendored files, one
of them replaced.

See also: :mod:`tests.cli.test_validation_not_run` (a file that did not
arrive), :mod:`pitloom.cli.commands._spdx3_validation`.
"""

from __future__ import annotations

import codecs
import errno
import functools
import http.client
import http.server
import json
import logging
import threading
import urllib.error
import urllib.request
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import rdflib
import spdx3_validate

from pitloom import __main__
from pitloom.cli.commands import _spdx3_validation as checking
from pitloom.messages.fragments import ValidationFileReplacedError
from tests._loopback_server import ThreadingLoopbackHTTPServer
from tests._spdx3_validate import SPDX_MODEL_DIR
from tests.assemble.conftest import _embed_sbom_entry, _make_dummy_wheel

# pylint: disable=protected-access,redefined-outer-name

pytestmark = [pytest.mark.loopback, pytest.mark.platform]

_CORE: Any = spdx3_validate.core
_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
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
    "cut": lambda whole: (whole[: len(whole) // 2], None),
}
_CODE = "[validation-network-failed/replaced]"
_CAUSE = "not checked, what spdx.org returned is not the SPDX 3 file needed"
_WHO = f"a sign-in or proxy page may have answered {_CODE}"


class _Site:  # pylint: disable=too-few-public-methods
    """What the server returns, and the files it was asked for."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.faults: dict[str, str] = {}
        #: The file that is not there (404).
        self.missing = ""
        #: Replace only this many answers of a file.
        self.times = 99
        #: The errors raised for a 404, closed at the end.
        self.errors: list[urllib.error.HTTPError] = []

    def answer(self, path: str) -> tuple[bytes, str]:
        name = next(k for k, (end, _) in _FILES.items() if path.endswith(end))
        self.asked.append(name)
        end, kind = _FILES[name]
        body = (SPDX_MODEL_DIR / "v3.0.1" / end).read_bytes()
        if name in self.faults and self.asked.count(name) <= self.times:
            body, other = _FAULTS[self.faults[name]](body)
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
            if made.missing == made.asked[-1]:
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

        def http_error_default(self, req, fp, code, msg, hdrs):  # type: ignore[no-untyped-def]
            """Raise it."""
            made.errors.append(
                urllib.error.HTTPError(req.full_url, code, msg, hdrs, fp)
            )
            raise made.errors[-1]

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


def _document(kind: str = "valid") -> dict[str, Any]:
    """A small SBOM; one that breaks only a SHACL rule (made by a package),
    or one that breaks the schema (no name of a type)."""
    package: dict[str, Any] = {
        "type": "software_Package",
        "spdxId": "https://example.org/p",
        "creationInfo": "_:c",
        "name": "one",
    }
    if kind == "shacl":
        package["originatedBy"] = ["https://example.org/p"]
    if kind == "schema":
        package["type"] = "software_Pakkage"
    info = {
        "type": "CreationInfo",
        "@id": "_:c",
        "specVersion": "3.0.1",
        "created": "2026-01-01T00:00:00Z",
        "createdBy": ["https://example.org/a"],
    }
    person = {
        "type": "Person",
        "spdxId": "https://example.org/a",
        "creationInfo": "_:c",
        "name": "a",
    }
    return {"@context": _CONTEXT, "@graph": [info, person, package]}


def _write(folder: Path, name: str, data: object) -> str:
    path = folder / name
    path.write_bytes(json.dumps(data).encode())
    return str(path)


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
    file = _write(tmp_path, "a.spdx3.json", _document(kind))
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
    site.missing = name
    file = _write(tmp_path, "a.spdx3.json", _document())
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
    file = _write(tmp_path, "a.spdx3.json", _document(kind))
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
    files = [_write(tmp_path, f"{n}.json", _document()) for n in "ab"]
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
        _embed_sbom_entry(wheel, "s.spdx3.json", json.dumps(_document("shacl")))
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
    file = _write(tmp_path, "s.spdx3.json", _document())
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
    site.faults["context"] = fault
    site.times = 1
    file = _write(tmp_path, "a.spdx3.json", _document(kind))
    code, _, err = _loom(monkeypatch, capsys, "fragment", "validate", file)
    assert code == (kind == "shacl")
    assert "validation-network-failed" not in err[-1]


@pytest.mark.usefixtures("_build", "site")
@pytest.mark.parametrize(
    "content",
    [
        b'{"@graph": []}',
        b'{"@context": "https://example.org/other", "@graph": []}',
        b'{"@context": ["' + _CONTEXT.encode() + b'"], "@graph": []}',
        json.dumps(_document("schema")).encode(),
        b'{"@context": "'
        + _CONTEXT.encode()
        + b'", "@graph": [{"@id": 5, "@type": 5}]}',
    ],
    ids=["no-context", "unknown", "two", "bad-type", "bad-id"],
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
    files = []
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
    marked.write_bytes(codecs.BOM_UTF8 + json.dumps(_document()).encode())
    code, out, err = _loom(
        monkeypatch, capsys, "fragment", "validate", str(marked), *files
    )
    assert (code, out, site.asked) == (1, "", [])
    assert len(err) == len(files)
    for line, file, (_, said) in zip(err, files, bad.values(), strict=True):
        assert f"FILE={file}: " in line
        assert line.endswith(f"[{said}]")


@pytest.mark.usefixtures("site")
def test_an_empty_sbom_is_valid_by_the_real_context_only(tmp_path: Path) -> None:
    """It names no type, so its graph shows nothing of the context."""
    file = _write(tmp_path, "a.json", {"@context": _CONTEXT, "@graph": []})
    assert not checking.validate_documents(_CORE, [file], check_merged=True)


def test_an_empty_sbom_is_not_checked_by_a_page(site: _Site, tmp_path: Path) -> None:
    site.faults["context"] = "page"
    file = _write(tmp_path, "a.json", {"@context": _CONTEXT, "@graph": []})
    with pytest.raises(ValidationFileReplacedError):
        checking.validate_documents(_CORE, [file], check_merged=True)


def test_a_document_that_is_not_json_needs_no_context(
    site: _Site, tmp_path: Path
) -> None:
    file = tmp_path / "a.json"
    file.write_bytes(b"not JSON")
    with pytest.raises(_CORE.SpdxValidateError, match="Invalid JSON"):
        checking.validate_documents(_CORE, [str(file)], check_merged=True)
    assert not site.asked


@pytest.mark.usefixtures("site")
def test_nothing_to_check_gives_nothing() -> None:
    assert not checking.validate_documents(_CORE, [], check_merged=True)


def test_a_download_that_fails_the_second_time_is_one(
    site: _Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The context is a page, and the network is gone when it is tried alone."""
    site.faults["context"] = "page"
    file = _write(tmp_path, "a.json", _document())

    def gone(*_args: object, **_kwargs: object) -> None:
        raise ConnectionResetError("gone")

    monkeypatch.setattr(_CORE.Document, "from_text", gone)
    whole = _CORE.Document(file, _document(), [], _CORE.find_version(_CONTEXT))
    monkeypatch.setattr(_CORE.Document, "load", lambda _path: whole)
    with pytest.raises(ConnectionResetError):
        checking.validate_documents(_CORE, [file], check_merged=False)


_SHAPES = (SPDX_MODEL_DIR / "v3.0.1" / "spdx-model.ttl").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("change", "usable"),
    [
        (lambda text: text, True),
        (lambda text: text.replace("sh:message", "  sh:message") + "\n\n", True),
        (lambda text: text[: text.index("\n\n") + 2], False),
        (lambda text: text[: text.rindex(" .\n", 0, len(text) * 2 // 3) + 3], False),
        (lambda text: text.replace("/3.0.1/", "/3.0.0/"), False),
    ],
    ids=["whole", "reformatted", "prefixes-only", "cut-between-two", "other-version"],
)
def test_the_shapes_are_judged_by_what_they_describe(
    change: Callable[[str], str], usable: bool
) -> None:
    graph = rdflib.Graph()
    graph.parse(data=change(_SHAPES), format="turtle")
    version = _CORE.find_version(_CONTEXT)
    assert checking._shapes_are_usable(graph, version) is usable


@pytest.mark.parametrize(
    ("schema", "usable"),
    [
        (None, True),
        ({}, False),
        ({"required": ["@context"]}, False),
        ({"required": ["none"]}, False),
        ({"properties": {"@graph": {"items": {"required": ["type"]}}}}, False),
    ],
    ids=["real", "empty", "any-element", "refuses-all", "no-context-needed"],
)
def test_the_schema_is_judged_by_what_it_refuses(
    schema: dict[str, Any] | None, usable: bool
) -> None:
    if schema is None:
        file = SPDX_MODEL_DIR / "v3.0.1" / "spdx-json-schema.json"
        schema = json.loads(file.read_bytes())
    validator = _CORE.schema_validator(schema)
    version = _CORE.find_version(_CONTEXT)
    assert checking._schema_is_usable(validator, version) is usable


def test_the_libraries_are_quiet_only_meanwhile(
    capsys: pytest.CaptureFixture[str],
) -> None:
    logger, top = logging.getLogger("rdflib.term"), logging.getLogger("rdflib")
    before = (top.propagate, top.handlers[:])
    with pytest.raises(ValueError, match="x"), checking._libraries_quiet():
        logger.warning("a page is no URI")
        warnings.warn("empty", UserWarning, stacklevel=1)
        raise ValueError("x")
    assert capsys.readouterr().err == ""
    assert (top.propagate, top.handlers) == before


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("check_merged", [True, False])
def test_the_findings_are_those_of_the_validators_own_run(
    tmp_path: Path, check_merged: bool
) -> None:
    """:func:`validate_documents` runs the steps of ``validate`` itself: both
    must agree, on one document, several, and their merged graph."""
    kinds = ("valid", "shacl", "schema")
    files = {k: _write(tmp_path, f"{k}.json", _document(k)) for k in kinds}
    later = _document()
    later["@graph"][0]["created"] = "2026-01-02T00:00:00Z"
    files["later"] = _write(tmp_path, "later.json", later)
    found = 0
    for names in (["valid"], ["shacl"], ["schema"], ["valid", "later"], [*files]):
        paths = [files[name] for name in names]
        ours = checking.validate_documents(_CORE, paths, check_merged=check_merged)
        theirs = spdx3_validate.validate(paths, check_merged=check_merged).errors
        assert sorted(ours) == sorted((e.source, e.kind, e.message) for e in theirs)
        found += len(ours)
    assert found
