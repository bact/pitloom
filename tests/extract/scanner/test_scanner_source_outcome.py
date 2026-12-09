# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which format-only entries record a source outcome: a gated format
(``reader-not-run``) and a file over the cap the run record's setting
``model_extract_size`` sets (``over-model-extract-size``); a cap of a
reader's own, the scan budget and a failed read record none (left to the
model readers' step).

See also: tests/assemble/test_model_source_outcome.py (the SBOM),
tests/extract/scanner/test_scanner_wheel_gate_formats.py (the gate).
"""

from __future__ import annotations

import logging
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import SourceOutcome, SourceRef, outcome_string
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract import _wheel_container, scanner
from pitloom.extract._model_named import read_model_file
from pitloom.extract._wheel_container import WheelContainer, say_container
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.ai_model.limits import ModelOverCap, ScanBudgetExceeded
from pitloom.extract.scanner_project import path_inside
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import Cap
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = pytest.mark.platform  # wheels and model files on disk

_GGUF = Path(__file__).parents[2] / "fixtures" / "aimodels" / "gguf"


_WHEEL = "demo-1.0.0-py3-none-any.whl"
_MEMBER = "demo/sub/stories260K.gguf"
_TAGS = ("py3-none-any",)


def _refused(
    label: str, reason: str, container: str | None = _WHEEL, note: str | None = None
) -> list[SourceOutcome]:
    source = SourceRef(label=label, kind="artifact-content", container=container)
    return [SourceOutcome(source=source, outcome="refused", reason=reason, note=note)]


def _scan(wheel: Path, *, trust: bool, max_bytes: int = 1 << 20) -> AiModelMetadata:
    models = scan_wheel_for_ai_models(
        wheel,
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=max_bytes,
        trust=trust,
    )
    assert len(models) == 1
    return models[0]


def _gguf_wheel(folder: Path) -> Path:
    data = (_GGUF / "stories260K.gguf").read_bytes()
    return write_model_wheel(folder, {_MEMBER: data}, tags=_TAGS)


def test_a_gated_model_records_its_reader_not_run(tmp_path: Path) -> None:
    """The source is the file's path in the wheel, the wheel its container
    by its file name (never a local path)."""
    model = _scan(_gguf_wheel(tmp_path), trust=False)
    assert model.source_outcome == _refused(_MEMBER, "reader-not-run")
    assert model.format_info.file_path_relative == _MEMBER


def test_two_files_of_one_name_are_told_apart(tmp_path: Path) -> None:
    data = (_GGUF / "stories260K.gguf").read_bytes()
    members = {"demo/a/m.gguf": data, "demo/b/m.gguf": data}
    wheel = write_model_wheel(tmp_path, members, tags=_TAGS)
    models = scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
    )
    found = [outcome_string(m.source_outcome[0]) for m in models]
    assert found == [
        f"Source: demo/{part}/m.gguf | Kind: artifact-content | Container: "
        f"{_WHEEL} | Outcome: refused | Reason: reader-not-run"
        for part in ("a", "b")
    ]


@pytest.mark.parametrize(
    ("given", "said"),
    [(None, False), ("pub-2.0-py3-none-any.whl", True), ("x.whl", True)],
    ids=["canonical", "downloaded-as", "renamed"],
)
def test_the_wheel_is_named_by_its_metadata(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, given: str | None, said: bool
) -> None:
    """The container is the file name the wheel's METADATA and WHEEL give,
    whatever name the file is given (a download's, a rename); one ``INFO:``
    says so when they differ, none when they agree."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(tmp_path / "w", {_MEMBER: data}, tags=_TAGS)
    if given == "x.whl":
        wheel = wheel.rename(wheel.with_name(given))
    caplog.set_level(logging.INFO)
    models = scan_wheel_for_ai_models(
        wheel,
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=1 << 20,
        downloaded_as=None if given == "x.whl" else given,
    )
    assert [m.source_outcome for m in models] == [_refused(_MEMBER, "reader-not-run")]
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "wheel-name-conflict"
    ]
    assert len(lines) == int(said)
    if said:
        assert lines[0] == (
            f"ARCHIVE='{given}': not the file name its metadata gives; a "
            f"model's records name the wheel {_WHEEL}"
        )


