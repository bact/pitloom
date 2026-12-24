# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The cases of the remote-route sweep (``--remote``): one named
invocation for each answer of the stand-in Hub and index, and for each
address a route refuses.

Three ways a case reaches a tree, all a subprocess with the tree's
``src`` on ``PYTHONPATH``:

- ``driver``: ``_cs_remote_driver.py`` runs the tree's ``pitloom`` CLI in
  its process after allowing plain ``http`` and, for PyPI, naming the
  stand-in index. Pitloom has no setting for either: it fetches over
  https only, and the index address is a constant.
- ``cli``: the real ``python -m pitloom``, for what needs no stand-in
  change: a Hub endpoint Pitloom refuses, and the Git route.

See also: ``_cs_remote_hub.py``, ``_cs_remote_pypi.py``,
``_cs_remote_git.py`` (the answers), ``_cs_remote_main.py`` (the mode).
"""

from __future__ import annotations

from pathlib import Path

from _cs_corpus import Case
from _cs_remote_driver import TIMEOUT_ENV
from _cs_remote_git import MODEL_PATH, MOVED, REPOS, SUBFOLDER, TAG

__all__ = [
    "CONFIGS",
    "DRIVER",
    "GIT_SKIPPED",
    "HUB_TARGETS",
    "HUB_TIMEOUTS",
    "TIMEOUT_ENV",
    "build_corpus",
]

#: ``(name, provenance format, provenance detail)`` of every run, as the
#: project-metadata sweep varies them.
CONFIGS = (
    ("annotation-full", "annotation", "full"),
    ("annotation-minimal", "annotation", "minimal"),
    ("comment-full", "comment", "full"),
    ("comment-minimal", "comment", "minimal"),
)
DRIVER = Path(__file__).resolve().parent / "_cs_remote_driver.py"
#: Why the Git cases are left out where they are.
GIT_SKIPPED = "git or its http-backend is not installed"
_PAGE = "https://pypi.org/project/"
_HUB_PAGE = "https://huggingface.co/"
#: U+200B (a zero width space), written as its escape.
_INVISIBLE = "\u200b"
_OVER_LONG = "a" * 2100

#: Hub cases through the driver: id -> (target, extra flags, environment,
#: exit status expected of the base).
_HUB: dict[str, tuple[str, tuple[str, ...], tuple[tuple[str, str], ...], int]] = {
    "hub-full": ("sweep/full", (), (), 0),
    "hub-no-card": ("sweep/no-card", (), (), 0),
    "hub-long-description": ("sweep/long-description", (), (), 0),
    "hub-dataset-tags": ("sweep/dataset-tags", (), (), 0),
    "hub-card-datasets": ("sweep/card-datasets", (), (), 0),
    "hub-many-datasets": ("sweep/many-datasets", (), (), 0),
    "hub-dataset-failure": ("sweep/dataset-failure", (), (), 0),
    "hub-no-sha": ("sweep/no-sha", (), (), 0),
    "hub-gguf-total": ("sweep/gguf-total", (), (), 0),
    "hub-relation-tags": ("sweep/relation-tags", (), (), 0),
    "hub-401": ("sweep/secret-401", (), (), 0),
    "hub-403": ("sweep/secret-403", (), (), 0),
    "hub-403-gated": ("sweep/gated-403", (), (), 0),
    "hub-404": ("sweep/missing-404", (), (), 0),
    "hub-404-repo-not-found": ("sweep/unknown-404", (), (), 1),
    "hub-unreadable-answer": ("sweep/unreadable", (), (), 0),
    "hub-timeout": ("sweep/silent", (), ((TIMEOUT_ENV, "0.5"),), 0),
    "hub-file-over-limit": ("sweep/over-limit", (), (), 0),
    "hub-flag-cap": ("sweep/full", ("--max-download-bytes", "64"), (), 0),
    "hub-moved": ("sweep/old-name", (), (), 0),
    "hub-name-case": ("Sweep/Full", (), (), 0),
    "hub-url-revision": (f"{_HUB_PAGE}sweep/full/tree/v1.0", (), (), 0),
    "hub-offline-variable": ("sweep/full", (), (("HF_HUB_OFFLINE", "1"),), 0),
}
#: Each Hub case -> the model id it types (the model the invocation's
#: claim may name).
HUB_TARGETS = {
    **{case_id: target for case_id, (target, *_) in _HUB.items()},
    "hub-endpoint-refused": "sweep/full",
}
#: Each Hub case -> the socket time limit its run has, in seconds as the
#: driver is given it ("" for the default).
HUB_TIMEOUTS = {
    case_id: dict(env).get(TIMEOUT_ENV, "") for case_id, (_, _, env, _) in _HUB.items()
}
#: PyPI cases through the driver: id -> (command, target, exit status).
_PYPI: dict[str, tuple[str, str, int]] = {
    "pypi-project-page": ("wheel", f"{_PAGE}demo-wheel/", 0),
    "pypi-release-page": ("wheel", f"{_PAGE}demo-wheel/0.9.0/", 0),
    "pypi-name-spelling": ("wheel", f"{_PAGE}Flask_SQLAlchemy/3.1.1/", 0),
    "pypi-version-spelling": ("wheel", f"{_PAGE}demo-wheel/1.0/", 0),
    "pypi-yanked": ("wheel", f"{_PAGE}demo-yanked/2.0.0/", 0),
    "pypi-prerelease": ("wheel", f"{_PAGE}demo-pre/2.0.0rc1/", 0),
    "pypi-sdist-only": ("project", f"{_PAGE}demo/1.0.0/", 0),
    "pypi-wheel-only": ("wheel", f"{_PAGE}demo-one/1.0.0/", 0),
    "pypi-user-information": (
        "wheel",
        "https://user:secret@pypi.org/project/demo-wheel/",
        1,
    ),
    "pypi-over-2048": ("wheel", f"{_PAGE}{_OVER_LONG}/", 1),
    "pypi-invisible-character": ("wheel", f"{_PAGE}demo{_INVISIBLE}wheel/", 1),
}
#: Git cases through the real CLI: id -> (command, path below the server).
_GIT = {
    "git-project": ("project", f"/{REPOS[0]}"),
    "git-model-file": ("model", f"/{REPOS[1]}/-/blob/main/{MODEL_PATH}"),
    "git-moved": ("project", f"/{MOVED}"),
    "git-tag-folder": ("project", f"/{REPOS[0]}/-/tree/{TAG}/{SUBFOLDER}"),
}


def _driver(
    case_id: str,
    words: tuple[str, ...],
    env: tuple[tuple[str, str], ...],
    exit_code: int,
) -> Case:
    """A case of the driver: *words* are the command, the target and any
    flags."""
    return Case(case_id, "loom", DRIVER, extra=words, env=env, exit_code=exit_code)


def build_corpus(git_base: str) -> list[Case]:
    """The cases, sorted by id; the Git cases only with *git_base* (the
    base URL of the Git server; ``""``: none is running)."""
    cases = [
        _driver(case_id, ("model", target, *flags), env, code)
        for case_id, (target, flags, env, code) in _HUB.items()
    ]
    cases += [
        _driver(case_id, (command, target), (), code)
        for case_id, (command, target, code) in _PYPI.items()
    ]
    # ``HF_ENDPOINT`` is plain http here, which Pitloom refuses for the Hub.
    cases.append(
        Case(
            "hub-endpoint-refused",
            "model",
            Path("hub"),
            address=HUB_TARGETS["hub-endpoint-refused"],
        )
    )
    if git_base:
        cases += [
            Case(case_id, command, Path("git"), address=git_base + path)
            for case_id, (command, path) in _GIT.items()
        ]
    return sorted(cases, key=lambda case: case.id)
