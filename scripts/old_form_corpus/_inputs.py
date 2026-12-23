# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The inputs of the old-form corpus: the refs, the files each old release
writes and what each is made from.

The fixtures are named one by one, so an untracked file beside them is never
an input. A text fixture is copied with LF line ends, whatever the checkout.

See also: :mod:`scripts.old_form_corpus`,
:mod:`scripts.old_form_corpus._hand` (the hand-edited files).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from ._release import CorpusError

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"

#: Directory name in the corpus to the ref that writes its files, in the
#: order the releases came.
REFS = {
    "v0.25.2": "v0.25.2",
    # The merge of PR 683: ``fields/1`` under the present schema host, which
    # no release wrote and the merge's ``fields/1`` readers read.
    "step-2a": "2924fb0781c43c72e8be3d1b2483adcc9278f45b",
    # The merge of PR 705, the end of wiring step 2: ``fields/2`` with typed
    # claims and source outcomes, every area of steps 3 to 7 still in its
    # ``legacy`` map.
    "step-2": "88edb03115d46d27ca4a122b8189d811ccc9857b",
}

_PROJECT = tuple(
    f"projects/dependency-pin-conflict/{name}"
    for name in (
        "pyproject.toml",
        "pylock.toml",
        "dependency_pin_conflict/__init__.py",
    )
)
_SIDECARS = tuple(
    f"aimodels/hf-folder/{name}.json"
    for name in ("config", "generation_config", "tokenizer", "tokenizer_config")
)
_WEIGHTS = "aimodels/safetensors/phi-tiny-random.safetensors"
_FASTTEXT = "aimodels/fasttext/sentimentdemo.bin"
_TEXT_SUFFIXES = frozenset({".json", ".lock", ".md", ".py", ".toml", ".txt"})

_CARD = """---
license: apache-2.0
language:
- en
pipeline_tag: text-generation
library_name: transformers
tags:
- fixture
datasets:
- roneneldan/TinyStories
base_model: microsoft/phi-1_5
base_model_relation: finetune
---
# Probe model
"""

_SCRIPT = """from pitloom import loom

with loom.run("out.json"{options}):
    loom.set_model("probe-model", path="model.safetensors")
{calls}"""

_LOOM_CALLS = """    loom.set_model_hyperparameters({"learning_rate": "0.1"})
    loom.add_dataset("train.txt", croissant="full.json")
"""
_DATA_CALLS = """    loom.add_dataset("train.txt")
"""


def _copy(name: str, dest: Path) -> None:
    """The fixture *name* at *dest*."""
    try:
        data = (FIXTURES / name).read_bytes()
    except OSError as error:
        raise CorpusError(f"a fixture could not be read: {error}") from error
    if dest.suffix in _TEXT_SUFFIXES:
        data = data.replace(b"\r\n", b"\n")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def _project(work: Path) -> None:
    for name in _PROJECT:
        _copy(name, work / "project" / name.split("/", 2)[2])


def _model(work: Path) -> None:
    folder = work / "model"
    _copy(_WEIGHTS, folder / "model.safetensors")
    for name in _SIDECARS:
        _copy(name, folder / Path(name).name)
    (folder / "README.md").write_bytes(_CARD.encode())


def _script(work: Path, options: str, calls: str) -> None:
    _copy(_WEIGHTS, work / "model.safetensors")
    _copy("croissant/minimal.json", work / "train.txt")
    text = _SCRIPT.format(options=options, calls=calls)
    (work / "train.py").write_bytes(text.encode())


def _loom_run(work: Path) -> None:
    _script(work, "", _LOOM_CALLS)
    _copy("croissant/full.json", work / "full.json")


def _data(work: Path) -> None:
    _script(work, "", _DATA_CALLS)


def _data_capped(work: Path) -> None:
    _script(work, ", max_dataset_hash_bytes=1", _DATA_CALLS)


def _fasttext(work: Path) -> None:
    _copy(_FASTTEXT, work / "sentimentdemo.bin")


def _merged(work: Path) -> None:
    """The release's own ``loom`` and ``data`` files, as two fragments."""
    for name in ("loom", "data"):
        source = work.parent / name / "out.json"
        dest = work / "fragments" / f"{name}.spdx3.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.read_bytes())