def test_a_wheel_whose_metadata_names_no_file_is_the_kind_word(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """No ``WHEEL`` member: the container is ``wheel``, and nothing is said
    of the name (the wheel's reader speaks of its metadata)."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(tmp_path, {_MEMBER: data})
    caplog.set_level(logging.INFO)
    model = _scan(wheel, trust=False)
    assert model.source_outcome == _refused(_MEMBER, "reader-not-run", "wheel")
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert "wheel-name-conflict" not in codes


def test_a_read_models_claims_name_the_wheel_too(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A model read whole has no source outcome; its claims name the wheel
    as their ``Container``, so the name is said all the same, once."""
    wheel = write_model_wheel(
        tmp_path / "w", {"demo/m.safetensors": safetensors_bytes()}, tags=_TAGS
    )
    renamed = wheel.rename(wheel.with_name("x.whl"))
    caplog.set_level(logging.INFO)
    model = _scan(renamed, trust=False)
    assert model.source_outcome == []
    assert model.format_info.container == _WHEEL
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert codes.count("wheel-name-conflict") == 1


def test_a_wheel_whose_models_name_nothing_says_nothing() -> None:
    """No model with a source outcome or a provenance entry: no record
    names the wheel, and nothing is said of its name."""
    bare = AiModelMetadata(name="m")
    assert not bare.resolve_name()[1]
    with mock.patch.object(_wheel_container, "_say_name", autospec=True) as said:
        say_container([bare], "x.whl", WheelContainer(_WHEEL))
    said.assert_not_called()


def test_a_model_over_the_extract_cap_records_the_setting(tmp_path: Path) -> None:
    model = _scan(_gguf_wheel(tmp_path), trust=True, max_bytes=1)
    reason = "over-model-extract-size"
    assert model.source_outcome == _refused(_MEMBER, reason)


def test_the_gate_comes_before_the_extract_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A gated file over the cap is never copied out: its one outcome is
    ``reader-not-run``, and no ``[over-cap/model-extract-size]`` line is
    said, so the variant on stderr still means its reason in the SBOM."""
    caplog.set_level(logging.DEBUG)
    model = _scan(_gguf_wheel(tmp_path), trust=False, max_bytes=1)
    assert model.source_outcome == _refused(_MEMBER, "reader-not-run")
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert "over-cap/model-extract-size" not in codes
    assert not [r for r in caplog.records if "extract-bytes cap" in r.getMessage()]


def test_a_model_read_records_none(tmp_path: Path) -> None:
    wheel = write_model_wheel(tmp_path, {"demo/m.safetensors": safetensors_bytes()})
    assert _scan(wheel, trust=False).source_outcome == []


@pytest.mark.parametrize(
    "error",
    [
        ModelOverCap(Cap(10, "byte", "Safetensors-header")),
        ScanBudgetExceeded(),
        ValueError("broken"),
    ],
    ids=["reader-cap", "budget", "failed"],
)
def test_another_stub_records_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """A cap no setting of the run record sets (a reader's own), the budget
    and a failed read leave the format-only entry without an outcome: no
    reason of theirs is written yet."""
    reader = mock.create_autospec(read_ai_model, side_effect=error)
    monkeypatch.setattr(scanner, "read_ai_model", reader)
    wheel = write_model_wheel(tmp_path, {"demo/m.safetensors": safetensors_bytes()})
    model = _scan(wheel, trust=True)
    reader.assert_called_once()
    assert model.source_outcome == []


def test_the_model_route_records_it_in_a_clone_only(tmp_path: Path) -> None:
    """``loom model`` on a Git URL's file (a remote clone, its readers
    gated) records the outcome, labelled by the file's path in the
    repository, the repository's URL its container (no user information,
    no secret parameter's value); the same file read locally does not. A
    clone of no known root, or one that does not hold the file, gives the
    file's name; one of no known URL, no container."""
    path = tmp_path / "repo" / "models" / "stories260K.gguf"
    path.parent.mkdir(parents=True)
    path.write_bytes((_GGUF / "stories260K.gguf").read_bytes())
    reason = "reader-not-run"
    url = "https://u:pw@git.example.org/o/r?token=abc&x=1"
    with reading_remote_clone(str(tmp_path / "repo"), url=url):
        gated = read_model_file(path)
    container = "https://git.example.org/o/r?token&x=1"
    expected = _refused("models/stories260K.gguf", reason, container)
    assert gated.source_outcome == expected
    for root in (None, str(tmp_path / "other")):
        with reading_remote_clone(root):
            named = read_model_file(path)
        assert named.source_outcome == _refused("stories260K.gguf", reason, None)
    assert read_model_file(path).source_outcome == []


@pytest.mark.parametrize(
    ("root", "path", "expected"),
    [
        (PureWindowsPath("C:\\r"), PureWindowsPath("C:\\r\\m\\a.gguf"), "m/a.gguf"),
        (PurePosixPath("/r"), PurePosixPath("/r/m/a.gguf"), "m/a.gguf"),
        (PureWindowsPath("C:\\r"), PureWindowsPath("D:\\r\\a.gguf"), None),
    ],
    ids=["windows", "posix", "other-drive"],
)
def test_a_path_in_a_repository_has_forward_slashes(
    root: PurePath, path: PurePath, expected: str | None
) -> None:
    assert path_inside(root, path) == expected


def test_a_wheel_named_in_another_tag_order_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Published tags in auditwheel's order are the name the metadata
    gives, compared as a set: no ``INFO:``; the container keeps the sorted
    canonical order."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    tags = ("py3-none-manylinux_2_17_x86_64", "py3-none-manylinux2014_x86_64")
    wheel = write_model_wheel(tmp_path / "w", {_MEMBER: data}, tags=tags)
    published = wheel.rename(
        wheel.with_name(
            "demo-1.0.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
        )
    )
    caplog.set_level(logging.INFO)
    model = _scan(published, trust=False)
    canonical = "demo-1.0.0-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl"
    assert model.source_outcome == _refused(_MEMBER, "reader-not-run", canonical)
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert "wheel-name-conflict" not in codes


def _lower_cap(monkeypatch: pytest.MonkeyPatch, limit: int) -> None:
    cap = Cap(limit, "character", "wheel-name", subject="WHEEL")
    monkeypatch.setattr(_wheel_container, "_NAME_CAP", cap)


def _said(caplog: pytest.LogCaptureFixture, code: str) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, None) == code
    ]


