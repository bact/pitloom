# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review (``scripts/message_review``): what is on standard output,
the values an SBOM states, a second run on another day, and the files the
review may replace.

See also: ``test_message_review_strict.py`` (an SBOM that was changed).
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.platform

PATH = "PITLOOM_SBOM_OUTPUT_PATH=sbom.json\n"
WHEEL = "WHEEL=a.whl STATUS=ok"
DEMO: dict[str, Any] = {"type": "software_Package", "spdxId": "d#P", "name": "demo"}


def _scenario(mr: SimpleNamespace, **wanted: Any) -> Any:
    given = {"id": "a", "problem": "", "docs": [], "run": "project demo", "on": ["cli"]}
    return mr.load.Scenario(**{**given, **wanted})


def _run(mr: SimpleNamespace, **given: Any) -> Any:
    held = {"scenario": "a", "surface": "cli", "exit": 0, "stderr": "", "stdout": ""}
    held |= {"raised": None, "sbom": None, "changed": [], "refused": []}
    return mr.run.Run(**{**held, **given})


# -- standard output ---------------------------------------------------------


@pytest.mark.parametrize(
    ("surface", "sbom", "wanted", "said", "fine"),
    [
        ("cli", True, [], PATH, True),
        ("cli", True, [], "", False),
        ("cli", True, [], f"stray\n{PATH}", False),
        ("cli", False, [], "", True),
        ("cli", False, [], "stray\n", False),
        ("cli", False, [WHEEL], f"{WHEEL}\n", True),
        ("cli", False, [WHEEL], f"{WHEEL} MORE=1\n", False),
        ("cli", False, [WHEEL], f"{WHEEL}\n{WHEEL}\n", False),
        ("library", True, [], "", True),
        ("library", True, [], PATH, False),
        ("hook", True, [], "stray\n", False),
        ("action", True, [], "stray\n", False),
    ],
)
def test_standard_output_is_stated_whole(
    mr: SimpleNamespace,
    surface: str,
    sbom: bool,
    wanted: list[str],
    said: str,
    fine: bool,
) -> None:
    """A stray ``print`` is a difference on every surface."""
    scenario = _scenario(mr, sbom=sbom, stdout=wanted)
    run = _run(mr, surface=surface, stdout=said)
    # pylint: disable-next=protected-access
    assert (not [*mr.check._stdout(scenario, run)]) == fine


