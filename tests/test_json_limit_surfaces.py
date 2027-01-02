# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""JSON over a limit of the parser (nesting, the digits of an integer) is said
to be not parsed, never "not valid JSON", in Pitloom's words, by every reader;
broken JSON is still "not valid JSON" in the parser's.

See also: :mod:`tests.core.test_json_encoding` (the rule itself) and
:mod:`tests.extract.model_sidecars.test_model_sidecars` (a model's own files).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom._sbom_document import refuse_broken_member
from pitloom._sbom_format import refuse_unusable_given_sbom
from pitloom.assemble.spdx3._fragments_read import parse_fragment
from pitloom.core.config_cascade import load_config_file
from pitloom.core.untrusted_text import escape_display_controls_in_json
from pitloom.export._spdx3_credentials._conflicts import _conflict_statement
from pitloom.extract.dataset import read_croissant
from pitloom.extract.lock._lock_io import load_lock_json, load_lock_toml
from pitloom.extract.project.setuptools import read_pyproject_toml
from pitloom.id_registry import IdRegistry
from pitloom.messages import code_of
from pitloom.messages.fragments import FragmentReadError, warn_fragment_unread
from tests.assemble.conftest import _make_dummy_wheel
from tests.warning_helpers import error_lines

pytestmark = pytest.mark.platform

_LOG = logging.getLogger("pitloom.test_json_limit")
_DIGITS = '{"@context": "x", "@graph": [], "n": ' + "9" * 5000 + "}"
#: Over any interpreter's limit: some 3.14 releases read 100,000 levels.
_DEEP = "[" * 1_000_000 + "]" * 1_000_000
#: The same for a TOML file, within the cap of a project file.
_DEEP_TOML = "n = " + "[" * 100_000 + "]" * 100_000
_FAR = "an integer of too many digits"
_NESTED = "arrays and objects nested too deeply"


def _given(path: Path) -> None:
    refuse_unusable_given_sbom("x.json", path.read_text(encoding="utf-8"))


def _embedded(path: Path) -> None:
    refuse_broken_member("a.spdx3.json", path.read_bytes(), "x.json")


#: Each reader and the documents it takes: a Croissant one has its own cap
#: of nesting, met before the parse.
_READERS: dict[str, tuple[Callable[[Path], object], str, list[str]]] = {
    "given-sbom": (_given, "for the SBOM", [_DIGITS, _DEEP]),
    "embedded-sbom": (_embedded, "for the SBOM", [_DIGITS, _DEEP]),
    "registry": (IdRegistry.load, "for the ID registry", [_DIGITS, _DEEP]),
    "croissant": (read_croissant, "for the Croissant document", [_DIGITS]),
}


@pytest.mark.parametrize("reader", sorted(_READERS))
def test_a_limit_of_the_parser_is_not_called_invalid_json(
    tmp_path: Path, reader: str
) -> None:
    read, use, documents = _READERS[reader]
    path = tmp_path / "x.json"
    for text in (*documents, '{"n": '):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError) as raised:
            read(path)
        said = str(raised.value)
        assert code_of(raised.value) == "json-malformed"
        if text == '{"n": ':
            assert f"x.json: not valid JSON {use}; " in said
            continue
        why = _FAR if text == _DIGITS else _NESTED
        assert said.endswith(f"x.json: JSON not parsed {use}; {why}")


def test_fragment_validate_names_every_file_over_a_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    said = {
        "digits.json": (_DIGITS, f"JSON not parsed for the SBOM; {_FAR}"),
        "deep.json": (_DEEP, f"JSON not parsed for the SBOM; {_NESTED}"),
        "cut.json": ('{"n": ', "not valid JSON for the SBOM; "),
    }
    for name, (text, _) in said.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["loom", "fragment", "validate", *said])
    assert __main__.main() == 1
    captured = capsys.readouterr()
    assert not captured.out
    lines = captured.err.splitlines()
    for line, (name, (_, why)) in zip(lines, said.items(), strict=True):
        assert line.startswith(f"ERROR: loom fragment validate: FILE={name}: {why}")
        assert line.endswith(" [json-malformed]")


