# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for Pitloom CLI `fragment list` command.

See also: test_cli_fragment.py (`fragment validate` -- split out once
this file grew past the project's file-size soft limit).
"""

from __future__ import annotations

import errno
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

from pitloom import __main__
from pitloom.assemble.spdx3 import _fragments_read
from pitloom.cli.commands.fragment import (
    _fragment_read_status,
    _report_fragment,
)
from pitloom.core.config import FragmentConfig
from pitloom.messages.targets import (
    FRAGMENT_LINE,
    REQUIRED_FRAGMENT_LINE,
)

_DIGEST = "de" * 32
_MINIMAL_PROJECT = '[project]\nname = "smoke"\nversion = "0.1.0"\n'


def _unread_document_id() -> str:
    """The project's own document id, never needed for an unread fragment."""
    raise AssertionError("own document id resolved for an unread fragment")


def _write_pyproject(tmp_path: Path, fragment_toml: str) -> None:
    (tmp_path / "pyproject.toml").write_text(_MINIMAL_PROJECT + fragment_toml)


def test_fragment_list_no_fragments_configured(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _write_pyproject(tmp_path, "")
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    assert __main__.main() == 0
    # Nothing on stdout: the hint is an INFO: line.
    assert capsys.readouterr() == ("", "INFO: fragment list: no fragments configured\n")


def test_fragment_list_plain_string_entry(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A plain-string files entry (no describes/sha256/etc.) shows DESCRIBES=- and
    SHA256=- -- the "backward-compatible" shorthand form."""
    (tmp_path / "a.spdx3.json").write_text('{"@graph": [{"x": 1}]}')
    _write_pyproject(tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["a.spdx3.json"]\n')
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    out = capsys.readouterr().out
    assert out.startswith("PATH=a.spdx3.json DESCRIBES=- REQUIRED=false ")
    assert " DESCRIBES=- REQUIRED=false EXISTS=true ELEMENTS=1 SHA256=-" in out


def test_fragment_list_table_entry_sha256_match(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A full table entry with describes and a correct sha256 shows DESCRIBES=ai_model
    and SHA256=match."""
    content = '{"@graph": [{"x": 1}, {"y": 2}]}'
    (tmp_path / "model.spdx3.json").write_text(content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    _write_pyproject(
        tmp_path,
        "\n[tool.pitloom.fragment]\nfiles = ["
        f'{{ path = "model.spdx3.json", describes = "ai_model", sha256 = "{digest}" }}'
        "]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    out = capsys.readouterr().out
    assert "DESCRIBES=ai_model" in out
    assert "SHA256=match" in out
    assert "ELEMENTS=2" in out


def test_fragment_list_sha256_mismatch_warns(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    (tmp_path / "model.spdx3.json").write_text('{"@graph": []}')
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "model.spdx3.json", '
        f'sha256 = "{_DIGEST}" }}]\n',
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    actual = hashlib.sha256(b'{"@graph": []}').hexdigest()
    with caplog.at_level("WARNING", logger="pitloom.cli.commands.fragment"):
        result = __main__.main()
    assert result == 0
    assert [(r.message, getattr(r, "pitloom_code", None)) for r in caplog.records] == [
        (
            f"FILE=model.spdx3.json: SHA-256 {actual} does not match the "
            f"configured {_DIGEST}",
            "fragment-digest-invalid",
        )
    ]


def test_fragment_list_sha256_configured_but_file_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """sha256 configured but the file doesn't exist -> SHA256=unknown, the
    missing-file WARNING fires, not the mismatch one."""
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "gone.spdx3.json", '
        f'sha256 = "{_DIGEST}" }}]\n',
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    with caplog.at_level("WARNING"):
        result = __main__.main()
    assert result == 0
    out = capsys.readouterr().out
    assert "SHA256=unknown" in out
    assert "EXISTS=false" in out
    assert not any("does not match" in r.message for r in caplog.records)
    assert [r.message for r in caplog.records] == [
        "FILE=gone.spdx3.json: SBOM fragment not found; not merged"
    ]


def test_fragment_list_required_missing_exits_1(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "gone.spdx3.json", '
        "required = true }]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    expected_warning = REQUIRED_FRAGMENT_LINE.render({"file": "gone.spdx3.json"})
    with caplog.at_level("WARNING"):
        result = __main__.main()
    assert result == 1
    out = capsys.readouterr().out
    assert "EXISTS=false" in out
    assert any(r.message == expected_warning for r in caplog.records)


def test_fragment_list_optional_missing_exits_0(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _write_pyproject(
        tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["gone.spdx3.json"]\n'
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    expected_warning = FRAGMENT_LINE.render({"file": "gone.spdx3.json"})
    with caplog.at_level("WARNING"):
        result = __main__.main()
    assert result == 0
    assert [
        getattr(r, "pitloom_code", None)
        for r in caplog.records
        if r.message == expected_warning
    ] == ["input-not-found/fragment"]


def test_fragment_list_unparseable_file(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    frag_path = tmp_path / "broken.spdx3.json"
    frag_path.write_text("not valid json{{{")
    _write_pyproject(
        tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["broken.spdx3.json"]\n'
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    with caplog.at_level("WARNING"):
        result = __main__.main()
    assert result == 0
    assert "ELEMENTS=-" in capsys.readouterr().out
    assert [
        (
            r.message.startswith("FILE=broken.spdx3.json: SBOM fragment is not valid"),
            r.message.endswith("); not merged"),
            getattr(r, "pitloom_code", None),
        )
        for r in caplog.records
    ] == [(True, True, "fragment-invalid")]


def test_fragment_list_unparseable_file_with_sha256_still_hashes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A fragment with invalid JSON but a configured sha256 must still
    report SHA256=match/mismatch (the file's bytes are still readable and
    hashable), not SHA256=unknown -- SHA-256 verification is independent
    of JSON validity."""
    content = b"not valid json{{{"
    (tmp_path / "broken.spdx3.json").write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "broken.spdx3.json", '
        f'sha256 = "{digest}" }}]\n',
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    out = capsys.readouterr().out
    assert "SHA256=match" in out
    assert "SHA256=unknown" not in out


def test_fragment_list_required_unparseable_exits_1(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A required=True fragment that exists but fails to parse must also
    exit non-zero -- the same condition that makes a real merge raise
    FragmentMergeError, not just the missing-file case."""
    frag_path = tmp_path / "broken-required.spdx3.json"
    frag_path.write_text("not valid json{{{")
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "broken-required.spdx3.json", '
        "required = true }]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 1
    assert "ELEMENTS=-" in capsys.readouterr().out


def test_fragment_list_required_invalid_spdx3_exits_1(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A required=True fragment that's syntactically valid JSON but not a
    valid SPDX3 JSON-LD document must also exit non-zero -- matches
    merge_fragments() actually rejecting it via
    spdx3.JSONLDDeserializer(), not just a bare JSON-syntax check."""
    (tmp_path / "not-spdx3.spdx3.json").write_text('{"foo": "bar"}')
    _write_pyproject(
        tmp_path,
        '\n[tool.pitloom.fragment]\nfiles = [{ path = "not-spdx3.spdx3.json", '
        "required = true }]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 1
    assert "ELEMENTS=0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("error", "exists"),
    [
        (FileNotFoundError(errno.ENOENT, "No such file or directory"), "false"),
        (PermissionError(errno.EACCES, "Permission denied"), "true"),
    ],
    ids=["missing", "denied"],
)
def test_report_fragment_stat_failure(
    error: OSError,
    exists: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A stat() failure degrades to one line, not a crash: a real ENOENT (a
    file removed after listing) is EXISTS=false; any other errno is a
    present but inaccessible file, EXISTS=true, the read attempt explains."""

    def _raise_os_error(self: Path) -> os.stat_result:
        raise error

    monkeypatch.setattr(Path, "stat", _raise_os_error)
    frag = FragmentConfig(path="f.spdx3.json")
    assert _report_fragment(tmp_path, frag, _unread_document_id) is False
    out = capsys.readouterr().out
    assert f"EXISTS={exists}" in out
    assert "MODIFIED=-" in out


def test_fragment_list_describes_empty_string_distinct_from_unset(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An explicitly-configured describes = "" must print differently from a
    fragment with no describes key at all -- both aren't the placeholder '-'."""
    _write_pyproject(
        tmp_path,
        "\n[tool.pitloom.fragment]\nfiles = ["
        '{ path = "a.spdx3.json", describes = "" }, '
        '"b.spdx3.json",'
        "]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    __main__.main()
    lines = capsys.readouterr().out.splitlines()
    assert "PATH=a.spdx3.json DESCRIBES= " in lines[0]
    assert "PATH=b.spdx3.json DESCRIBES=-" in lines[1]


def test_fragment_read_status_os_error_on_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A fragment that exists but can't be read (e.g. a permission error
    hit after the is_file() check) is a distinct failure mode from a bad
    parse -- covers _fragment_read_status's OSError branch."""
    frag_path = tmp_path / "unreadable.spdx3.json"
    frag_path.write_text('{"@graph": []}')

    denied = mock.Mock(side_effect=OSError("permission denied"))
    monkeypatch.setattr(_fragments_read, "open_regular_file", denied)

    with caplog.at_level("WARNING"):
        raw, read_ok, elements, _ = _fragment_read_status(
            frag_path, "unreadable.spdx3.json", required=True
        )

    assert raw is None
    assert read_ok is False
    assert elements is None
    assert [
        (
            r.message.startswith(
                "FILE=unreadable.spdx3.json: SBOM fragment could not be read ("
            ),
            r.message.endswith("); required, so the merge will fail"),
            getattr(r, "pitloom_code", None),
        )
        for r in caplog.records
    ] == [(True, True, "fragment-unreadable")]


def test_fragment_read_status_preserves_raw_bytes_on_json_parse_failure(
    tmp_path: Path,
) -> None:
    """A fragment that's fully readable but not valid JSON must still
    return its raw bytes -- SHA-256 verification is independent of JSON
    validity, matching _fragment_sha256_status's own documented contract."""
    frag_path = tmp_path / "broken.spdx3.json"
    content = b"not valid json{{{"
    frag_path.write_bytes(content)

    raw, read_ok, elements, _ = _fragment_read_status(
        frag_path, frag_path.name, required=False
    )

    assert raw == content
    assert read_ok is False
    assert elements is None


def test_fragment_read_status_tolerates_utf8_bom(tmp_path: Path) -> None:
    """A fragment with a leading UTF-8 BOM must parse successfully, matching
    the real merge path (json.load() on a binary handle, which auto-strips
    a BOM) -- json.loads(raw.decode("utf-8")) would instead raise
    "Unexpected UTF-8 BOM", a false-negative for a fragment a real build
    would merge fine."""
    frag_path = tmp_path / "bom.spdx3.json"
    frag_path.write_bytes(b"\xef\xbb\xbf" + b'{"@graph": []}')

    raw, read_ok, elements, _ = _fragment_read_status(
        frag_path, frag_path.name, required=False
    )

    assert raw is not None
    assert elements == 0
    assert read_ok is True


def test_fragment_read_status_non_list_graph_does_not_crash(tmp_path: Path) -> None:
    """A fragment whose '@graph' value is valid JSON but not a list (e.g.
    an int) must not crash with an uncaught TypeError from len() -- it's a
    malformed-but-parseable document, degrading like every other
    not-really-usable fragment shape, not aborting the whole command."""
    frag_path = tmp_path / "bad-graph.spdx3.json"
    frag_path.write_text('{"@graph": 5}')

    raw, _read_ok, elements, _ = _fragment_read_status(
        frag_path, frag_path.name, required=False
    )

    assert raw is not None
    assert elements is None


def test_fragment_list_valid_json_no_graph_key(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Valid JSON with no @graph key is a real 0-element count, not an
    unparseable-file case."""
    (tmp_path / "empty.spdx3.json").write_text('{"foo": "bar"}')
    _write_pyproject(
        tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["empty.spdx3.json"]\n'
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    assert "ELEMENTS=0" in capsys.readouterr().out


def test_fragment_list_project_dir_no_pyproject(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 1
    assert "ERROR: loom fragment list:" in capsys.readouterr().err


def test_fragment_list_two_fragments_both_reported(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One missing (non-required) and one with a good sha256 -- both
    problems are reported in the same run's output, loop doesn't
    short-circuit."""
    content = '{"@graph": [{"x": 1}]}'
    (tmp_path / "good.spdx3.json").write_text(content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    _write_pyproject(
        tmp_path,
        "\n[tool.pitloom.fragment]\nfiles = [\n"
        '  "missing.spdx3.json",\n'
        f'  {{ path = "good.spdx3.json", sha256 = "{digest}" }},\n'
        "]\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    out = capsys.readouterr().out
    assert "PATH=missing.spdx3.json" in out
    assert "EXISTS=false" in out
    assert "PATH=good.spdx3.json" in out
    assert "SHA256=match" in out


def test_fragment_list_modified_field_pinned(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """MODIFIED reflects the fragment file's actual mtime, pinned via
    os.utime for a deterministic assertion."""
    frag_path = tmp_path / "a.spdx3.json"
    frag_path.write_text('{"@graph": []}')
    fixed_ts = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc).timestamp()
    os.utime(frag_path, (fixed_ts, fixed_ts))
    _write_pyproject(tmp_path, '\n[tool.pitloom.fragment]\nfiles = ["a.spdx3.json"]\n')
    monkeypatch.setattr(
        "sys.argv", ["loom", "fragment", "list", "--project-dir", str(tmp_path)]
    )
    result = __main__.main()
    assert result == 0
    assert "MODIFIED=2026-01-01T12:00:00+00:00" in capsys.readouterr().out
