# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run record that holds a setting this version does not know, as a
fragment of a later Pitloom does (ruled 2026-12-09: step 9, Q5 C): the merge
adopts it, keeps the setting as written and says one ``INFO:`` line.

See also: test_run_record_forged.py (a malformed record, not adopted).
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_merged_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.assemble.spdx3._run_record import run_statement
from pitloom.assemble.spdx3.run_record_check import unknown_settings
from pitloom.core.run_settings import RUN_SETTING_NAMES
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.fragment_merges import say_settings_unknown
from tests._assembling import ALL_SETTINGS_RUN
from tests.assemble.test_run_record_remerge import _wheel
from tests.extract.conftest import (
    make_hook,
    staged_sbom,
    write_pyproject_with_pitloom_config,
)

pytestmark = pytest.mark.platform  # fragments on disk

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_CODE = "fragment-unsupported/setting"
_Graph = list[dict[str, Any]]


@pytest.fixture(name="graph", scope="module")
def _graph(tmp_path_factory: pytest.TempPathFactory) -> _Graph:
    folder = tmp_path_factory.mktemp("run")
    out = folder / "sbom.json"
    generate_wheel_sbom(_wheel(folder / "demo-1.0-py3-none-any.whl"), output_path=out)
    found: _Graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return found


def _with(graph: _Graph, **settings: str) -> _Graph:
    """*graph*, *settings* added to its run record."""
    out: _Graph = json.loads(json.dumps(graph))
    (record,) = [e for e in out if '"kind":"run"' in e.get("statement", "")]
    statement = json.loads(record["statement"])
    assert not set(settings) & set(statement["setting"])
    statement["setting"].update(settings)
    record["statement"] = json.dumps(statement, sort_keys=True)
    return out


def _write(folder: Path, *graphs: _Graph) -> Path:
    folder.mkdir()
    for index, graph in enumerate(graphs):
        text = json.dumps({"@context": _CONTEXT, "@graph": graph})
        (folder / f"{index}.json").write_text(text, encoding="utf-8")
    return folder


def _statements(sbom: str) -> list[dict[str, Any]]:
    return [
        json.loads(e["statement"])
        for e in json.loads(sbom)["@graph"]
        if '"kind":"run"' in e.get("statement", "")
    ]


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if getattr(r, CODE_ATTR, "") == _CODE
    ]


def test_the_record_is_adopted_and_the_setting_kept_and_said(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    newer = _with(graph, a_new_word="off", a_new_limit="65536 B")
    folder = _write(tmp_path / "m", newer)
    with caplog.at_level(logging.INFO):
        merged = generate_merged_sbom(folder)
    (line,) = _lines(caplog)
    (own,) = [e["spdxId"] for e in newer if '"kind": "run"' in e.get("statement", "")]
    assert line.startswith(f"Merge: FILE=0.json ELEMENT={own}: ")
    assert line.endswith("a_new_limit, a_new_word")
    (found,) = [s for s in _statements(merged) if "a_new_word" in s["setting"]]
    assert found["setting"]["a_new_word"] == "off"
    assert found["setting"]["a_new_limit"] == "65536 B"
    # Its default reaches its run's files, as a known record's does.
    hashed = {
        e["spdxId"]
        for e in graph
        if e["type"] == "software_File" and e.get("verifiedUsing")
    }
    namespace = found["scope"]["namespace"]
    reached = set(found["scope"].get("element", ()))
    assert hashed
    assert all(i in reached or i.startswith(f"{namespace}#") for i in hashed)


def test_the_merged_document_merges_again_with_the_setting(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    first = generate_merged_sbom(_write(tmp_path / "a", _with(graph, new_one="on")))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        again = generate_merged_sbom(
            _write(tmp_path / "b", json.loads(first)["@graph"])
        )
    assert [s for s in _statements(again) if s["setting"].get("new_one") == "on"]
    assert len(_lines(caplog)) == 1


def test_two_values_of_an_unknown_setting_stay_two_records(
    graph: _Graph, tmp_path: Path
) -> None:
    def values(*pair: str) -> list[str]:
        folder = tmp_path / "-".join(pair)
        graphs = [_with(graph, new_one=value) for value in pair]
        found = _statements(generate_merged_sbom(_write(folder, *graphs)))
        return sorted(
            s["setting"]["new_one"] for s in found if "new_one" in s["setting"]
        )

    assert values("off", "on") == ["off", "on"]
    assert values("on", "on") == ["on"]


def test_a_known_record_says_nothing(
    graph: _Graph, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        generate_merged_sbom(_write(tmp_path / "m", graph))
    assert not _lines(caplog)


def test_only_settings_not_of_this_version_are_unknown() -> None:
    statement = run_statement(ALL_SETTINGS_RUN, {})
    assert set(statement["setting"]) == set(RUN_SETTING_NAMES)
    assert not unknown_settings(statement)
    statement["setting"].update(z_one="1", a_one="1")
    assert unknown_settings(statement) == ("a_one", "z_one")


@pytest.mark.parametrize(
    ("count", "said"),
    [
        (1, "1 setting(s) this version does not know: s00"),
        (10, "10 setting(s) this version does not know: s00, s01"),
        (11, "11 setting(s) this version does not know, among them: s00, s01"),
    ],
    ids=["one", "all", "more"],
)
def test_the_line_counts_the_settings_and_names_ten(
    count: int, said: str, caplog: pytest.LogCaptureFixture
) -> None:
    names = tuple(f"s{n:02}" for n in range(count))
    with caplog.at_level(logging.INFO):
        say_settings_unknown(logging.getLogger("pitloom.x"), "a.json", "urn:r", names)
    (line,) = _lines(caplog)
    assert f"kept as written {said}" in line
    assert line.endswith(names[:10][-1])


@pytest.mark.parametrize("surface", ["library", "hook"])
def test_a_project_build_keeps_the_setting_of_its_fragment(
    graph: _Graph,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    surface: str,
) -> None:
    project = _write(tmp_path / "p", _with(graph, new_one="on"))
    write_pyproject_with_pitloom_config(
        project, '[tool.pitloom]\noffline = true\nfragment.files = ["0.json"]\n'
    )
    with caplog.at_level(logging.INFO):
        if surface == "library":
            built = generate_project_sbom(project)
        else:
            hook = make_hook(str(project), {})
            build_data: dict[str, Any] = {}
            hook.initialize("standard", build_data)
            staged = staged_sbom(build_data)
            assert staged is not None
            built = staged.read_text(encoding="utf-8")
            hook.finalize("standard", build_data, "")
    assert [s for s in _statements(built) if s["setting"].get("new_one") == "on"]
    assert len(_lines(caplog)) == 1


def test_loom_merge_says_it_on_stderr(graph: _Graph, tmp_path: Path) -> None:
    folder = _write(tmp_path / "m", _with(graph, a_new_word="off"))
    out = tmp_path / "out.json"
    done = subprocess.run(
        [sys.executable, "-m", "pitloom", "merge", str(folder), "-o", str(out)],
        capture_output=True,
        check=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    said = [
        line
        for line in done.stderr.decode("utf-8").splitlines()
        if line.endswith(f"[{_CODE}]")
    ]
    assert len(said) == 1 and said[0].startswith("INFO: Merge: FILE=")
    assert "a_new_word" in out.read_text(encoding="utf-8")