@pytest.mark.parametrize(("extra", "capped"), [(0, False), (1, True)])
def test_a_container_longer_than_its_cap_is_the_kind_word(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    extra: int,
    capped: bool,
) -> None:
    """A canonical name of the cap's length is written; one character more
    is not: the container is ``wheel``, the record's ``Note`` names the
    limit reached, one ``over-cap`` line names the canonical name."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    wheel = write_model_wheel(tmp_path / "w", {_MEMBER: data}, tags=_TAGS)
    limit = len(_WHEEL) - extra
    _lower_cap(monkeypatch, limit)
    caplog.set_level(logging.INFO)
    model = _scan(wheel, trust=False)
    if capped:
        note = f"wheel name, limit {limit} characters"
        expected = _refused(_MEMBER, "reader-not-run", "wheel", note)
        assert outcome_string(model.source_outcome[0]).endswith(f" | Note: {note}")
    else:
        expected = _refused(_MEMBER, "reader-not-run")
    assert model.source_outcome == expected
    lines = [
        f"WHEEL={_WHEEL}: larger than the {limit}-character wheel-name cap; "
        "a model's records name it wheel"
    ]
    assert _said(caplog, "over-cap") == lines[: int(capped)]


def test_a_long_name_with_no_outcome_is_said_for_the_claims(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wheel whose models were all read (no source outcome) names the
    wheel in its claims: its name over the cap is said, once, and the
    claims name the kind word."""
    members = {"demo/m.safetensors": safetensors_bytes()}
    wheel = write_model_wheel(tmp_path / "w", members, tags=_TAGS)
    _lower_cap(monkeypatch, len(_WHEEL) - 1)
    caplog.set_level(logging.INFO)
    model = _scan(wheel, trust=False)
    assert model.source_outcome == []
    assert model.format_info.container == "wheel"
    assert len(_said(caplog, "over-cap")) == 1