@pytest.mark.parametrize(
    ("text", "toml", "why"),
    [(_DIGITS, "n = " + "9" * 5000, _FAR), (_DEEP, _DEEP_TOML, _NESTED)],
    ids=["digits", "deep"],
)
def test_a_fragment_and_a_lock_file_give_the_limit_in_our_words(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: str, toml: str, why: str
) -> None:
    with pytest.raises(FragmentReadError) as raised:
        parse_fragment(text.encode(), file="f.json")
    assert (raised.value.stage, str(raised.value)) == ("json", why)
    for needed, end in ((False, "not merged"), (True, "required, so the merge will")):
        warn_fragment_unread(_LOG, "f.json", raised.value, required=needed)
        said = caplog.records.pop().getMessage()
        assert said.startswith(
            f"FILE=f.json: SBOM fragment not parsed as JSON ({why}); {end}"
        )
    locks = {
        "Pipfile.lock": (load_lock_json, text),
        "uv.lock": (load_lock_toml, toml),
    }
    for name, (load, body) in locks.items():
        lock = tmp_path / name
        lock.write_text(body, encoding="utf-8")
        with caplog.at_level(logging.WARNING):
            assert load(lock) is None
        assert why in caplog.records[-1].getMessage()
    assert len(caplog.records) == len(locks)
    settings = tmp_path / "c.toml"
    settings.write_text(toml, encoding="utf-8")
    with pytest.raises(ValueError) as refused:
        load_config_file(settings)
    assert str(refused.value).endswith(f"c.toml: TOML not parsed; {why}")
    assert code_of(refused.value) == "config-malformed"
    assert "sys." not in caplog.text and "recursion" not in caplog.text


@pytest.mark.parametrize(
    ("body", "shown"),
    [
        (b"n = " + b"9" * 5000, None),
        (b"n = " + b"[" * 100_000, None),
        (b'n = "\xff"', None),
        (b"n = 1", {"n": 1}),
    ],
    ids=["digits", "deep", "latin-1", "sound"],
)
def test_a_build_backend_lookup_reads_no_unparseable_pyproject(
    tmp_path: Path, body: bytes, shown: object
) -> None:
    """As for a syntax error: whoever needs the file says it."""
    (tmp_path / "pyproject.toml").write_bytes(body)
    assert read_pyproject_toml(tmp_path) == shown


def test_a_statement_nested_too_deeply_is_text_to_the_exporter() -> None:
    """A merged fragment may hold one: no conflict record, and escaped as
    text, whether the parser stops at it or the walk of what it gave."""
    element = {"contentType": "application/json", "statement": _DEEP}
    assert _conflict_statement(element) is None
    walked = '{"a":' * 2500 + "1" + "}" * 2500
    for text in (_DEEP, walked):
        shown = escape_display_controls_in_json(f'{{"\u202e":{text}}}')
        assert shown == f'{{"\\\\u202e":{text}}}'
        assert escape_display_controls_in_json(text) == text


#: An SBOM with a credential in a URL.
_UNSAFE = (
    b'{"@context": "x", "@graph": [{"type": "software_Package", "spdxId": '
    b'"https://ex.org/p", "software_homePage": "https://u:S3CRET@h.example/x"}]}'
)
_REFUSE = ["--refuse-url-credentials"]


@pytest.mark.parametrize(
    ("body", "code", "more"),
    [
        (
            b"\xef\xbb\xbf" + b'{"@context": "x", "@graph": []}',
            "json-malformed/bom",
            [],
        ),
        (_UNSAFE, "credentials-unsafe/written", []),
        (b"{", "json-malformed", []),
        (_DIGITS.encode(), "json-malformed", []),
        (_UNSAFE, "credentials-unsafe/refused", _REFUSE),
    ],
    ids=["byte-order-mark", "credential", "broken", "digits", "credential-refused"],
)
def test_one_given_sbom_is_said_once_for_several_wheels(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    body: bytes,
    code: str,
    more: list[str],
) -> None:
    wheels = [_make_dummy_wheel(tmp_path / n, n, "1.0.0") for n in ("one", "two")]
    before = [wheel.read_bytes() for wheel in wheels]
    sbom = tmp_path / "bom.json"
    sbom.write_bytes(body)
    argv = ["loom", "embed-wheel", *map(str, wheels), "--sbom", str(sbom)]
    monkeypatch.setattr(sys, "argv", argv + more)
    status = __main__.main()
    out, err = capsys.readouterr()
    # a refused credential: its own line and the total
    said = 2 if code == "credentials-unsafe/refused" else 1
    assert err.count(f"[{code}]") == said
    refused = code in ("json-malformed", "credentials-unsafe/refused")
    # one record a wheel embedded, nothing for a refused SBOM
    assert len(out.splitlines()) == (0 if refused else 2)
    assert (status, len(error_lines(err))) == ((1, said) if refused else (0, 0))
    # a refused SBOM changes no wheel; one only stripped of its mark is in all
    changed = [w.read_bytes() != old for w, old in zip(wheels, before, strict=True)]
    assert changed == [not refused] * 2
