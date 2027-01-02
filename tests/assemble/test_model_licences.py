# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence of a model beside the licence files of its folder: what is
declared, what is concluded, what is said, on every route.

See also: tests/extract/test_model_licence_files.py (which files are read) and
tests/assemble/test_model_card_licence.py (a card that differs).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import __main__
from pitloom.assemble import (
    _generators_git,
    generate,
    generate_git_sbom,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.assemble.spdx3 import _model_licences
from pitloom.assemble.spdx3._ai_package import package_provenance
from pitloom.assemble.spdx3._model_licences import model_licences
from pitloom.cli.commands import _remote
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.stated_licence import LicenceFilesRead, StatedLicence
from pitloom.extract.remote.git import GitCheckout
from tests._author_routes import hook_sbom, isolate
from tests._license_graph import license_targets
from tests._root_licence import APACHE_TEXT, LGPL3_TEXT, MIT_TEXT
from tests._spdx3_validate import assert_spdx3_valid
from tests._symlink import CAN_SYMLINK
from tests._wheel_models import safetensors_bytes, write_model_wheel
from tests.provenance_helpers import conclusion_rules, licence_claims

pytestmark = pytest.mark.platform  # files written and read

_OWN = b"Acme model terms.\n" + b"Acme lets you use the weights at Acme only. " * 15
_PYPROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "demo"
version = "1.0.0"
license = "Apache-2.0"

[tool.hatch.build.targets.wheel]
packages = ["demo"]
"""


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)


def _model(folder: Path, own: str | None, **files: bytes) -> Path:
    """The folder of a Safetensors file that states the licence *own*, with
    *files*, each a name whose ``_`` is a ``-``."""
    folder.mkdir(parents=True, exist_ok=True)
    stated = {} if own is None else {"modelspec.license": own}
    data = safetensors_bytes(metadata={"k": "v", **stated})
    (folder / "m.safetensors").write_bytes(data)
    for name, text in files.items():
        (folder / name.replace("_", "-")).write_bytes(text)
    return folder


class _Said(NamedTuple):
    """The licences of the one model of an SBOM, and the rule of the one
    concluded."""

    declared: list[str]
    concluded: list[str]
    rule: str | None


def _said(sbom: str) -> _Said:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    (model,) = [e["spdxId"] for e in graph if e["type"] == "ai_AIPackage"]
    own = [e for e in graph if e.get("from", model) == model]
    declared, concluded = (
        sorted(license_targets(own, (kind,)))
        for kind in ("hasDeclaredLicense", "hasConcludedLicense")
    )
    rules = conclusion_rules(licence_claims(graph, model))
    return _Said(declared, concluded, rules[0] if rules else None)


def _conflicts(sbom: str) -> list[dict[str, Any]]:
    said = [
        json.loads(e["statement"])
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "Annotation"
    ]
    return [s for s in said if s["kind"] == "conflict"]


_OWN_TEXT = _OWN.decode().strip()
_LLAMA = (
    b"LLAMA 3 COMMUNITY LICENSE AGREEMENT\n"
    b"Agreement means the terms for use of the Llama Materials set forth herein.\n"
    b"You may not use them with more than 700 million users.\n"
)
_BESIDE = "beside the model named, not read"
_BLOCKED = "WARNING license-ambiguous/custom-text"


@pytest.mark.parametrize(
    ("own", "files", "expected", "codes"),
    [
        ("MIT", {}, (["MIT"], ["MIT"], "sole-statement"), []),
        (None, {}, ([], [], None), []),
        (
            None,
            {"LICENSE": MIT_TEXT},
            (["MIT"], ["MIT"], "sole-statement"),
            ["INFO"],
        ),
        (
            "MIT",
            {"LICENSE": MIT_TEXT},
            (["MIT"], ["MIT"], "statements-agree"),
            ["INFO"],
        ),
        (
            "MIT",
            {"LICENSE": APACHE_TEXT},
            (["Apache-2.0", "MIT"], [], None),
            ["INFO", "WARNING license-conflict/license-file"],
        ),
        (
            "MIT",
            {"LICENSE": MIT_TEXT, "LICENSE_APACHE": APACHE_TEXT},
            (["Apache-2.0", "MIT"], [], None),
            ["INFO", "INFO", "WARNING license-conflict/license-file"],
        ),
        (
            None,
            {"LICENSE": _OWN},
            ([_OWN_TEXT], [], None),
            ["INFO license-ambiguous/custom-text"],
        ),
        (
            "other",
            {"LICENSE": _OWN},
            ([_OWN_TEXT], [], None),
            [
                "INFO license-ambiguous/custom-text",
                "INFO metadata-no-effect/no-license-named",
            ],
        ),
        (
            "unknown",
            {"LICENSE": MIT_TEXT},
            (["MIT"], ["MIT"], "sole-statement"),
            ["INFO", "INFO metadata-no-effect/placeholder"],
        ),
        # a text of its own beside a licence stated: nothing is concluded
        ("MIT", {"LICENSE": _OWN}, (["MIT"], [], None), [_BLOCKED]),
        ("llama3", {"LICENSE": _LLAMA}, (["llama3"], [], None), [_BLOCKED]),
        ("MIT", {"LICENSE": b"Acme Model License"}, (["MIT"], [], None), [_BLOCKED]),
        ("MIT", {"LICENSE": b"Dual"}, (["MIT"], [], None), [_BLOCKED]),
        (
            "GPL-2.0",
            {"LICENSE": _OWN, "LICENSE_B": _LLAMA},
            (["GPL-2.0"], [], None),
            [_BLOCKED, _BLOCKED],
        ),
        (
            "MIT",
            {"LICENSE": MIT_TEXT, "LICENSE_B": _OWN},
            (["MIT"], [], None),
            ["INFO", _BLOCKED],
        ),
        (
            None,
            {"LICENSE": MIT_TEXT, "LICENSE_B": _OWN},
            (["MIT"], [], None),
            ["INFO", _BLOCKED],
        ),
        (
            "unknown",
            {"LICENSE": MIT_TEXT, "LICENSE_B": _OWN},
            (["MIT"], [], None),
            ["INFO", "INFO metadata-no-effect/placeholder", _BLOCKED],
        ),
        # the difference is the one warning
        (
            "MIT",
            {"LICENSE": APACHE_TEXT, "LICENSE_B": _OWN},
            (["Apache-2.0", "MIT"], [], None),
            [
                "INFO",
                "INFO license-ambiguous/custom-text",
                "WARNING license-conflict/license-file",
            ],
        ),
        (
            None,
            {"LICENSE": _OWN, "LICENSE_B": _LLAMA},
            (sorted([_OWN_TEXT, _LLAMA.decode().strip()]), [], None),
            ["INFO license-ambiguous/custom-text"] * 2,
        ),
        # one that says nothing of its own leaves the conclusion
        *(
            ("MIT", {"LICENSE": text}, (["MIT"], ["MIT"], "sole-statement"), said)
            for text, said in (
                (b"Copyright 2024 Acme\n", ["INFO"]),
                (b"n/a", ["INFO"]),
                (b" \n", []),
            )
        ),
        # a file that gives nothing leaves the placeholder as it was
        ("other", {"LICENSE": b"see the website"}, (["other"], [], None), None),
        ("MIT", {"NOTICE": APACHE_TEXT}, (["MIT"], ["MIT"], "sole-statement"), []),
    ],
    ids=[
        "alone",
        "none",
        "file-alone",
        "agree",
        "differ",
        "one-more-differs",
        "own-text",
        "other-own-text",
        "placeholder",
        "stated-own-text",
        "no-id-own-text",
        "stated-own-short",
        "stated-own-word",
        "stated-two-own",
        "agree-own-text",
        "file-own-text",
        "placeholder-own-text",
        "differ-own-text",
        "two-own",
        "copyright-only",
        "file-placeholder",
        "blank",
        "file-of-nothing",
        "notice",
    ],
)
def test_a_model_folder(
    own: str | None,
    files: dict[str, bytes],
    expected: tuple[list[str], list[str], str | None],
    codes: list[str] | None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sbom = generate_model_sbom(_model(tmp_path / "x", own, **files))
    assert _said(sbom) == expected
    written = tmp_path / "written.json"
    written.write_text(sbom, "utf-8")
    assert_spdx3_valid(written)
    lines = [ln for ln in capsys.readouterr().err.splitlines() if "icen" in ln]
    found = [
        " ".join([ln.split(":")[0], *ln.split("[")[1:][-1:]]).rstrip("]")
        for ln in lines
    ]
    if codes is not None:
        assert sorted(found) == sorted(codes)


def test_a_difference_is_recorded_by_source(tmp_path: Path) -> None:
    folder = _model(tmp_path / "x", "MIT", LICENSE=APACHE_TEXT)
    (record,) = _conflicts(generate_model_sbom(folder))
    assert [(one["value"], one["source"]) for one in record["candidate"]] == [
        ("Apache-2.0", "LICENSE"),
        ("MIT", "m.safetensors"),
    ]
    assert record["no_conclusion"] == "differs"


@pytest.mark.parametrize(
    ("variant", "concluded"),
    [
        (None, "LGPL-3.0-only"),
        ("or-later", "LGPL-3.0-or-later"),
        ("none", "LGPL-3.0"),
    ],
)
def test_the_variant_set_is_the_one_concluded(
    variant: str | None, concluded: str, tmp_path: Path
) -> None:
    folder = _model(tmp_path / "x", None, LICENSE=LGPL3_TEXT)
    sbom = generate_model_sbom(folder, license_variant=variant)
    assert _said(sbom).concluded == [concluded]


_AGREE = _Said(["MIT"], ["MIT"], "statements-agree")
_ALONE = _Said(["MIT"], ["MIT"], "sole-statement")
_Route = Callable[[Path, pytest.MonkeyPatch], str]


def _loom(tmp: Path, monkeypatch: pytest.MonkeyPatch, *argv: str | Path) -> str:
    out = tmp / "o.json"
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, argv), "-o", str(out)])
    assert __main__.main() == 0
    return out.read_text("utf-8")


def _folder(tmp: Path) -> Path:
    return _model(tmp / "repo" / "x", "MIT", LICENSE=MIT_TEXT)


def _with_fetch(
    tmp: Path, monkeypatch: pytest.MonkeyPatch, module: Any, file: str = ""
) -> str:
    """Stand in for the fetch of the folder in a Git repository, whose own
    licence is another; the URL."""
    folder = _folder(tmp)
    (folder.parent / "LICENSE").write_bytes(APACHE_TEXT)

    @contextmanager
    def fetch(url: str, **_options: object) -> Iterator[GitCheckout]:
        yield GitCheckout(
            folder=str(folder),
            repo_url=url,
            ref="main",
            commit="c",
            subdir="x",
            whole_repository=False,
            file=file,
        )

    monkeypatch.setattr(module, "fetch_git_project", fetch)
    return "https://git.example.org/o/r/-/tree/main/x"


def _git_file(tmp: Path, mp: pytest.MonkeyPatch) -> str:
    return generate_git_sbom(_with_fetch(tmp, mp, _generators_git, "m.safetensors"))


def _cli_git_file(tmp: Path, mp: pytest.MonkeyPatch) -> str:
    return _loom(tmp, mp, "model", _with_fetch(tmp, mp, _remote, "m.safetensors"))


@pytest.mark.parametrize(
    ("route", "expected"),
    [
        (lambda t, mp: _loom(t, mp, "model", _folder(t)), _AGREE),
        (lambda t, mp: _loom(t, mp, "generate", _folder(t)), _AGREE),
        (lambda t, mp: generate(_folder(t)), _AGREE),
        (lambda t, mp: _loom(t, mp, "model", _with_fetch(t, mp, _remote)), _AGREE),
        (lambda t, mp: generate_git_sbom(_with_fetch(t, mp, _generators_git)), _AGREE),
        (lambda t, mp: _loom(t, mp, "model", _folder(t) / "m.safetensors"), _ALONE),
        (lambda t, mp: _loom(t, mp, "generate", _folder(t) / "m.safetensors"), _ALONE),
        (lambda t, mp: generate(_folder(t) / "m.safetensors"), _ALONE),
        (lambda t, mp: generate_model_sbom(_folder(t) / "m.safetensors"), _ALONE),
        (_git_file, _ALONE),
        (_cli_git_file, _ALONE),
    ],
    ids=[
        "loom-model",
        "loom-generate",
        "generate",
        "loom-model-git",
        "generate-git",
        "loom-model-file",
        "loom-generate-file",
        "generate-file",
        "model-file",
        "git-file",
        "loom-model-git-file",
    ],
)
def test_a_folder_has_its_files_and_a_file_named_has_none(
    route: _Route,
    expected: _Said,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("INFO", logger="pitloom"):
        assert _said(route(tmp_path, monkeypatch)) == expected
    beside = [m for r in caplog.records if _BESIDE in (m := r.getMessage())]
    assert len(beside) == (expected == _ALONE)
    assert all("LICENSE: licence file" in line for line in beside)


def _project(tmp: Path) -> Path:
    root = tmp / "proj"
    _model(root / "demo" / "weights", "MIT", LICENSE=MIT_TEXT)
    (root / "demo" / "__init__.py").write_text("", "utf-8")
    (root / "pyproject.toml").write_text(_PYPROJECT, "utf-8")
    (root / "LICENSE").write_bytes(APACHE_TEXT)
    return root


def _wheel(tmp: Path) -> Path:
    weights = _project(tmp) / "demo" / "weights"
    members = {"demo/__init__.py": b""} | {
        f"demo/weights/{one.name}": one.read_bytes() for one in weights.iterdir()
    }
    return write_model_wheel(tmp / "w", members, tags=("py3-none-any",))


@pytest.mark.parametrize(
    ("route", "expected"),
    [
        (lambda t, mp: generate_project_sbom(_project(t), offline=True), _AGREE),
        (lambda t, mp: hook_sbom(_project(t)), _AGREE),
        (
            lambda t, mp: _loom(
                t, mp, "embed-wheel", _wheel(t), "--project-dir", t / "proj"
            ),
            _AGREE,
        ),
        # the files beside a model in a wheel are not read
        (lambda t, mp: _loom(t, mp, "wheel", _wheel(t)), _ALONE),
    ],
    ids=["project", "hook", "embed-wheel", "wheel"],
)
def test_a_model_in_a_project(
    route: _Route, expected: _Said, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _said(route(tmp_path, monkeypatch)) == expected


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs a symlink")
@pytest.mark.parametrize("is_hook", [False, True], ids=["project", "hook"])
@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("../../../out", _ALONE),
        ("../../../gone", _Said(["MIT"], [], None)),
        ("../../gone", _Said(["MIT"], [], None)),  # in the project
    ],
    ids=["out", "gone-out", "gone-in"],
)
def test_a_licence_file_of_a_model_outside_the_project(
    target: str, expected: _Said, is_hook: bool, tmp_path: Path
) -> None:
    root = _project(tmp_path)
    (tmp_path / "out").write_bytes(APACHE_TEXT)
    link = root / "demo" / "weights" / "LICENSE"
    link.unlink()
    link.symlink_to(Path(target))
    sbom = hook_sbom(root) if is_hook else generate_project_sbom(root, offline=True)
    assert _said(sbom) == expected


def _file(text: bytes, name: str = "LICENSE") -> StatedLicence:
    source = cm.SourceRef(label=name, kind=cm.KIND_PACKAGE_FILE)
    return StatedLicence(text.decode(), source)


@pytest.mark.parametrize(
    ("files", "declared", "recorded"),
    [
        *(((MIT_TEXT,) * n, ["MIT", "ISC"], bool(n)) for n in (0, 1)),
        ((MIT_TEXT, b"ISC\n"), ["MIT", "ISC"], False),
        ((MIT_TEXT, APACHE_TEXT), ["MIT", "ISC", "Apache-2.0"], True),
        ((APACHE_TEXT,) * 2, ["MIT", "ISC", "Apache-2.0"], True),
        ((_OWN,), ["MIT", "ISC"], False),
    ],
    ids="none one-of-them agree one-differs two-of-one-licence own-text".split(),
)
def test_several_stated_licences_are_declared_and_none_concluded(
    files: tuple[bytes, ...], declared: list[str], *, recorded: bool
) -> None:
    named = tuple(_file(text, f"LICENSE-{at}") for at, text in enumerate(files))
    model = AiModelMetadata(
        name="m",
        license="MIT",
        further_licenses=FurtherLicences(("ISC",), "a list"),
        licence_files=LicenceFilesRead(named),
    )
    found = model_licences(model)
    assert [one.value for one in found.declared] == declared
    assert (found.concluded, bool(found.record)) == (None, recorded)


def test_a_licence_nobody_is_known_to_state_has_no_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_model_licences, "called_by_script", lambda: False)
    found = model_licences(AiModelMetadata(name="m", license="MIT"))
    ((value, entry, *_),) = found.declared
    assert (value, entry, found.concluded) == ("MIT", "", None)
    assert "license" not in package_provenance(AiModelMetadata(name="m"), found)
