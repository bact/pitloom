# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The targets an SBOM is generated for, and their working copies.

Fixture projects, and the project folders of the real-world groups
(:data:`PROJECT_GROUPS`), are copied out of the repository first (a run
never writes into the tree); sdist fixtures are read where they are; the built
cases (``_sweep_cases.py``) become a project directory and a wheel each;
one model folder is put together from a model fixture and a licence
text; the installed environment is the interpreter's own. Nothing is
taken from ``tests/fixtures/aimodels/hostile/``, and no target needs the
network.

See also: ``_sweep_run.py`` (runs them), ``_sweep_worker.py`` (the
process each runs in).
"""

from __future__ import annotations

import shutil
import tarfile
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from _sweep_cases import CASES, MIT, Case, case_text, write_project, write_wheel
from _sweep_corpus import (
    FIXTURES,
    SweepError,
    is_licence_name,
    refuse_hostile,
    sdist_paths,
)

_MODEL = "aimodels/safetensors/phi-tiny-random.safetensors"
#: The fixture groups whose folders, one level below a backend's or a
#: lock format's, are each a project: the group and the label's prefix.
PROJECT_GROUPS = (("real-world-extras", "extras"), ("real-world-locks", "locks"))


@dataclass(frozen=True)
class Target:
    """One SBOM to generate. *kind*: ``project``, ``sdist``, ``wheel``,
    ``model`` or ``env``. *path*: what is handed to the library (empty
    for ``env``). *licence_files*: the licence files the target's root
    holds, as the harness sees them by name."""

    label: str
    kind: str
    path: str
    licence_files: tuple[str, ...] = ()


def _root_licences(folder: Path) -> tuple[str, ...]:
    return tuple(
        sorted(
            p.name for p in folder.iterdir() if p.is_file() and is_licence_name(p.name)
        )
    )


def _sdist_licences(path: Path) -> tuple[str, ...]:
    """The licence files at the top of the sdist's one folder."""
    with tarfile.open(path, "r:gz") as archive:
        names = [PurePosixPath(m.name) for m in archive.getmembers() if m.isfile()]
    return tuple(
        sorted(n.name for n in names if len(n.parts) == 2 and is_licence_name(n.name))
    )


def wheel_licences(path: Path) -> tuple[str, ...]:
    """The licence files of the wheel's ``.dist-info``: all of its
    ``licenses/`` folder and the licence-named files right in it."""
    with zipfile.ZipFile(path) as archive:
        names = [PurePosixPath(n) for n in archive.namelist() if not n.endswith("/")]
    found = []
    for name in names:
        parts = name.parts
        if len(parts) < 2 or not parts[0].endswith(".dist-info"):
            continue
        if (len(parts) > 2 and parts[1] == "licenses") or (
            len(parts) == 2 and is_licence_name(parts[1])
        ):
            found.append("/".join(parts[1:]))
    return tuple(sorted(found))


def _fixture_projects(corpus_root: Path, work: Path) -> list[Target]:
    targets = []
    source = corpus_root / FIXTURES / "projects"
    for folder in sorted(p for p in source.iterdir() if p.is_dir()):
        refuse_hostile(folder)
        copy = work / "projects" / folder.name
        shutil.copytree(folder, copy, symlinks=True)
        targets.append(
            Target(f"project:{folder.name}", "project", str(copy), _root_licences(copy))
        )
    return targets


def _is_project(folder: Path) -> bool:
    """Whether *folder* holds a manifest a project is read from."""
    return any(
        (folder / name).is_file()
        for name in ("pyproject.toml", "setup.cfg", "setup.py")
    )


def _group_projects(corpus_root: Path, work: Path) -> list[Target]:
    """One target for each project folder of :data:`PROJECT_GROUPS`,
    copied out, labelled ``<prefix>:<backend>/<name>``; a group the
    corpus does not hold gives none."""
    targets = []
    for group, prefix in PROJECT_GROUPS:
        source = corpus_root / FIXTURES / group
        if not source.is_dir():
            continue
        for backend in sorted(p for p in source.iterdir() if p.is_dir()):
            for folder in sorted(p for p in backend.iterdir() if _is_project(p)):
                refuse_hostile(folder)
                shown = f"{backend.name}/{folder.name}"
                copy = work / group / backend.name / folder.name
                shutil.copytree(folder, copy, symlinks=True)
                targets.append(
                    Target(
                        f"{prefix}:{shown}", "project", str(copy), _root_licences(copy)
                    )
                )
    return targets


def _sdists(corpus_root: Path) -> list[Target]:
    """One target for each sdist fixture, labelled by its path under the
    fixtures (two files of one name stay apart)."""
    targets = []
    for path in sdist_paths(corpus_root):
        relative = path.relative_to(corpus_root / FIXTURES).as_posix()
        try:
            licences = _sdist_licences(path)
        except (tarfile.TarError, OSError, EOFError) as exc:
            raise SweepError(
                f"cannot read the sdist {relative}: {type(exc).__name__}"
            ) from exc
        targets.append(Target(f"sdist:{relative}", "sdist", str(path), licences))
    return targets


def _case_targets(corpus_root: Path, work: Path, case: Case) -> list[Target]:
    project = write_project(corpus_root, case, work / "cases" / case.name)
    wheel = write_wheel(corpus_root, case, work / "wheels")
    return [
        Target(
            f"case-project:{case.name}",
            "project",
            str(project),
            _root_licences(project),
        ),
        Target(f"case-wheel:{case.name}", "wheel", str(wheel), wheel_licences(wheel)),
    ]


def _model_folder(corpus_root: Path, work: Path) -> Target:
    """A folder of one model file and one MIT text: the root whose
    licence files D11 says are its own."""
    folder = work / "model-folder"
    folder.mkdir(parents=True)
    model = corpus_root / FIXTURES / _MODEL
    refuse_hostile(model)
    shutil.copyfile(model, folder / model.name)
    text = case_text(corpus_root, Case("model", "", "", "", MIT))
    (folder / "LICENSE").write_bytes(text or b"")
    return Target("model-folder:one-text", "model", str(folder), ("LICENSE",))


def prepare(
    corpus_root: Path, work: Path, cases: Iterable[Case] = CASES
) -> list[Target]:
    """Write every working copy under *work* (which must not exist yet
    or be empty) and return the targets, sorted by label.

    Raises:
        SweepError: a fixture cannot be read.
    """
    work.mkdir(parents=True, exist_ok=True)
    targets = [
        *_fixture_projects(corpus_root, work),
        *_group_projects(corpus_root, work),
        *_sdists(corpus_root),
        *(t for case in cases for t in _case_targets(corpus_root, work, case)),
        _model_folder(corpus_root, work),
        Target("env:installed", "env", ""),
    ]
    return sorted(targets, key=lambda t: t.label)
