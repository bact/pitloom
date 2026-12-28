# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the catalogue advises for an ID registry line does what it says:
each command it names is run, and the line is gone, or the id kept,
exactly where the entry says so.

See also: ``scripts/message_review/scenarios/id-registry.yaml`` (some of the
same, as whole runs), :mod:`tests.messages.test_registry_ids` (the lines).
"""

from __future__ import annotations

import json
import re
import unicodedata
import zipfile
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path

import pytest

from pitloom import __main__, loom
from pitloom.id_registry import (
    AI_PACKAGE_TYPE,
    DATASET_PACKAGE_TYPE,
    FILE_TYPE,
    IdRegistry,
    RegistryEntry,
)
from pitloom.messages import MESSAGES
from tests.registry_helpers import make_registry

pytestmark = pytest.mark.platform

_NS = "https://spdx.org/spdxdocs/test-1"
_DATASET = "data/t.csv"
_PIN = f"{_DATASET}:{DATASET_PACKAGE_TYPE}"

#: Runs a command line, exit 0, and returns what it said of a registry.
Loom = Callable[..., str]


@pytest.fixture(name="run")
def _run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Loom:
    """A project, the current directory, with a module and a dataset."""
    for name, text in {
        "pyproject.toml": '[project]\nname = "demo"\nversion = "1"\n'
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n',
        "demo/__init__.py": "X = 1\n",
        "demo/other.py": "Y = 1\n",
        _DATASET: "a,b\n",
    }.items():
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(text.encode())
    monkeypatch.chdir(tmp_path)

    def command(*words: str) -> str:
        monkeypatch.setattr("sys.argv", ["loom", *words])
        capsys.readouterr()
        assert __main__.main() == 0
        return capsys.readouterr().err

    return command


def _held(type_name: str, name: str) -> str | None:
    """The id ``ids.json`` holds for *name*."""
    entry = IdRegistry.load("ids.json").elements.get((type_name, name))
    return None if entry is None else entry.spdx_id


def _script(capsys: pytest.CaptureFixture[str], dataset: str = _DATASET) -> str:
    """Run a ``loom.Run`` that adds *dataset*, writing ``run.json``."""
    capsys.readouterr()
    with loom.Run("run.json", id_registry="ids.json"):
        loom.add_dataset(dataset)
    return capsys.readouterr().err


def _advice(code: str) -> str:
    message = MESSAGES[code]
    return f"{message.did} {message.advice}"


@pytest.mark.parametrize(
    ("command", "gone"),
    [
        (("project", ".", "--offline", "-o", "p.json"), False),
        (("id", "generate", "data"), False),
        (("id", "generate", "data", "-e", _PIN), True),
        (("id", "import", "run.json"), True),
    ],
    ids=["project", "generate", "generate-e", "import"],
)
@pytest.mark.parametrize("edited", [False, True], ids=["missing", "changed"])
def test_a_dataset_package_is_recorded_deliberately(
    run: Loom,
    capsys: pytest.CaptureFixture[str],
    edited: bool,
    command: tuple[str, ...],
    gone: bool,
) -> None:
    """A dataset with no entry (``registry-entry-missing``), or edited since
    its pin (``registry-hash-conflict``): only ``-e`` and ``id import`` record
    it, as both entries say; the next run then says neither."""
    run("id", "generate", "demo", *(("-e", _PIN) if edited else ()), "-o", "ids.json")
    if edited:
        Path(_DATASET).write_bytes(b"c,d\n")
    code = "registry-hash-conflict" if edited else "registry-entry-missing"
    for text in ("loom id generate -e NAME:TYPE'", "'loom id import"):
        assert text in _advice(code)
    about_it = re.compile(rf"dataset package {_DATASET}.*\[{code}\]")
    assert about_it.search(_script(capsys))

    registry = "--id-registry" if command[0] == "project" else "-o"
    run(*command, registry, "ids.json")

    assert (about_it.search(_script(capsys)) is None) is gone


def test_a_file_is_recorded_by_generate(
    run: Loom, capsys: pytest.CaptureFixture[str]
) -> None:
    """``registry-entry-missing`` says the run records nothing, and that a
    file is recorded by ``id generate PATH``."""
    make_registry(path=Path("ids.json"), project_root=Path.cwd())
    entry = MESSAGES["registry-entry-missing"]
    assert "does not record" in entry.did
    assert "'loom id generate PATH' records a file" in entry.advice
    said = _script(capsys)
    assert f"dataset package {_DATASET} not found" in said
    assert _held(FILE_TYPE, _DATASET) is None
    run("id", "generate", "data", "-o", "ids.json")
    assert _held(FILE_TYPE, _DATASET) is not None


@pytest.mark.usefixtures("run")
def test_a_dataset_not_hashed_keeps_its_pin(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``registry-hash-missing``: over the hashing cap, a dataset keeps the
    id of an entry that records another hash; a model gets a new one."""
    assert "keeps the id pinned" in MESSAGES["registry-hash-missing"].did
    entries = {
        (DATASET_PACKAGE_TYPE, _DATASET): (f"{_NS}#DatasetPackage-7", "0" * 64),
        (AI_PACKAGE_TYPE, "m"): (f"{_NS}#AIPackage-7", "0" * 64),
    }
    make_registry(entries, path=Path("ids.json"), project_root=Path.cwd())
    capsys.readouterr()
    with loom.Run("run.json", id_registry="ids.json", max_dataset_hash_bytes=1):
        loom.set_model("m")
        loom.add_dataset(_DATASET)
    said = capsys.readouterr().err
    assert said.count("[registry-hash-missing]") == 3
    written = Path("run.json").read_text(encoding="utf-8")
    assert f"{_NS}#DatasetPackage-7" in written
    assert f"{_NS}#AIPackage-7" not in written