@pytest.mark.parametrize(
    ("run", "embeds"), [("embed-wheel a.whl", None), ("project demo", True)]
)
def test_what_embed_wheel_does_is_stated(
    mr: SimpleNamespace, tmp_path: Path, run: str, embeds: bool | None
) -> None:
    """One that wrote nothing would else pass."""
    given: dict[str, Any] = {"id": "a", "problem": "x", "docs": ["x"], "run": run}
    given |= {"on": ["cli"], "sbom": False}
    if embeds is not None:
        given["embeds"] = embeds
    text = mr.questions.yaml.safe_dump([given])
    (tmp_path / "a.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(mr.load.ScenarioError, match="embeds"):
        mr.load.load(tmp_path)


# -- the values of an SBOM ---------------------------------------------------


@pytest.mark.parametrize(
    ("wanted", "held"),
    [
        ({"purl": "pkg:pypi/demo@1"}, {"software_packageUrl": "pkg:pypi/demo@1"}),
        ({"copyright": "(c) A"}, {"software_copyrightText": "(c) A"}),
        (
            {"hyperparameters": {"parameters": "3"}},
            {"ai_hyperparameter": [{"key": "parameters", "value": "3"}]},
        ),
    ],
    ids=["purl", "copyright", "hyperparameters"],
)
def test_a_value_of_a_package(
    mr: SimpleNamespace, wanted: dict[str, Any], held: dict[str, Any]
) -> None:
    """One that is another or left out is a difference."""
    (key,), (name,) = wanted, held
    # pylint: disable-next=protected-access
    package = mr.check._package
    facts = mr.read.Facts()
    assert not [*package("root", facts, wanted, {**DEMO, **held})]
    for other in (DEMO, {**DEMO, name: [] if key == "hyperparameters" else "x"}):
        found = [one.key for one in package("root", facts, wanted, other)]
        assert found == [f"value:root:{key}"]


def test_the_rule_of_a_concluded_licence(mr: SimpleNamespace) -> None:
    """The claim that names Pitloom, and not the ones it concludes from."""
    facts = mr.read.Facts(elements={"d#P": DEMO})
    claims = [
        ("license", {"asserter": "originator", "rule": "x"}),
        ("license", {"asserter": "sbom-tool", "rule": "sole-statement"}),
        ("version", {"asserter": "sbom-tool", "rule": "y"}),
    ]
    facts.claims = {"d#P": claims}
    # pylint: disable-next=protected-access
    package = mr.check._package
    assert not [*package("root", facts, {"concluded_by": ["sole-statement"]}, DEMO)]
    assert [*package("root", facts, {"concluded_by": ["statements-agree"]}, DEMO)]


def test_the_relationships_are_counted_by_type(mr: SimpleNamespace) -> None:
    """One of another type, one more and one less are each a difference."""
    edges = {
        str(n): {"type": "Relationship", "relationshipType": kind}
        for n, kind in enumerate(["contains", "contains", "dependsOn"])
    }
    facts = mr.read.Facts(elements=edges)

    def found(**wanted: int) -> list[str]:
        scenario = _scenario(mr, relationships=wanted)
        # pylint: disable-next=protected-access
        return [one.key for one in mr.check._relationships(scenario, facts)]

    assert not found(contains=2, dependsOn=1)
    assert found(contains=2) == ["relationship:dependsOn"]
    assert found(contains=1, dependsOn=1) == ["relationship:contains"]
    assert found(contains=2, dependsOn=1, uses=1) == ["relationship:uses"]


ONE, TWO = (hashlib.sha256(text).hexdigest() for text in (b"1", b"2"))


@pytest.mark.parametrize(
    ("kind", "name", "digest", "fine"),
    [
        ("software_File", "demo/a.py", ONE, True),
        ("software_File", "demo/a.py", TWO, False),
        ("software_File", "demo/a.py", "", False),
        ("software_File", "a.py", ONE, True),
        ("software_File", "demo/none.py", ONE, False),
        ("ai_AIPackage", "m", TWO, True),
        ("ai_AIPackage", "m", hashlib.sha256(b"3").hexdigest(), False),
        ("ai_AIPackage", "m", "", True),
    ],
)
def test_a_file_has_the_hash_of_the_file_on_disk(
    mr: SimpleNamespace, kind: str, name: str, digest: str, fine: bool
) -> None:
    """No file is without one."""
    disk = {"demo/demo/a.py": ONE, "demo/b.py": TWO}
    held = [{"algorithm": "sha512", "hashValue": "x"}]
    held += [{"algorithm": "sha256", "hashValue": digest}] if digest else []
    one = {"type": kind, "name": name, "verifiedUsing": held}
    one["software_fileKind"] = "file"
    facts = mr.read.Facts(elements={"F": one})
    assert (not [*mr.graph.on_disk(facts, disk)]) == fine


def test_the_files_on_disk_are_read(mr: SimpleNamespace, tmp_path: Path) -> None:
    """The members of a wheel too; a Git LFS pointer of a checkout has the hash
    it names, one that is shipped or cut has its own."""
    oid = hashlib.sha256(b"x").hexdigest()
    spec = {
        "lfs": {"m.bin": "x"},
        "files": {"a.txt": "1"},
        "wheels": [{"file": "a-1-py3-none-any.whl", "files": {"a/b.py": "2"}}],
    }
    mr.build.make(tmp_path, spec)
    # pylint: disable-next=protected-access
    disk = {way: mr.run._disk(tmp_path, way) for way in (True, False)}
    assert (disk[True]["a.txt"], disk[True]["a/b.py"]) == (ONE, TWO)
    text = hashlib.sha256((tmp_path / "m.bin").read_bytes()).hexdigest()
    assert (disk[True]["m.bin"], disk[False]["m.bin"]) == (oid, text)
    pointer = (tmp_path / "m.bin").read_bytes()
    (tmp_path / "m.bin").write_bytes(pointer[:60])
    # pylint: disable-next=protected-access
    cut = mr.run._disk(tmp_path, True)["m.bin"]
    assert cut == hashlib.sha256(pointer[:60]).hexdigest()


# -- a second run ------------------------------------------------------------


def test_a_second_run_that_differs_is_said(mr: SimpleNamespace) -> None:
    """``None``: the run was made once."""
    found = {}
    for same in (None, True, False):
        run = _run(mr, same=same)
        found[same] = [
            one.key for one in mr.rules.on_run(_scenario(mr, sbom=False), run, [], None)
        ]
    assert found == {None: [], True: [], False: ["rule-repeat"]}


@pytest.mark.parametrize(
    ("second", "same"), [("SBOM", True), ("other", False), (None, False)]
)
def test_the_second_run_is_compared(
    mr: SimpleNamespace, tmp_path: Path, second: str | None, same: bool
) -> None:
    """Byte by byte, made with a moved clock and another order of sets."""
    folder = tmp_path / "cli"
    folder.mkdir()
    (folder / "sbom.json").write_bytes(b"SBOM")
    seen = []

    def start(command: list[str], where: Path, env: dict[str, str]) -> None:
        seen.append((json.loads(command[-1])["clock"] > 0, env["PYTHONHASHSEED"]))
        if second is not None:
            (where / "sbom.json").write_bytes(second.encode())

    with patch.object(mr.run, "_start", autospec=True, side_effect=start):
        # pylint: disable-next=protected-access
        again = mr.run._again(_scenario(mr), folder, {"PYTHONHASHSEED": "0"}, {})
    assert again is same
    assert seen == [(True, "1")]


def test_the_clock_is_moved(scripts_dir: Path) -> None:
    """For both ways to read it, and what it gives is a plain datetime."""
    code = (
        "import time, datetime as d, sys; sys.path.insert(0, sys.argv[1]);"
        "import _mr_stand_in as s; was = time.time(); old = d.datetime.now();"
        "s.move_clock(86400);"
        "from datetime import datetime, timezone;"
        "assert time.time() - was >= 86400;"
        "assert (datetime.now() - old).total_seconds() > 86399;"
        "assert datetime.now(timezone.utc).utcoffset().total_seconds() == 0;"
        "assert datetime.utcnow().tzinfo is None;"
        "assert isinstance(old, datetime) and isinstance(datetime.now(), datetime);"
        "assert not isinstance(1, datetime)"
    )
    folder = str(scripts_dir / "message_review")
    command = [sys.executable, "-W", "ignore", "-c", code, folder]
    done = subprocess.run(command, capture_output=True, check=False)
    assert (done.returncode, done.stderr) == (0, b"")


def test_one_project_and_one_model_are_run_twice(mr: SimpleNamespace) -> None:
    """On the command line, where the creation time can be given."""
    twice = [one for one in mr.load.load() if one.repeat]
    assert {one.words[0] for one in twice} >= {"project", "model"}
    assert all("cli" in one.on for one in twice)


# -- the data and the folders of the review ----------------------------------


@pytest.mark.parametrize(
    ("second", "said"),
    [
        ({"id": "F1", "key": "other"}, "F1"),
        ({"id": "F2", "key": "exit"}, "a cli exit"),
        ({"id": "F2", "key": "other"}, None),
    ],
    ids=["id", "difference", "neither"],
)
def test_a_finding_is_named_once(
    mr: SimpleNamespace,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    second: dict[str, str],
    said: str | None,
) -> None:
    """An id or a difference named twice hides one of the two."""

    def entry(name: str, key: str) -> dict[str, Any]:
        pin = {"scenario": "a", "on": ["cli"], "key": key, "text": "x"}
        words = dict.fromkeys(("title", "kind", "repro", "detail"), "x")
        return {"id": name, **words, "seen": [pin]}

    path = tmp_path / "findings.yaml"
    entries = [entry("F1", "exit"), entry(second["id"], second["key"])]
    path.write_text(mr.questions.yaml.safe_dump(entries), encoding="utf-8")
    if said is None:
        assert len(mr.report.findings(path)) == 2
        return
    with pytest.raises(mr.load.ScenarioError, match=f"named twice: {said}") as raised:
        mr.report.findings(path)
    with patch.object(mr.main, "findings", autospec=True, side_effect=raised.value):
        assert mr.main.main(["--out", str(tmp_path / "o")]) == 2
    assert "named twice" in capsys.readouterr().err


def test_a_folder_of_others_is_left_alone(
    mr: SimpleNamespace, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only a new or empty one, or one the review made, is emptied."""
    out = tmp_path / "out"
    kept = out / "work" / "thesis.txt"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"x")
    (out / "report.md").write_bytes(b"x")
    assert mr.main.main(["--out", str(out)]) == 2
    assert "not made by the review" in capsys.readouterr().err
    with pytest.raises(mr.load.ScenarioError, match="not made by"):
        mr.run.run_all([], out / "work", 1, ("cli",))
    assert kept.read_bytes() == b"x"
    own = tmp_path / "own"
    own.mkdir()
    for _ in range(2):
        mr.run.fresh(own)
        assert [one.name for one in own.iterdir()] == [".message-review"]
        (own / "old.txt").write_bytes(b"x")
