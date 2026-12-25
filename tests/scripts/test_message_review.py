# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review (``scripts/message_review``): its data, its loader, the
inputs it makes, a run and the eval cases.

See also: ``test_message_review_check.py`` (what is a difference).
"""

import fnmatch
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"
GOOD: dict[str, Any] = {
    "id": "a",
    "problem": "One.",
    "docs": ["messages.md"],
    "run": "project demo",
    "on": ["cli"],
}


def _anchors(page: str) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", (DOCS / page).read_text("utf-8"), re.M)
    texts = (re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", one) for one in headings)
    return {re.sub(r"[^\w\- ]", "", one).lower().replace(" ", "-") for one in texts}


def test_every_scenario_names_a_page_that_is_there(mr: SimpleNamespace) -> None:
    """An expectation is from a page; a page or heading renamed is said."""
    scenarios = mr.load.load()
    assert len(scenarios) > 100
    missing = []
    for one in (held for held in scenarios if not held.waits):
        for ref in one.docs:
            page, _, anchor = ref.partition("#")
            if not (DOCS / page).is_file() or (anchor and anchor not in _anchors(page)):
                missing.append(f"{one.id}: {ref}")
    assert not missing


def test_findings_and_reasons_are_in_use(mr: SimpleNamespace) -> None:
    """A finding names scenarios that exist, a coverage reason explains a
    code, and every reason of a pair names codes of the catalogue."""
    scenarios = mr.load.load()
    names = {one.id for one in scenarios}
    entries = mr.report.findings()
    seen = [one["scenario"] for entry in entries for one in entry.get("seen", [])]
    assert seen and all(fnmatch.filter(names, one) for one in seen)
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
        ({"lnes": []}, "unknown key"),
        ({"docs": []}, "docs missing"),
        ({"input": {"file": {}}}, "unknown key"),
        ({"lines": [{"code": "no-such", "level": "INFO"}]}, "no such code"),
        ({"lines": [{"code": "url-moved", "level": "ERROR"}]}, "no ERROR line"),
        ({"stand_in": {"validator": "html page"}}, "validator: html page"),
        ({"on": ["hook"], "run": "model m"}, "hook and action"),
        (
            {"exit": 1, "questions": [{"ask": "?", "given": ["sbom"], "grade": []}]},
            "none is made",
        ),
    ],
    ids=["key", "docs", "input", "code", "level", "stand-in", "surface", "question"],
)
def test_loader_refuses(
    mr: SimpleNamespace, tmp_path: Path, change: dict[str, Any], said: str
) -> None:
    """A scenario that could never be met is refused, not run."""
    path = tmp_path / "a.yaml"
    path.write_text(mr.questions.yaml.safe_dump([GOOD]), encoding="utf-8")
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


def test_a_scenario_waits_for_its_code(mr: SimpleNamespace, tmp_path: Path) -> None:
    """One about a code the catalogue does not have is kept and not run; its
    lines are checked once the code is there."""
    line = {"code": "no-such", "level": "ERROR"}
    path = tmp_path / "a.yaml"
    raw = {**GOOD, "needs": "no-such", "lines": [line]}
    path.write_text(mr.questions.yaml.safe_dump([raw]), encoding="utf-8")
    (one,) = mr.load.load(tmp_path)
    assert one.waits
    assert not mr.run.run_all([one], tmp_path / "work", 1, ("cli",))
    path.write_text(
        mr.questions.yaml.safe_dump([{**raw, "needs": "url-moved"}]), encoding="utf-8"
    )
    with pytest.raises(mr.load.ScenarioError, match="no such code"):
        mr.load.load(tmp_path)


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
    runs = mr.run.run_all(scenarios, tmp_path / "work", 2, ("cli", "library"))
    assert [run.surface for run in runs] == ["cli", "library"]
    judged = mr.report.judge(scenarios, runs, [])
    assert not judged.new
    scenarios[0].conflict = []
    keys = {one.key for _, _, one in mr.report.judge(scenarios, runs, []).new}
    assert keys == {"conflict-unexpected:license"}
    mr.report.write(tmp_path, scenarios, runs, judged, [])
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "[license-conflict/license-file]" in report


def test_cases_give_what_the_question_says(mr: SimpleNamespace, tmp_path: Path) -> None:
    """A case holds the lines, the SBOM or both, a grading text, and tools
    that only read."""
    scenario = next(one for one in mr.load.load() if one.id == "several-project")
    run = mr.run.Run("several-project", "cli", 0, "LINES", "", None, "{}", [], [])
    assert mr.questions.write_cases(tmp_path, [scenario], [run]) == 2
    both, alone = sorted(tmp_path.iterdir())
    assert {path.name for path in (both / "given").iterdir()} == {
        "loom-output.txt",
        "sbom.spdx3.json",
    }
    assert [path.name for path in (alone / "given").iterdir()] == ["sbom.spdx3.json"]
    case = mr.load.read_yaml(alone / "case.yaml")
    assert set(case["execution"]["allowed_tools"]) == {"Read", "Glob", "Grep", "Skill"}
    assert scenario.questions[1]["grade"][0] in case["graders"][0]["criteria"]