@pytest.mark.parametrize("pinned", [False, True], ids=["not-held", "pinned"])
def test_a_name_key_is_stable_only_once_held(
    run: Loom, capsys: pytest.CaptureFixture[str], pinned: bool
) -> None:
    """``registry-path-key-unusable``: a dataset outside the project root is
    keyed by its name, whose id stays only where the registry holds it."""
    outside = "../out.csv"
    Path(outside).write_bytes(b"a\n")
    advice = MESSAGES["registry-path-key-unusable"].advice
    assert "the registry holds that name" in advice
    assert "'loom id generate -e NAME:TYPE' pins a dataset" in advice
    pin = ("-e", f"{outside}:{DATASET_PACKAGE_TYPE}") if pinned else ()
    run("id", "generate", "demo", *pin, "-o", "ids.json")
    held = _held(DATASET_PACKAGE_TYPE, outside)
    assert (held is not None) is pinned
    said = _script(capsys, outside)
    assert "keyed by its name" in said
    assert ("[registry-entry-missing]" in said) is not pinned
    if held is not None:
        assert held in Path("run.json").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("commands", "gone"),
    [
        ([("id", "generate", "demo", "-o", "ids.json")], False),
        (
            [
                ("id", "generate", "demo", "-e", f"demo/{name}:{FILE_TYPE}")
                + ("-o", "ids.json")
                for name in ("__init__.py", "other.py")
            ],
            False,
        ),
        ([("project", ".", "--offline", "--id-registry", "ids.json")], True),
    ],
    ids=["generate", "generate-e", "project"],
)
def test_two_files_of_one_id_are_told_apart_by_a_saving_run(
    run: Loom, commands: list[tuple[str, ...]], gone: bool
) -> None:
    """``registry-conflict``: ``id generate`` keeps one id under two keys,
    with ``-e`` too; a run that saves gives the second its own."""
    advice = MESSAGES["registry-conflict"].advice
    assert "a run that saves the registry ('loom project')" in advice
    assert "'loom id generate' does not" in advice
    names = ("demo/__init__.py", "demo/other.py")
    entries: dict[tuple[str, str], tuple[str, str | None]] = {
        (FILE_TYPE, name): (
            f"{_NS}#File-7",
            sha256(Path(name).read_bytes()).hexdigest(),
        )
        for name in names
    }
    make_registry(entries, path=Path("ids.json"), project_root=Path.cwd())
    for command in commands:
        run(*command, *(("-o", "p.json") if command[0] == "project" else ()))
    assert (len({_held(FILE_TYPE, name) for name in names}) == 2) is gone
    look = ("--offline", "--id-registry", "ids.json", "--no-update-id-registry")
    said = run("project", ".", *look, "-o", "q.json")
    assert ("[registry-conflict]" not in said) is gone