@pytest.mark.parametrize("capped", [False, True])
def test_two_refused_models_say_the_name_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    capped: bool,
) -> None:
    """Two models with a source outcome in a renamed wheel: one ``INFO:``
    for the name, or with the name over the cap one ``WARNING:`` and no
    ``INFO:``."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    members = {"demo/a/m.gguf": data, "demo/b/m.gguf": data}
    wheel = write_model_wheel(tmp_path / "w", members, tags=_TAGS)
    renamed = wheel.rename(wheel.with_name("x.whl"))
    if capped:
        _lower_cap(monkeypatch, len(_WHEEL) - 1)
    caplog.set_level(logging.INFO)
    models = _scan_all(renamed)
    assert [len(m.source_outcome) for m in models] == [1, 1]
    assert len(_said(caplog, "over-cap")) == int(capped)
    assert len(_said(caplog, "wheel-name-conflict")) == int(not capped)


def test_a_renamed_wheel_scans_the_same_members(tmp_path: Path) -> None:
    """The wheel's own ``.dist-info`` is found from the archive, not from
    the file name: a model-suffixed file in it is skipped under either
    name."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    members = {_MEMBER: data, "demo-1.0.0.dist-info/extra.gguf": data}
    wheel = write_model_wheel(tmp_path / "w", members, tags=_TAGS)
    named = [m.format_info.file_path_relative for m in _scan_all(wheel)]
    renamed = wheel.rename(wheel.with_name("x.whl"))
    assert [m.format_info.file_path_relative for m in _scan_all(renamed)] == named
    assert named == [_MEMBER]


def _scan_all(wheel: Path) -> list[AiModelMetadata]:
    return scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
    )


@pytest.mark.skipif(not CAN_SYMLINK, reason="no symlinks here")
def test_a_clone_root_named_through_a_link_finds_the_path(tmp_path: Path) -> None:
    """The root named through a link (``/tmp`` for ``/private/tmp``): the
    lexical compare fails, the resolved one gives the path in the
    repository."""
    real = tmp_path / "real"
    path = real / "models" / "stories260K.gguf"
    path.parent.mkdir(parents=True)
    path.write_bytes((_GGUF / "stories260K.gguf").read_bytes())
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    with reading_remote_clone(str(link)):
        gated = read_model_file(path)
    expected = _refused("models/stories260K.gguf", "reader-not-run", None)
    assert gated.source_outcome == expected


def test_a_name_far_over_the_cap_is_cut_in_its_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A canonical name of thousands of characters (many tags) is named cut
    in its ``over-cap`` line, so the line stays short; the record has the
    kind word and the limit."""
    data = (_GGUF / "stories260K.gguf").read_bytes()
    tags = tuple(f"py3-none-platform_{'x' * 40}_{n}" for n in range(100))
    wheel = write_model_wheel(tmp_path / "w", {_MEMBER: data}, tags=tags)
    caplog.set_level(logging.INFO)
    model = _scan(wheel, trust=False)
    note = "wheel name, limit 255 characters"
    assert model.source_outcome == _refused(_MEMBER, "reader-not-run", "wheel", note)
    (line,) = _said(caplog, "over-cap")
    assert len(".".join(tags)) > 5000
    assert len(line) < 700
    assert line.startswith("WHEEL=demo-1.0.0-py3-none-platform_")
    assert "...: larger than the 255-character wheel-name cap" in line
