# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The corpus of the project-metadata sweep (``--project``).

The named inputs of the claim-model proof: every folder of
``tests/fixtures/projects/``, the project folders of
``tests/fixtures/real-world-extras/<backend>/<name>`` and
``tests/fixtures/real-world-locks/<format>/<name>``, the sdist archive of
each ``tests/fixtures/real-world-projects/<backend>/<name>``; the scratch
inputs of a folder given (``--scratch-inputs``: wheels through ``wheel``,
the rest through ``project``); ``loom env`` (the running environment);
and the Hatchling hook route through a library call
(``_cs_project_hook_driver.py``). Each input is copied into its run's
folder first, out of the checkout. Only the folders named here are
listed; nothing under ``tests/fixtures/aimodels`` is looked at.

See also: ``_cs_corpus.py`` (the default corpus), ``_cs_project_main.py``.
"""

from __future__ import annotations

from pathlib import Path

from _cs_corpus import Case
from _sweep_corpus import refuse_hostile

__all__ = [
    "CONFIGS",
    "EXPECTED_FAILURES",
    "HOOK_DRIVER",
    "build_corpus",
    "offline_case",
]

#: ``(name, provenance format, provenance detail)`` of every run.
CONFIGS = (
    ("annotation-full", "annotation", "full"),
    ("annotation-minimal", "annotation", "minimal"),
    ("comment-full", "comment", "full"),
    ("comment-minimal", "comment", "minimal"),
)
#: The runs that end without an SBOM on both trees, with their exit status.
EXPECTED_FAILURES = {
    "projects-sampleproject-hatchling-dynver": 1,
    "locks-pipfile-requests-html-0.10.0": 1,
}
#: The Hatchling hook's library route, run as a script.
HOOK_DRIVER = Path(__file__).resolve().parent / "_cs_project_hook_driver.py"
#: The Hatchling projects the hook route reads (``group/name`` below
#: ``tests/fixtures``, or ``scratch/<name>``). Not
#: ``real-world-extras/hatchling/service-identity-26.1.0``: its metadata
#: hook (``hatch-fancy-pypi-readme``) is not installed, and the route
#: installs nothing.
HOOK_INPUTS = (
    "projects/sampleproject-hatchling",
    "real-world-extras/hatchling/dparse-0.6.4",
    "scratch/p6-hatch-path",
)
_FIXTURES = ("tests", "fixtures")
_SCRATCH_PROJECTS = (
    "no-version",
    "nopkginfo-1.0.tar.gz",
    "p5-pdm-scm",
    "p6-attr",
    "p6-eight-paths",
    "p6-file",
    "p6-hatch-path",
    "p6-setuptools-dynamic",
    "p8-urls-four",
    "p9-both-files",
)
_SCRATCH_WHEELS = (
    "handwheel-1.0.0-py3-none-any.whl",
    "nometa-1.0.0-py3-none-any.whl",
)
_OFFLINE = ("--offline",)


def _subfolders(folder: Path) -> list[Path]:
    """The folders right in *folder*, sorted (a file such as a README is
    not one)."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_dir())


def offline_case(case_id: str, command: str, source: Path) -> Case:
    """The case *case_id*: *command* run offline on a copy of *source*,
    under every provenance setting."""
    return _case(case_id, command, source)


def _case(case_id: str, command: str, source: Path) -> Case:
    return Case(
        case_id,
        command,
        source,
        copy=True,
        extra=_OFFLINE,
        exit_code=EXPECTED_FAILURES.get(case_id, 0),
    )


def _fixture_cases(root: Path) -> list[Case]:
    fixtures = root.joinpath(*_FIXTURES)
    cases = [
        _case(f"projects-{p.name}", "project", p)
        for p in _subfolders(fixtures / "projects")
    ]
    for group, prefix in (
        ("real-world-extras", "extras"),
        ("real-world-locks", "locks"),
    ):
        for kind in _subfolders(fixtures / group):
            cases += [
                _case(f"{prefix}-{kind.name}-{p.name}", "project", p)
                for p in _subfolders(kind)
            ]
    for backend in _subfolders(fixtures / "real-world-projects"):
        for folder in _subfolders(backend):
            archives = sorted(
                p
                for p in folder.iterdir()
                if p.is_file() and p.name.endswith((".tar.gz", ".zip"))
            )
            cases += [
                _case(f"sdist-{backend.name}-{folder.name}", "project", a)
                for a in archives[:1]
            ]
    return cases


def _scratch_cases(scratch: Path) -> list[Case]:
    cases = [
        _case(f"scratch-{name}", "project", scratch / name)
        for name in _SCRATCH_PROJECTS
        if (scratch / name).exists()
    ]
    cases += [
        _case(f"scratch-{name}", "wheel", scratch / name)
        for name in _SCRATCH_WHEELS
        if (scratch / name).is_file()
    ]
    return cases


def _hook_cases(root: Path, scratch: Path | None) -> list[Case]:
    cases = []
    for entry in HOOK_INPUTS:
        group, _, rest = entry.partition("/")
        if group == "scratch":
            if scratch is None:
                continue
            source = scratch / rest
        else:
            source = root.joinpath(*_FIXTURES, group, *rest.split("/"))
        if source.is_dir():
            name = rest.rsplit("/", 1)[-1]
            cases.append(
                Case(f"hook-{name}", "loom", HOOK_DRIVER, extra=(str(source),))
            )
    return cases


def build_corpus(root: Path, scratch: Path | None) -> list[Case]:
    """The cases of the checkout *root* and of the scratch inputs folder
    *scratch* (``None``: none), sorted by id.

    Raises:
        SweepError: a case's path is under the hostile model fixtures.
    """
    cases = _fixture_cases(root) + _hook_cases(root, scratch)
    if scratch is not None:
        cases += _scratch_cases(scratch)
    cases.append(Case("env", "env", Path("env"), extra=_OFFLINE))
    for case in cases:
        refuse_hostile(case.source)
        for extra in case.extra:
            refuse_hostile(extra)
    return sorted(cases, key=lambda case: case.id)