def test_names_one_once_normalised_need_a_rename(run: Loom, tmp_path: Path) -> None:
    """``registry-key-ambiguous``: the second pin replaces the first; after a
    rename both files are indexed."""
    names = ["caf\u00e9.csv", unicodedata.normalize("NFD", "caf\u00e9.csv")]
    for number, name in enumerate(names):
        (tmp_path / "data" / name).write_bytes(b"%d\n" % number)
    if len(list((tmp_path / "data").glob("caf*"))) != 2:
        pytest.skip("the file system keeps one of the two names")
    advice = MESSAGES["registry-key-ambiguous"].advice
    assert "they rename one, then run 'loom id generate'" in advice
    out = ("-o", "ids.json")
    pins = [("-e", f"data/{name}:{FILE_TYPE}") for name in names]
    for pin in pins:
        said = run("id", "generate", "data", *pin, *out)
        assert "[registry-key-ambiguous]" in said
    keys = [name for _, name in IdRegistry.load("ids.json").elements]
    assert len([key for key in keys if key.startswith("data/caf")]) == 1

    (tmp_path / "data" / names[1]).rename(tmp_path / "data" / "cafe-2.csv")
    assert "[registry-key-ambiguous]" not in run("id", "generate", "data", *out)
    assert _held(FILE_TYPE, f"data/{names[0]}")
    assert _held(FILE_TYPE, "data/cafe-2.csv")


def test_an_alias_tie_goes_once_a_run_saves(run: Loom) -> None:
    """``registry-key-ambiguous``: two layout aliases of one file, neither
    reused; a run that saves records the file's own key."""
    assert "records the file's own key" in _advice("registry-key-ambiguous")
    name = "built/__init__.py"  # not on disk, so no file of its own
    digest = sha256(b"X = 1\n").hexdigest()
    registry = make_registry(project_root=Path.cwd())
    for number, layout in enumerate(("src", "lib")):
        registry.elements[(FILE_TYPE, f"{layout}/{name}")] = RegistryEntry(
            spdx_id=f"{_NS}#File-{number + 7}", sha256=digest
        )
    registry.save("ids.json")
    wheel = "demo-1-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(name, b"X = 1\n")
        archive.writestr(
            "demo-1.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: demo\nVersion: 1\n",
        )
    look = ("wheel", wheel, "--offline", "--id-registry", "ids.json", "-o", "w.json")
    assert "[registry-key-ambiguous]" in run(*look)
    assert _held(FILE_TYPE, name)
    assert "[registry-key-ambiguous]" not in run(*look)


@pytest.mark.parametrize(
    ("code", "said_by_import"),
    [
        ("registry-hash-conflict", False),
        ("registry-hash-missing", False),
        ("registry-key-moved", True),
        ("registry-path-key-unusable", True),
    ],
)
def test_the_surfaces_named_are_those_that_say_the_line(
    code: str, said_by_import: bool
) -> None:
    """``loom env`` looks up packages only, which none of these is said of;
    ``id import`` checks no content against an entry."""
    said_by, _, _ = MESSAGES[code].did.partition(". ")
    assert said_by.startswith("Said by ")
    assert not re.search(r"\benv\b", said_by)
    assert ("id import" in said_by) is said_by_import
    assert "loom.Run" in said_by


def _model(path: Path, tail: bytes = bytes(4)) -> str:
    """Write a model file of one tensor, *tail* its bytes; return its path."""
    header = b'{"w":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}  '
    path.write_bytes(len(header).to_bytes(8, "little") + header + tail)
    return str(path)


