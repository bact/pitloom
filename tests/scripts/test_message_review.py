# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review (``scripts/message_review``): its data, its loader, the
inputs it makes, a run and the eval cases.

See also: ``test_message_review_check.py`` (what is a difference).
"""

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"
GOOD: dict[str, Any] = {
    "id": "a",
    "problem": "One.",
    "docs": ["messages.md"],
    "run": "project demo",
    "on": ["cli"],
    "sbom": False,
}
LINE = {"code": "url-moved", "level": "INFO"}
ROW = ["MIT", "selected", "LICENSE", "declared", "originator"]
CONFLICT = {"field": "license", "candidates": [ROW, ROW]}
MADE: dict[str, Any] = {
    "sbom": True,
    "counts": {"packages": 1},
    "package": {
        "version": None,
        "declared": [],
        "concluded": [],
        "licence_from": [],
        "hashed": True,
    },
}


def _made(**change: Any) -> dict[str, Any]:
    return {**MADE, **change}


def _anchors(page: str) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", (DOCS / page).read_text("utf-8"), re.M)
    texts = (re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", one) for one in headings)
    return {re.sub(r"[^\w\- ]", "", one).lower().replace(" ", "-") for one in texts}


def test_every_scenario_names_a_page_that_is_there(mr: SimpleNamespace) -> None:
    """An expectation is from a page; a page or heading renamed is said."""
    scenarios = mr.load.load()
    assert len(scenarios) > 100
    missing = []
    for one in scenarios:
        for ref in one.docs:
            page, _, anchor = ref.partition("#")
            if not (DOCS / page).is_file() or (anchor and anchor not in _anchors(page)):
                missing.append(f"{one.id}: {ref}")
    assert not missing


def test_findings_and_reasons_are_in_use(mr: SimpleNamespace) -> None:
    """A finding names scenarios that exist, a coverage reason explains a
    code, and every reason of a pair names codes of the catalogue."""
    scenarios = mr.load.load()
    entries = mr.report.findings()
    assert not mr.report.idle_pins(scenarios, entries)
    assert len({entry["id"] for entry in entries}) == len(entries)
    assert not mr.coverage.idle_reasons(scenarios)
    assert all(mr.coverage.uncovered(scenarios).values())
    pairs = mr.rules.PAIRS
    codes = {code for one in pairs["reasons"].values() for code in one["codes"]}
    codes |= {*pairs["always_outcome"], *pairs["always_conflict"]}
    codes |= set(pairs["may_conflict"])
    assert codes <= set(mr.coverage.MESSAGES)


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"lnes": []}, "lnes"),
        ({"docs": []}, "docs"),
        ({"needs": "url-moved"}, "needs"),
        ({"input": {"file": {}}}, "file"),
        ({"lines": [{**LINE, "code": "no-such"}]}, "no such code"),
        ({"lines": [{**LINE, "level": "ERROR"}]}, "no ERROR line"),
        ({"lines": [{**LINE, "has": "the file"}]}, "the file"),
        ({"lines": [{**LINE, "on": ["cl", "library"]}]}, "cl"),
        ({"lines": [{**LINE, "on": ["library"]}]}, "library"),
        ({"on": ["cl", "libary"]}, "cl"),
        ({"stand_in": {"validator": "html page"}}, "html page"),
        ({"on": ["hook"], "run": "model m"}, "hook runs"),
        ({"on": ["action"], "run": "model m"}, "action runs"),
        ({"run": "script s.py"}, "library only"),
        ({"before": []}, "before"),
        ({"holds": ["x"]}, "holds"),
        ({"sbom": True}, "missing"),
        (_made(counts={"file": 1}), "file"),
        (_made(package={**MADE["package"], "licence": []}), "licence"),
        (_made(package={"version": "1"}), "missing"),
        (_made(conflict=[{**CONFLICT, "hold": ["x"]}]), "hold"),
        (
            _made(
                conflict=[
                    {**CONFLICT, "candidates": [ROW, ["MIT", "coexistng", *ROW[2:]]]}
                ]
            ),
            "coexistng",
        ),
        (
            {"questions": [{"ask": "?", "given": ["sbom"], "grade": ["x"]}]},
            "none is made",
        ),
    ],
    ids=(
        "key docs needs input code level has line-surface other-surface surface "
        "stand-in hook action script "
        "before no-sbom unstated counts package licences conflict status "
        "question"
    ).split(),
)
def test_loader_refuses(
    mr: SimpleNamespace, tmp_path: Path, change: dict[str, Any], said: str
) -> None:
    """A scenario that could never be met is refused, not run."""
    path = tmp_path / "a.yaml"
    path.write_text(mr.questions.yaml.safe_dump([GOOD]), encoding="utf-8")
    assert [one.id for one in mr.load.load(tmp_path)] == ["a"]
    good = {**GOOD, **_made(conflict=[CONFLICT], lines=[LINE])}
    path.write_text(mr.questions.yaml.safe_dump([good]), encoding="utf-8")
    assert [one.id for one in mr.load.load(tmp_path)] == ["a"]
    path.write_text(mr.questions.yaml.safe_dump([{**GOOD, **change}]), "utf-8")
    with pytest.raises(mr.load.ScenarioError, match=said):
        mr.load.load(tmp_path)


def test_loader_refuses_an_id_used_twice(mr: SimpleNamespace, tmp_path: Path) -> None:
    """A finding names a scenario by its id, so an id is one scenario."""
    path = tmp_path / "a.yaml"
    path.write_text(mr.questions.yaml.safe_dump([GOOD, GOOD]), encoding="utf-8")
    with pytest.raises(mr.load.ScenarioError, match="used twice"):
        mr.load.load(tmp_path)


MAIN_KEYS: dict[str, object] = {"new": [], "known": {}, "gone": []}


@pytest.mark.parametrize(
    ("args", "judged", "wanted"),
    [
        ([], {}, (0, "NEW=0")),
        ([], {"new": [1]}, (1, "NEW=1")),
        ([], {"gone": ["F1"]}, (1, "GONE=1")),
        (["--only", "none*"], {}, (2, "no scenario matches")),
        (
            ["--only", "clean-wheel", "--surface", "action"],
            {},
            (2, "none of these runs"),
        ),
    ],
    ids=["fine", "new", "gone", "no-scenario", "no-surface"],
)
def test_the_exit_status(
    mr: SimpleNamespace,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    judged: dict[str, Any],
    wanted: tuple[int, str],
) -> None:
    """0 only when something ran and all of it is as expected or named by a
    finding."""
    held = SimpleNamespace(**{**MAIN_KEYS, **judged})
    with (
        patch.object(mr.main, "run_all", autospec=True, return_value=[]),
        patch.object(mr.main, "judge", autospec=True, return_value=held),
        patch.object(mr.main, "write", autospec=True),
    ):
        assert mr.main.main(["--out", str(tmp_path / "o"), *args]) == wanted[0]
    assert wanted[1] in "".join(capsys.readouterr())


def test_a_finding_of_no_run_ends_the_review(
    mr: SimpleNamespace, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One that names a scenario or a surface nobody runs is never shown nor
    gone, so it is refused."""
    pin = {"scenario": "clean-wheel", "on": ["hook"], "key": "exit", "text": "x"}
    entry = {"id": "F1", "seen": [pin]}
    with patch.object(mr.main, "findings", autospec=True, return_value=[entry]):
        assert mr.main.main(["--out", str(tmp_path / "o")]) == 2
    assert "F1: clean-wheel (hook)" in capsys.readouterr().err


