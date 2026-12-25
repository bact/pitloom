# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The corpus of the content-facts sweep: the invocations both trees run.

Everything comes from the repository's own fixtures and examples: the
model files of each format under ``tests/fixtures/aimodels/``, two
fixture projects and the example project, an sdist, a Git LFS pointer and
the fragment fixtures merged; and cases the tool builds around them, each
for the writer of the plan it reaches (``_cs_writers.REACHED_BY``): a
wheel, a wheel with a one-byte model cap, a wheel holding a model in a
format whose reader is not run on a wheel's files (a source outcome each),
a project holding a pointer, a GGUF file whose header walk a bound stops,
and the loom library driver (``_cs_loom_driver.py``). A fixture a
checkout lacks is left out.

``tests/fixtures/aimodels/hostile/`` is never listed, opened or looked
at: a format folder is taken from the names in ``aimodels/`` with that
one dropped, and every path of a case goes through
:func:`~_sweep_corpus.refuse_hostile`.

See also: ``_cs_run.py`` (what runs them), ``__main__.py``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from _cs_network import HUB_CASE, HUB_MODEL, PYPI_CASE, PYPI_RELEASE
from _cs_synthetic import gguf_over_bound, lfs_project, wheel_bytes
from _sweep_corpus import SweepError, refuse_hostile

__all__ = [
    "DRIVER",
    "Case",
    "SweepError",
    "build_corpus",
    "can_chmod",
    "model_files",
    "skipped_cases",
]

_MODELS = ("tests", "fixtures", "aimodels")
_NOT_MODELS = (".md", ".py", ".json")
_HOSTILE_NAME = "hostile"
_PROJECTS = (
    (
        "project-sampleproject-hatchling",
        ("tests", "fixtures", "projects"),
        "sampleproject-hatchling",
    ),
    (
        "project-sampleproject-setuptools",
        ("tests", "fixtures", "projects"),
        "sampleproject-setuptools",
    ),
    ("project-example-sentimentdemo-aibom", ("examples",), "sentimentdemo-aibom"),
)
_SDIST = ("tests", "fixtures", "real-world-projects", "setuptools", "cachetools-7.1.8")
_FRAGMENTS = ("tests", "fixtures", "fragments")
_LFS_POINTER = ("tests", "fixtures", "lfs-pointers", "bert-tiny-pytorch-model.bin")
_WHEEL_MODEL = ("safetensors", "phi-tiny-random.safetensors")
#: A model of a format a wheel scan does not read (a weights-only PyTorch
#: save): read here as bytes only, never unpickled.
_GATED_MODEL = ("pytorch", "example-model.pth")
#: The loom library's driver (:mod:`_cs_loom_driver`), run as a script.
DRIVER = Path(__file__).resolve().parent / "_cs_loom_driver.py"


@dataclass(frozen=True)
class Case:
    """One invocation: its *id*, the Pitloom *command* (``model``,
    ``project``, ``wheel`` or ``merge``; ``loom``: the library driver run
    as a script, its mode in *extra*), its *source* (a file or a
    folder), whether a folder is first *copy*-ed into the run's folder,
    any *extra* arguments, and whether the provenance *configured*
    settings apply (``merge`` reads none), and the *exit_code* Pitloom is
    expected to end with (anything but 0: no SBOM is expected either; the
    allow-list of failures that are the output). A *network* case reaches a
    real remote object (``--network`` only): its *source* is then nominal,
    never opened, and *address* is the target given to Pitloom. *env*:
    variables added to the environment of its run, as ``(name, value)``."""

    id: str
    command: str
    source: Path
    copy: bool = False
    extra: tuple[str, ...] = ()
    configured: bool = True
    exit_code: int = 0
    network: bool = False
    address: str = ""
    env: tuple[tuple[str, str], ...] = ()


def _is_model(path: Path) -> bool:
    """Not one of the weights beside an OpenVINO ``.xml``, read with it."""
    if path.suffix == ".bin" and path.with_suffix(".xml").is_file():
        return False
    return not path.name.startswith(".") and path.suffix not in _NOT_MODELS


def model_files(root: Path) -> list[Path]:
    """The model files of the format folders under *root*, sorted. The
    folder named ``hostile`` is not listed."""
    folder = root.joinpath(*_MODELS)
    if not folder.is_dir():
        return []
    files: list[Path] = []
    for fmt in sorted(folder.iterdir()):
        if fmt.name.casefold() == _HOSTILE_NAME or not fmt.is_dir():
            continue
        refuse_hostile(fmt)
        files.extend(p for p in sorted(fmt.iterdir()) if p.is_file() and _is_model(p))
    return files


def _model_cases(root: Path) -> list[Case]:
    return [
        Case(f"model-{path.parent.name}-{path.name}", "model", path)
        for path in model_files(root)
    ]


