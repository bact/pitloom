# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An SBOM that is not UTF-8, which JSON must be: ``verify-wheel``,
``validate-wheel`` and ``embed-wheel --sbom`` refuse it in one wording,
which names the encoding only when the bytes prove it.

See also: tests/core/test_json_encoding.py (the proof) and
tests/assemble/test_embed_broken_sbom.py (an SBOM broken otherwise).
"""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from tests._wheel_fixtures import make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_TEXT = spdx3_sbom().decode("utf-8")
_ACTION = "save it as UTF-8 and embed it again [file-unreadable/not-utf8]"
_UTF_16 = f"SBOM is UTF-16, not UTF-8 as JSON requires; {_ACTION}"
_UTF_32 = f"SBOM is UTF-32, not UTF-8 as JSON requires; {_ACTION}"
_UNKNOWN = f"SBOM is not UTF-8 as JSON requires; {_ACTION}"
_EMPTY = (
    "not valid JSON for the SBOM; Expecting value: line 1 column 1 (char 0) "
    "[json-malformed]"
)

#: The SBOM's bytes and what its line says; ``None``: it is accepted.
_BYTES: dict[str, tuple[bytes, str | None]] = {
    "utf-8": (_TEXT.encode(), None),
    "utf-8-mark": (codecs.BOM_UTF8 + _TEXT.encode(), None),
    "utf-16-le-mark": (codecs.BOM_UTF16_LE + _TEXT.encode("utf-16-le"), _UTF_16),
    "utf-16-be-mark": (codecs.BOM_UTF16_BE + _TEXT.encode("utf-16-be"), _UTF_16),
    "utf-16-le": (_TEXT.encode("utf-16-le"), _UTF_16),
    "utf-16-be": (_TEXT.encode("utf-16-be"), _UTF_16),
    "utf-32-le-mark": (codecs.BOM_UTF32_LE + _TEXT.encode("utf-32-le"), _UTF_32),
    "utf-32-be-mark": (codecs.BOM_UTF32_BE + _TEXT.encode("utf-32-be"), _UTF_32),
    "utf-32-le": (_TEXT.encode("utf-32-le"), _UTF_32),
    "utf-32-be": (_TEXT.encode("utf-32-be"), _UTF_32),
    "latin-1": (_TEXT.replace("demo", "d\u00e9mo", 1).encode("latin-1"), _UNKNOWN),
    # Cut in the middle of a character.
    "utf-16-cut": (codecs.BOM_UTF16_LE + _TEXT.encode("utf-16-le")[:33], _UTF_16),
    "empty": (b"", _EMPTY),
}


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("command", ["verify-wheel", "validate-wheel"])
@pytest.mark.parametrize("kind", _BYTES)
def test_an_embedded_sbom_not_utf8_fails_its_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    command: str,
) -> None:
    """The whole of what is printed; the next wheel is still checked."""
    data, said = _BYTES[kind]
    if kind == "latin-1":
        assert b"\xe9" in data
    wheel = make_wheel(tmp_path / "a", sboms={"s.spdx3.json": data})
    other = make_wheel(tmp_path / "b", name="other", sboms={"s.cdx.json": b"{}"})
    done = run_cli(monkeypatch, capsys, command, wheel, other)
    errors = [line for line in done.err if line.startswith("ERROR: ")]
    if said is None:
        # validate-wheel goes on to what the schema says of it.
        assert not {"json-malformed", "file-unreadable/not-utf8"} & {*done.codes}
        assert command == "validate-wheel" or done.status == 0
        return
    assert done.status == 1
    unchecked = "ok" if command == "verify-wheel" else "skipped"
    assert done.out == [
        f"WHEEL={wheel.name} STATUS=failed",
        f"WHEEL={other.name} STATUS={unchecked}",
    ]
    member = f"{wheel.name}/demo-1.0.dist-info/sboms/s.spdx3.json"
    assert errors == [f"ERROR: loom {command}: FILE={member}: {said}"]
    assert not [line for line in done.err if wheel.name in line and line != errors[0]]


_CYCLONEDX = '{"bomFormat": "CycloneDX", "specVersion": "1.5", "x": "d\u00e9mo"}'
_SPDX_2 = '{"spdxVersion": "SPDX-2.3", "name": "d\u00e9mo"}'
_XML = '<bom xmlns="http://cyclonedx.org/schema/bom/1.5">d\u00e9mo</bom>'
_TAG_VALUE = "SPDXVersion: SPDX-2.3\nDocumentName: d\u00e9mo\n"


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("command", ["verify-wheel", "validate-wheel"])
@pytest.mark.parametrize(
    "encoded",
    [
        ("utf-8", None),
        ("utf-8-sig", None),
        ("utf-16", _UTF_16),
        ("utf-16-be", _UTF_16),
        ("utf-32-le", _UTF_32),
        ("latin-1", _UNKNOWN),
    ],
    ids=["utf8", "mark", "utf16", "utf16be", "utf32le", "latin1"],
)
@pytest.mark.parametrize(
    "document",
    [
        ("s.json", _TEXT, True),
        ("s.sbom", f"\r\n\t {_TEXT}", True),
        # Its name alone says it is JSON.
        ("s.spdx3.json", '["demo"]', None),
        ("s.cdx.json", _CYCLONEDX, True),
        ("s.spdx.json", _SPDX_2, True),
        ("s.cdx.xml", _XML, False),
        ("s.spdx", _TAG_VALUE, False),
        ("s.bin", " ", False),
    ],
    ids=["spdx3", "blank-first", "named", "cdx", "spdx2", "xml", "tag-value", "blank"],
)
def test_json_not_utf8_is_refused_under_any_name(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    document: tuple[str, str, bool | None],
    encoded: tuple[str, str | None],
    command: str,
) -> None:
    """JSON's rule, so its formats alone: no XML and no tag-value document."""
    member, text, judged = document
    encoding, known = encoded
    data = text.replace("demo", "d\u00e9mo").encode(encoding)
    wheel = make_wheel(tmp_path, sboms={member: data})
    done = run_cli(monkeypatch, capsys, command, wheel)
    errors = [line for line in done.err if line.startswith("ERROR: ")]
    if judged is not False and known:
        shown = f"{wheel.name}/demo-1.0.dist-info/sboms/{member}"
        assert (done.status, errors) == (
            1,
            [f"ERROR: loom {command}: FILE={shown}: {known}"],
        )
    else:
        assert "file-unreadable/not-utf8" not in done.codes