def test_inputs_are_the_same_each_time(mr: SimpleNamespace, tmp_path: Path) -> None:
    """Every input but those with a link is made twice, byte for byte."""
    made = 0
    for one in mr.load.load():
        if "links" in one.input:
            continue
        held = []
        for turn in ("1", "2"):
            folder = tmp_path / turn / one.id
            folder.mkdir(parents=True)
            mr.build.make(folder, one.input)
            if mr.build.needs_root(one.input):
                mr.build.write_root_fragment(folder, one.input, "https://a.example#P")
            files = (path for path in sorted(folder.rglob("*")) if path.is_file())
            held.append([(p.relative_to(folder), p.read_bytes()) for p in files])
        assert held[0] == held[1], one.id
        made += bool(held[0])
    assert made > 80


def test_a_run_against_its_expectation(mr: SimpleNamespace, tmp_path: Path) -> None:
    """The command line and the library, each in a process of its own: the
    conflict of a licence and a LICENSE file is said and recorded."""
    scenarios = [one for one in mr.load.load() if one.id == "licence-text-differs"]
    scenarios[0].repeat = True
    runs = mr.run.run_all(scenarios, tmp_path / "work", 2, ("cli", "library"))
    assert [(run.surface, run.same) for run in runs] == [
        ("cli", True),
        ("library", None),
    ]
    judged = mr.report.judge(scenarios, runs, [])
    assert not judged.new
    scenarios[0].conflict = []
    scenarios[0].relationships = {"contains": 2, "dependsOn": 1}
    keys = {one.key for _, _, one in mr.report.judge(scenarios, runs, []).new}
    assert keys == {
        "conflict-unexpected:license",
        "relationship:dependsOn",
        "relationship:hasDeclaredLicense",
    }
    mr.report.write(tmp_path, scenarios, runs, judged, [])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "[license-conflict/license-file]" in report


def test_cases_give_what_the_question_says(
    mr: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A case holds the lines, the SBOM or both, a grading text, and tools
    that only read; it names each file in full, whatever *out* is."""
    monkeypatch.chdir(tmp_path)
    scenario = next(one for one in mr.load.load() if one.id == "several-project")
    run = mr.run.Run("several-project", "cli", 0, "LINES", "", None, "{}", [], [])
    assert mr.questions.write_cases(Path("out"), [scenario], [run]) == 2
    both, alone = sorted((tmp_path / "out").iterdir())
    assert {path.name for path in (both / "given").iterdir()} == {
        "loom-output.txt",
        "sbom.spdx3.json",
    }
    assert [path.name for path in (alone / "given").iterdir()] == ["sbom.spdx3.json"]
    given = both.resolve() / "given"
    asked = mr.load.read_yaml(both / "case.yaml")["execution"]["prompt"]
    assert asked.endswith(
        f" The SBOM is {given / 'sbom.spdx3.json'}. What loom printed is in "
        f"{given / 'loom-output.txt'}."
    )
    case = mr.load.read_yaml(alone / "case.yaml")
    named = (alone / "given" / "sbom.spdx3.json").resolve()
    assert case["execution"]["prompt"].endswith(f" The SBOM is {named}.")
    assert set(case["execution"]["allowed_tools"]) == {"Read", "Glob", "Grep", "Skill"}
    assert scenario.questions[1]["grade"][0] in case["graders"][0]["criteria"]