def can_chmod() -> bool:
    """Whether a file can be made unreadable to this process: on POSIX,
    and not as root (who reads it anyway)."""
    geteuid = getattr(os, "geteuid", None)
    return os.name == "posix" and geteuid is not None and geteuid() != 0


#: The cases a platform may not run, and why.
SKIPPED_CASES = {
    "loom-posix": "a file cannot be made unreadable here (not POSIX, or root)"
}


def skipped_cases(posix: bool) -> dict[str, str]:
    """The cases left out of the corpus on a platform where *posix* (a file
    can be made unreadable: :func:`can_chmod`) is false, with the reason."""
    return {} if posix else dict(SKIPPED_CASES)


def _loom_cases(posix: bool) -> list[Case]:
    cases = [Case("loom-plain", "loom", DRIVER, extra=("plain",), configured=False)]
    if posix:
        cases.append(
            Case("loom-posix", "loom", DRIVER, extra=("posix",), configured=False)
        )
    return cases


def _synthetic_cases(root: Path, stage: Path) -> list[Case]:
    """The cases built around files written in *stage*."""
    cases = []
    stage.mkdir(parents=True, exist_ok=True)
    model = root.joinpath(*_MODELS, *_WHEEL_MODEL)
    if model.is_file():
        wheel = stage / "sweepdemo-0.1.0-py3-none-any.whl"
        wheel.write_bytes(wheel_bytes(model.read_bytes()))
        cases.append(Case("wheel-sweepdemo-0.1.0", "wheel", wheel))
        cap = ("--max-model-extract-bytes", "1")
        cases.append(Case("wheel-sweepdemo-capped", "wheel", wheel, extra=cap))
    gated = root.joinpath(*_MODELS, *_GATED_MODEL)
    if gated.is_file():
        folder = stage / "gated"
        folder.mkdir(exist_ok=True)
        wheel = folder / "sweepdemo-0.1.0-py3-none-any.whl"
        wheel.write_bytes(wheel_bytes(gated.read_bytes(), gated.suffix))
        cases.append(Case("wheel-sweepdemo-gated", "wheel", wheel))
    pointer = root.joinpath(*_LFS_POINTER)
    if pointer.is_file():
        project = lfs_project(stage / "lfsdemo", pointer.read_bytes())
        cases.append(Case("project-lfs-pointer", "project", project, copy=True))
    cases.append(
        Case(
            "model-gguf-array-over-bound", "model", gguf_over_bound(stage / "big.gguf")
        )
    )
    return cases


def _fixture_cases(root: Path) -> list[Case]:
    cases = []
    for case_id, parts, name in _PROJECTS:
        path = root.joinpath(*parts, name)
        if path.is_dir():
            cases.append(Case(case_id, "project", path, copy=True))
    sdist = root.joinpath(*_SDIST, "cachetools-7.1.8.tar.gz")
    if sdist.is_file():
        cases.append(Case("sdist-cachetools-7.1.8", "project", sdist))
    pointer = root.joinpath(*_LFS_POINTER)
    if pointer.is_file():
        cases.append(Case("model-lfs-pointer-bert-tiny", "model", pointer, exit_code=1))
    fragments = root.joinpath(*_FRAGMENTS)
    if fragments.is_dir():
        cases.append(Case("merge-fragments", "merge", fragments, True, (), False))
    return cases


def _network_cases() -> list[Case]:
    """The cases that reach the Hub and PyPI (``--network``)."""
    return [
        Case(HUB_CASE, "model", Path(HUB_CASE), network=True, address=HUB_MODEL),
        Case(PYPI_CASE, "wheel", Path(PYPI_CASE), network=True, address=PYPI_RELEASE),
    ]


def build_corpus(
    root: Path, stage: Path | None, posix: bool | None = None, network: bool = False
) -> list[Case]:
    """The cases of the checkout *root*, sorted by id. The files the tool
    writes for the corpus (a wheel, a project, a GGUF file) go in *stage*
    (a folder that may not exist yet); with ``None``, those cases and the
    loom library's are left out. *posix*: whether a file can be made
    unreadable (default: :func:`can_chmod`); if not, ``loom-posix`` is left
    out (:func:`skipped_cases`). *network*: add the two cases that reach a
    real Hub model and PyPI file (:func:`_network_cases`); without it the
    corpus is what it was.

    Raises:
        SweepError: a case's path is under the hostile model fixtures.
    """
    cases = _model_cases(root) + _fixture_cases(root)
    if stage is not None:
        found = can_chmod() if posix is None else posix
        cases += _synthetic_cases(root, stage) + _loom_cases(found)
    for case in cases:
        refuse_hostile(case.source)
    if network:
        cases += _network_cases()
    return sorted(cases, key=lambda case: case.id)