@pytest.mark.parametrize("kind", _BYTES)
def test_an_sbom_to_embed_not_utf8_changes_no_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    data, said = _BYTES[kind]
    wheel = make_wheel(tmp_path)
    before = wheel.read_bytes()
    given = tmp_path / "s.spdx3.json"
    given.write_bytes(data)
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", given)
    assert (done.status == 0) == (said is None) == (wheel.read_bytes() != before)
    if said is not None:
        errors = [line for line in done.err if line.startswith("ERROR: ")]
        assert errors == [f"ERROR: loom embed-wheel: FILE={given}: {said}"]


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "latin-1"])
def test_an_sbom_to_import_says_import(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    encoding: str,
) -> None:
    given = tmp_path / "s.spdx3.json"
    given.write_bytes(_TEXT.replace("demo", "d\u00e9mo").encode(encoding))
    registry = tmp_path / "r.json"
    done = run_cli(
        monkeypatch, capsys, "id", "import", given, "--id-registry", registry
    )
    assert done.status == 1 and not registry.exists()
    (error,) = [line for line in done.err if line.startswith("ERROR: ")]
    known = "not UTF-8" if encoding == "latin-1" else "UTF-16, not UTF-8"
    assert error.endswith(
        f"FILE={given}: SBOM is {known} as JSON requires; save it as UTF-8 and "
        "import it again [file-unreadable/not-utf8]"
    )