def test_a_model_imported_by_name_keeps_its_id(run: Loom, tmp_path: Path) -> None:
    """``registry-path-key-unusable``: a model file outside the project root
    is recorded by ``id import``, and ``loom model`` then uses that id."""
    advice = MESSAGES["registry-path-key-unusable"].advice
    assert "'loom id import', or a loom.Run that saves the registry" in advice
    model = _model(tmp_path.parent / "ext.safetensors")
    run("id", "generate", "demo", "-o", "ids.json")
    run("model", model, "-o", "m.json")
    graph = json.loads(Path("m.json").read_text(encoding="utf-8"))
    said = run("id", "import", "m.json", "-o", "ids.json")
    assert "imported under its name" in said
    held = _held(AI_PACKAGE_TYPE, "ext")
    assert held in {one.get("spdxId") for one in graph["@graph"]}
    said = run("model", model, "--id-registry", "ids.json", "-o", "m.json")
    assert "model ext keyed by its name: outside the project root" in said
    assert str(held) in Path("m.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("indexed", [False, True], ids=["import", "generate-first"])
def test_a_model_below_the_root_is_indexed_before_its_import(
    run: Loom, indexed: bool
) -> None:
    """``registry-path-key-unusable``: ``loom.Run`` looks a model file below
    the root up by its path, so an id imported under its name is not found;
    with the file indexed first, the import records it under the path."""
    advice = MESSAGES["registry-path-key-unusable"].advice
    assert "run 'loom id generate PATH' before 'loom id import'" in advice
    model = _model(Path("data/m.safetensors"))
    run("model", model, "-o", "m.json")
    graph = json.loads(Path("m.json").read_text(encoding="utf-8"))["@graph"]
    (own,) = [e["spdxId"] for e in graph if e["type"] == "ai_AIPackage"]
    run("id", "generate", "demo", *(("data",) if indexed else ()), "-o", "ids.json")
    said = run("id", "import", "m.json", "-o", "ids.json")
    assert ("imported under its name" in said) is not indexed
    with loom.Run("run.json", id_registry="ids.json"):
        loom.set_model("other", path=model)
    assert (own in Path("run.json").read_text(encoding="utf-8")) is indexed


def test_two_datasets_of_one_id_are_told_apart_by_the_fragment(
    run: Loom, capsys: pytest.CaptureFixture[str]
) -> None:
    """``registry-conflict``: a saving ``loom project`` leaves two datasets
    of one id; ``id import`` of the script's fragment gives each its own."""
    assert (
        "of a script: 'loom id import' of its fragment"
        in MESSAGES["registry-conflict"].advice
    )
    names = (_DATASET, "data/u.csv")
    Path(names[1]).write_bytes(b"c,d\n")
    entries: dict[tuple[str, str], tuple[str, str | None]] = {
        (DATASET_PACKAGE_TYPE, name): (
            f"{_NS}#DatasetPackage-7",
            sha256(Path(name).read_bytes()).hexdigest(),
        )
        for name in names
    }
    make_registry(entries, path=Path("ids.json"), project_root=Path.cwd())

    def conflict() -> bool:
        capsys.readouterr()
        with loom.Run("run.json", id_registry="ids.json"):
            for name in names:
                loom.add_dataset(name)
        return "[registry-conflict]" in capsys.readouterr().err

    run("project", ".", "--offline", "--id-registry", "ids.json", "-o", "p.json")
    run("id", "import", "p.json", "-o", "ids.json")
    assert conflict()
    run("id", "import", "run.json", "-o", "ids.json")
    assert not conflict()


@pytest.mark.parametrize("by", ["run", "project"])
def test_what_a_saving_run_replaces(run: Loom, by: str) -> None:
    """``registry-hash-conflict``: a saving ``loom.Run`` replaces an edited
    model's entry, not an edited file's; ``loom project`` replaces both."""
    did = MESSAGES["registry-hash-conflict"].did
    assert "'loom project' that saves the registry, replace a file's or" in did
    assert "loom.Run that saves it replaces a model's only" in did
    model = "demo/m.safetensors"
    _model(Path(model))
    run("id", "generate", "demo", "-o", "ids.json")
    keys = ((AI_PACKAGE_TYPE, model), (FILE_TYPE, "demo/other.py"))

    def digests() -> list[str | None]:
        held = IdRegistry.load("ids.json").elements
        return [held[key].sha256 for key in keys]

    before = digests()
    _model(Path(model), b"\1" * 4)
    Path("demo/other.py").write_bytes(b"Y = 2\n")
    if by == "run":
        with loom.Run("run.json", id_registry="ids.json"):
            loom.set_model("m", path=model)
            loom.add_dataset("demo/other.py")
    else:
        run("project", ".", "--offline", "--id-registry", "ids.json", "-o", "p.json")
    now = digests()
    assert [a != b for a, b in zip(before, now, strict=True)] == [True, by != "run"]
