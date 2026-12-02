# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.embed: core embed_sbom_in_wheel / embed_wheel_sbom API,
plus the first batch of CLI (embed-wheel / wheel --embed) tests.

See also: test_embed_internals.py, test_embed_cli.py -- the siblings
covering internal helpers and the CLI surface.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest
from installer.sources import WheelFile

from pitloom import __main__
from pitloom._embed_wheel_checks import validate_sbom_filename
from pitloom.embed import embed_sbom_in_wheel, embed_wheel_sbom
from pitloom.messages import code_of
from tests._spdx3_validate import assert_spdx3_valid
from tests.kv_helpers import records

from .conftest import _SAMPLE_SPDX3_JSON, _make_dummy_wheel


def test_embed_sbom_in_wheel_minimal(tmp_path: Path) -> None:
    """Test embedding an SBOM into a minimal wheel."""
    wheel_path = _make_dummy_wheel(tmp_path, "demo_pkg", "1.0.0")

    res_path, arcname, _, _ = embed_sbom_in_wheel(wheel_path, _SAMPLE_SPDX3_JSON)
    assert res_path == wheel_path
    assert arcname == "demo_pkg-1.0.0.dist-info/sboms/demo_pkg-1.0.0.spdx3.json"

    with zipfile.ZipFile(wheel_path, "r") as zf:
        assert arcname in zf.namelist()
        raw = zf.read(arcname).decode("utf-8")
        assert raw == _SAMPLE_SPDX3_JSON

    # 1. Authoritative PyPA installer RECORD validation
    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()

    # 2. check-wheel-contents validation
    result = subprocess.run(
        [sys.executable, "-m", "check_wheel_contents", str(wheel_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"check-wheel-contents failed: {result.stderr}"

    # 3. pip install --dry-run validation
    with tempfile.TemporaryDirectory() as td:
        pip_res = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--dry-run",
                "--target",
                td,
                "--no-deps",
                str(wheel_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert pip_res.returncode == 0, f"pip install failed: {pip_res.stderr}"


def test_embed_sbom_in_wheel_custom_filename(tmp_path: Path) -> None:
    """Test embedding with custom sbom_filename."""
    wheel_path = _make_dummy_wheel(tmp_path, "my_app", "2.1.0")

    _, arcname, _, _ = embed_sbom_in_wheel(
        wheel_path,
        _SAMPLE_SPDX3_JSON,
        sbom_filename="custom_sbom.spdx3.json",
    )
    assert arcname == "my_app-2.1.0.dist-info/sboms/custom_sbom.spdx3.json"

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_embed_sbom_in_wheel_idempotency(tmp_path: Path) -> None:
    """Test re-embedding updates RECORD cleanly without duplicate entries."""
    wheel_path = _make_dummy_wheel(tmp_path, "demo_pkg", "1.0.0")

    embed_sbom_in_wheel(wheel_path, _SAMPLE_SPDX3_JSON)
    updated_sbom = _SAMPLE_SPDX3_JSON.replace("demo_pkg", "demo_pkg_v2")
    embed_sbom_in_wheel(wheel_path, updated_sbom)

    with zipfile.ZipFile(wheel_path, "r") as zf:
        sbom_entries = [n for n in zf.namelist() if "/sboms/" in n]
        assert len(sbom_entries) == 1
        assert zf.read(sbom_entries[0]).decode("utf-8") == updated_sbom

        record_text = zf.read("demo_pkg-1.0.0.dist-info/RECORD").decode("utf-8")
        sbom_record_lines = [
            line for line in record_text.splitlines() if "/sboms/" in line
        ]
        assert len(sbom_record_lines) == 1

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_embed_sbom_source_date_epoch_reproducibility(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test SOURCE_DATE_EPOCH reproducibility produces byte-identical wheels."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")

    wheel_1 = _make_dummy_wheel(tmp_path / "w1", "repro", "1.0.0")
    wheel_2 = _make_dummy_wheel(tmp_path / "w2", "repro", "1.0.0")

    embed_sbom_in_wheel(wheel_1, _SAMPLE_SPDX3_JSON)
    embed_sbom_in_wheel(wheel_2, _SAMPLE_SPDX3_JSON)

    assert wheel_1.read_bytes() == wheel_2.read_bytes()


def test_embed_sbom_missing_dist_info_raises(tmp_path: Path) -> None:
    """Test ValueError raised if no .dist-info directory is found."""
    bad_wheel = tmp_path / "bad-1.0.0-py3-none-any.whl"
    with zipfile.ZipFile(bad_wheel, "w") as zf:
        zf.writestr("pkg/__init__.py", b"")

    with pytest.raises(ValueError, match="no top-level .dist-info"):
        embed_sbom_in_wheel(bad_wheel, _SAMPLE_SPDX3_JSON)


def test_embed_wheel_sbom_with_pregenerated_sbom(tmp_path: Path) -> None:
    """Test embed_wheel_sbom with a pre-generated SBOM path."""
    wheel_path = _make_dummy_wheel(tmp_path, "demo_pkg", "1.0.0")
    sbom_file = tmp_path / "custom.spdx3.json"
    sbom_file.write_text(_SAMPLE_SPDX3_JSON, encoding="utf-8")
    out_file = tmp_path / "extracted_sbom.json"

    res_path, arcname, sbom_json, _, _ = embed_wheel_sbom(
        wheel_path,
        sbom_path=sbom_file,
        output_path=out_file,
    )
    assert res_path == wheel_path
    assert arcname.endswith(".dist-info/sboms/demo_pkg-1.0.0.spdx3.json")
    assert sbom_json == _SAMPLE_SPDX3_JSON
    assert out_file.read_text(encoding="utf-8") == _SAMPLE_SPDX3_JSON

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_embed_wheel_sbom_missing_metadata_name_does_not_false_mismatch(
    tmp_path: Path,
) -> None:
    """A wheel whose METADATA has no Name: header must not be compared
    against the SBOM using the "unknown" sentinel `ProjectMetadata.name`
    otherwise defaults to -- that would either report a bogus mismatch
    or silently "match" any SBOM literally named "unknown". The
    cross-check must treat a missing header as "can't compare" (WARNING,
    non-fatal), same as verify-wheel's own path, not as a false mismatch
    against a placeholder value."""
    wheel_path = tmp_path / "noname-1.0.0-py3-none-any.whl"
    dist_info = "noname-1.0.0.dist-info"
    with zipfile.ZipFile(wheel_path, "w") as zf:
        # No "Name:" header at all -- read_wheel()'s ProjectMetadata.name
        # would otherwise stay at its "unknown" sentinel default.
        zf.writestr(f"{dist_info}/METADATA", "Metadata-Version: 2.1\nVersion: 1.0.0\n")
        zf.writestr(
            f"{dist_info}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\n"
            "Tag: py3-none-any\n",
        )
        zf.writestr(f"{dist_info}/RECORD", "")

    sbom_file = tmp_path / "sbom.spdx3.json"
    sbom_file.write_text(_SAMPLE_SPDX3_JSON, encoding="utf-8")  # subject: demo_pkg

    # Must not raise -- a missing wheel-side name is "can't compare", not
    # a mismatch against the SBOM's real "demo_pkg" name.
    embed_wheel_sbom(wheel_path, sbom_path=sbom_file)

    with zipfile.ZipFile(wheel_path) as zf:
        assert any(n.endswith(".spdx3.json") and "/sboms/" in n for n in zf.namelist())


def test_embed_wheel_sbom_with_project_fixture(tmp_path: Path) -> None:
    """Test embed_wheel_sbom using a project fixture directory."""
    fixture_dir = (
        Path(__file__).parent.parent
        / "fixtures"
        / "projects"
        / "sampleproject-hatchling"
    )
    if not fixture_dir.exists():
        pytest.skip("sampleproject-hatchling fixture not found")

    wheel_path = _make_dummy_wheel(tmp_path, "sampleproject_hatchling", "0.1.0")

    res_path, arcname, sbom_json, _, _ = embed_wheel_sbom(
        wheel_path,
        project_dir=fixture_dir,
    )
    assert res_path == wheel_path
    assert arcname.endswith(".dist-info/sboms/sbom.spdx3.json")

    sbom_data = json.loads(sbom_json)
    assert "@context" in sbom_data
    assert "@graph" in sbom_data

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()

    # 4. spdx3-validate validation
    sbom_file = tmp_path / "fixture_sbom.spdx3.json"
    sbom_file.write_text(sbom_json, encoding="utf-8")
    assert_spdx3_valid(sbom_file)


def test_embed_wheel_sbom_ignores_conflicting_in_tree_egg_info(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """End to end through the real ``embed_wheel_sbom()`` entry point: the
    installed-metadata source's ``include_installed_metadata=False`` gate on
    embed-wheel's call sites (``_embed_generate.py``'s
    ``_generate_embed_sbom_json``, ``cli/commands/_embed_wheel_batch.py``'s
    ``resolve_project_dir_and_config``) holds; a bare ``read_project()`` unit
    test would miss a call site that drops the kwarg.

    ``embed_wheel_sbom()`` already sources its SBOM's project metadata
    from the *wheel's own* embedded ``.dist-info/METADATA`` (via
    ``extract/wheel.py``'s ``read_wheel()``), never from
    ``read_project()`` -- so the assertion that actually matters here is
    that the conflicting in-tree ``.egg-info`` produces zero observable
    effect at all: no ``WARNING:`` on stderr/logs, and byte-identical
    SBOM output whether or not it's present.
    """
    fixture = (
        Path(__file__).parent.parent
        / "fixtures"
        / "projects"
        / "installed-metadata-conflict"
    )
    project_with_conflict = tmp_path / "with_conflict"
    shutil.copytree(fixture, project_with_conflict)
    project_without_conflict = tmp_path / "without_conflict"
    shutil.copytree(
        fixture,
        project_without_conflict,
        ignore=shutil.ignore_patterns("*.egg-info"),
    )
    assert list(project_with_conflict.glob("*.egg-info"))
    assert not list(project_without_conflict.glob("*.egg-info"))

    wheel_with = _make_dummy_wheel(
        tmp_path / "wheel_with", "sampleproject_installed_conflict", "1.0.0"
    )
    wheel_without = _make_dummy_wheel(
        tmp_path / "wheel_without", "sampleproject_installed_conflict", "1.0.0"
    )

    # Pin the SBOM's `created` timestamp so the two runs are byte-for-byte
    # comparable regardless of wall-clock skew between them (see
    # test_embed_sbom_source_date_epoch_reproducibility above).
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")

    with caplog.at_level(logging.WARNING):
        _, _, sbom_with_conflict, _, _ = embed_wheel_sbom(
            wheel_with, project_dir=project_with_conflict
        )
    assert "disagrees on" not in caplog.text
    assert "egg-info" not in caplog.text

    _, _, sbom_without_conflict, _, _ = embed_wheel_sbom(
        wheel_without, project_dir=project_without_conflict
    )

    assert json.loads(sbom_with_conflict) == json.loads(sbom_without_conflict)


def test_cli_embed_wheel_single(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    wheel_path = _make_dummy_wheel(tmp_path, "clipkg", "1.0.0")
    monkeypatch.setattr(sys, "argv", ["loom", "embed-wheel", str(wheel_path)])
    assert __main__.main() == 0

    captured = capsys.readouterr()
    assert records(captured.out, "SBOM")
    assert "clipkg-1.0.0-py3-none-any.whl" in captured.out

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_cli_embed_wheel_glob(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    dist_dir = tmp_path / "dist"
    w1 = _make_dummy_wheel(dist_dir, "multi_a", "1.0.0")
    w2 = _make_dummy_wheel(dist_dir, "multi_b", "1.0.0")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["loom", "embed-wheel", "dist/*.whl"])
    assert __main__.main() == 0

    captured = capsys.readouterr()
    assert "multi_a-1.0.0-py3-none-any.whl" in captured.out
    assert "multi_b-1.0.0-py3-none-any.whl" in captured.out

    with WheelFile.open(w1) as wf:
        wf.validate_record()
    with WheelFile.open(w2) as wf:
        wf.validate_record()


def test_cli_wheel_embed_flag(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Test `loom wheel <wheel> --embed` CLI command."""
    wheel_path = _make_dummy_wheel(tmp_path, "flagpkg", "1.0.0")
    monkeypatch.setattr(sys, "argv", ["loom", "wheel", str(wheel_path), "--embed"])
    assert __main__.main() == 0

    captured = capsys.readouterr()
    assert records(captured.out, "SBOM")

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_validate_sbom_filename_edge_cases() -> None:
    """Test validate_sbom_filename rejects null bytes, traversal, and whitespace."""
    for bad in ("", "   ", "\x00", "a/b", "a\\b", "..", ".", "C:x", "a:b"):
        with pytest.raises(ValueError, match="sbom_filename: must be a file name"):
            validate_sbom_filename(bad)


def test_embed_wheel_sbom_basename_with_extension_normalized(tmp_path: Path) -> None:
    """Test custom basename already ending with .spdx3.json avoids double extension."""
    wheel_path = _make_dummy_wheel(tmp_path, "extpkg", "1.0.0")
    _, arcname, _, _, _ = embed_wheel_sbom(
        wheel_path,
        sbom_basename="custom.spdx3.json",
    )
    assert arcname.endswith(".dist-info/sboms/custom.spdx3.json")
    assert not arcname.endswith(".spdx3.json.spdx3.json")

    with WheelFile.open(wheel_path) as wf:
        wf.validate_record()


def test_embed_sbom_empty_content_raises(tmp_path: Path) -> None:
    """Test embed_sbom_in_wheel raises ValueError on empty or whitespace SBOM."""
    wheel_path = _make_dummy_wheel(tmp_path, "empty_sbom", "1.0.0")
    for content, got in (
        ("", "a string ''"),
        ("   \n\t  ", "a string '   \\n\\t  '"),
        (b"  ", "a value of type bytes"),
    ):
        with pytest.raises(ValueError) as caught:
            embed_sbom_in_wheel(wheel_path, content)
        assert str(caught.value) == (
            f"sbom_content: must be an SBOM, not empty or white space only, got {got}"
        )
        assert code_of(caught.value) == "option-invalid"


def test_embed_sbom_preserves_file_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test embed_sbom_in_wheel preserves original filesystem permissions.

    Windows: NTFS has no POSIX group/other granularity -- os.chmod() only
    toggles the single read-only attribute, so mode 0o644 (owner-writable)
    round-trips as 0o666 (world-writable) rather than bit-for-bit. Worse,
    a fresh 0o644 target is writable by default anyway (the replacement
    file embed_sbom_in_wheel() builds via tempfile.NamedTemporaryFile is
    already writable before any chmod runs), so a stat()-based assertion
    would pass even if the restore call in
    src/pitloom/_embed_wheel.py's os.chmod(wheel_obj, orig_mode) were
    deleted entirely. No black-box (stat-based) check can distinguish
    "restored" from "never touched" on this platform, so spy on the
    os.chmod call's own arguments instead -- a deliberate mechanism-level
    check forced by the platform, not a preference for testing internals.
    """
    wheel_path = _make_dummy_wheel(tmp_path, "perm_pkg", "1.0.0")
    target_mode = stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH  # 0o644
    os.chmod(wheel_path, target_mode)

    expected_orig_mode = wheel_path.resolve().stat().st_mode
    chmod_spy = Mock(wraps=os.chmod)
    monkeypatch.setattr("pitloom._embed_wheel.os.chmod", chmod_spy)

    embed_sbom_in_wheel(wheel_path, _SAMPLE_SPDX3_JSON)
    chmod_spy.assert_called_once_with(wheel_path.resolve(), expected_orig_mode)
    if sys.platform != "win32":
        assert stat.S_IMODE(wheel_path.stat().st_mode) == target_mode


def test_embed_after_2107_clamps_the_zip_date_and_warns(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """SOURCE_DATE_EPOCH after 2107 is no crash: the entries are dated
    2107-12-31 23:59:58 and one coded WARNING says so."""
    wheel_path = _make_dummy_wheel(tmp_path, "demo_pkg", "1.0.0")
    # 2999-12-31: past 2107, yet within the range Windows' date functions take.
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "32503679999")
    with caplog.at_level("WARNING"):
        _, arcname, _, floored = embed_sbom_in_wheel(wheel_path, _SAMPLE_SPDX3_JSON)
    assert floored is False
    with zipfile.ZipFile(wheel_path) as zf:
        assert zf.getinfo(arcname).date_time == (2107, 12, 31, 23, 59, 58)
    warnings = [r for r in caplog.records if r.levelname == "WARNING"]
    assert [getattr(r, "pitloom_code", None) for r in warnings] == [
        "datetime-not-recordable"
    ]
    assert "2107-12-31" in warnings[0].getMessage()