class Case(NamedTuple):
    """One file some of the old releases write."""

    name: str
    prepare: Callable[[Path], None]
    #: ``-m`` and the ``loom`` arguments, or the script to run.
    args: tuple[str, ...]
    #: Forms the file holds, by the corpus directory of each release that
    #: writes it.
    forms: dict[str, tuple[str, ...]]
    #: Cases with one seed give their elements one set of ids, as two runs
    #: sharing an ID registry would; the case's name when empty.
    seed: str = ""

    @property
    def command(self) -> str:
        """The command as the manifest records it."""
        if self.args[0] == "-m":
            return " ".join(("loom", *self.args[1:]))
        return "python " + " ".join(self.args)


def _loom_command(*args: str) -> tuple[str, ...]:
    return ("-m", *args, "-o", "out.json")


_OFFLINE = ("--offline", "--no-creation-tool")

#: In the order they are made: ``merged`` reads two earlier outputs.
CASES = (
    Case(
        "project",
        _project,
        _loom_command(
            "project",
            "project",
            *_OFFLINE,
            "--extract-file-header",
            "--content-type",
            "--content-type-method",
            "extension",
        ),
        {
            "v0.25.2": ("comment-line", "conflict/1", "fields/1", "old-host"),
            "step-2a": ("comment-line", "conflict/1", "fields/1", "new-host"),
            "step-2": (
                "comment-line",
                "conflict/1",
                "fields/2",
                "legacy-map",
                "new-host",
                "run/1",
            ),
        },
    ),
    Case(
        "model",
        _model,
        _loom_command("model", "model", *_OFFLINE, "--enrich"),
        {
            "v0.25.2": (
                "artifact-metadata/2",
                "comment-line",
                "enrichment/1",
                "fields/1",
                "generated-name",
                "old-host",
            ),
            "step-2a": (
                "artifact-metadata/2",
                "comment-line",
                "enrichment/1",
                "fields/1",
                "generated-name",
                "new-host",
            ),
            "step-2": (
                "artifact-metadata/2",
                "comment-line",
                "comment-line/2",
                "enrichment/1",
                "fields/2",
                "generated-name",
                "legacy-map",
                "new-host",
                "run/1",
                "typed-claim",
            ),
        },
    ),
    Case(
        "fasttext",
        _fasttext,
        _loom_command("model", "sentimentdemo.bin", *_OFFLINE),
        {
            "v0.25.2": (
                "artifact-metadata/2",
                "comment-line",
                "fields/1",
                "generated-name",
                "old-host",
            )
        },
    ),
    Case(
        "loom",
        _loom_run,
        ("train.py",),
        {
            "v0.25.2": ("caller-entry", "comment-line", "fields/1", "old-host"),
            "step-2": (
                "caller-entry",
                "comment-line",
                "comment-line/2",
                "fields/2",
                "legacy-map",
                "new-host",
                "typed-claim",
            ),
        },
    ),
    Case(
        "data",
        _data,
        ("train.py",),
        {
            "v0.25.2": ("caller-entry", "comment-line", "fields/1", "old-host"),
            "step-2a": ("caller-entry", "comment-line", "fields/1", "new-host"),
            "step-2": (
                "caller-entry",
                "comment-line",
                "comment-line/2",
                "fields/2",
                "legacy-map",
                "new-host",
                "typed-claim",
            ),
        },
    ),
    Case(
        "data-capped",
        _data_capped,
        ("train.py",),
        {
            "v0.25.2": (
                "caller-entry",
                "comment-line",
                "fields/1",
                "not-measured-entry",
                "old-host",
            ),
            "step-2a": (
                "caller-entry",
                "comment-line",
                "fields/1",
                "new-host",
                "not-measured-entry",
            ),
        },
        seed="data",
    ),
    Case(
        "merged",
        _merged,
        _loom_command("merge", "fragments"),
        {
            "v0.25.2": (
                "caller-entry",
                "comment-line",
                "fields/1",
                "old-host",
                "unification/1",
            ),
            "step-2": (
                "caller-entry",
                "comment-line",
                "comment-line/2",
                "fields/2",
                "legacy-map",
                "new-host",
                "run/1",
                "typed-claim",
                "unification/2",
            ),
        },
    ),
)
