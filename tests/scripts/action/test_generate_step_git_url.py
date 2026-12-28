# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The "Generate SBOM" step of ``action.yml`` given a Git URL, with the real
``loom``: what the step's log and its annotations say of a redirect from
``https`` to ``http`` and of a branch in the query.

The repository is on a smart-HTTP server of this machine; the redirect's
``https`` side is that server too, asked without TLS.

See also: tests/scripts/action/test_generate_step.py (the step with a stub
``loom``), tests/extract/test_redirects.py (the redirect on the other
surfaces).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests._git_http_server import make_repo, serve_git
from tests._git_say_repos import SERVER_MARKS
from tests.scripts.action._generate_step_shared import _Result

# pylint: disable-next=unused-import,useless-import-alias
from tests.scripts.action._generate_step_shared import (  # noqa: F401
    generate_fixture as generate_fixture,
)

if TYPE_CHECKING:
    from tests.scripts.action.conftest import StubBin

pytestmark = SERVER_MARKS

#: ``loom``, its ``https`` requests sent without TLS.
_LOOM = """\
import http.client, sys, urllib.request
urllib.request.HTTPSHandler.https_open = (
    lambda self, req: self.do_open(http.client.HTTPConnection, req)
)
from pitloom.__main__ import main
sys.exit(main())
"""


def _project(name: str) -> dict[str, str]:
    return {"pyproject.toml": f'[project]\nname = "{name}"\nversion = "1.0"\n'}


@pytest.fixture(name="step")
def _step(
    generate: Callable[..., _Result], stub_bin: StubBin, tmp_path: Path
) -> Callable[..., _Result]:
    """The step with the real ``loom`` and ``git``."""
    script = tmp_path / "loom.py"
    script.write_text(_LOOM, encoding="utf-8")
    stub_bin.link("git")
    stub_bin.add("loom", f'exec "{sys.executable}" "{script}" "$@"\n')

    def run(**env: str) -> _Result:
        return generate(PYTHONPATH=":".join(sys.path), PL_OUTPUT="x.json", **env)

    return run


@pytest.mark.parametrize("name", ["PL_PROJECT_PATH", "PL_MODEL"])
def test_a_redirect_from_https_to_http_is_one_warning_annotation(
    step: Callable[..., _Result], tmp_path: Path, name: str
) -> None:
    """Said once in the log and once as an annotation, the credentials of
    the URL and of the redirect in neither."""
    files = _project("demo") | {"m.bin": "x"}
    make_repo(tmp_path / "git", "g/p", {"main": files})
    moved = {"/g/x": "http://bob:hunter22@{host}/g/p.git"}
    with serve_git(tmp_path / "git", moved=moved) as base:
        host = base.removeprefix("http://")
        result = step(**{name: f"https://al:s3cretpw@{host}/g/x"})
    lines = result.output.splitlines()
    log = [line for line in lines if not line.startswith("::add-mask::")]
    assert "hunter22" not in "\n".join(log) and "s3cretpw" not in "\n".join(log)
    said = [line for line in log if "[url-moved" in line]
    text = f"Git source: URL=https://***:***@{host}/g/x: redirects from https to http, "
    assert [line.partition(text)[0] for line in said] == ["WARNING: ", "::warning::"]
    assert all(line.endswith(" [url-moved/downgrade]") for line in said)
    assert "could not be checked" not in result.output


@pytest.mark.parametrize(("query", "name"), [("", "on-main"), ("/?h=dev", "on-dev")])
def test_the_branch_of_a_summary_page_is_the_one_read(
    step: Callable[..., _Result], tmp_path: Path, query: str, name: str
) -> None:
    trees = {b: _project(f"on-{b}") for b in ("main", "dev")}
    make_repo(tmp_path / "git", "g/p", trees)
    with serve_git(tmp_path / "git") as base:
        result = step(PL_PROJECT_PATH=f"{base}/g/p.git{query}")
    assert result.returncode == 0, result.output
    sbom = json.loads((tmp_path / "work" / "x.json").read_text("utf-8"))
    names = {e.get("name") for e in sbom["@graph"] if "Package" in str(e.get("type"))}
    assert name in names and len(names & {"on-main", "on-dev"}) == 1
    notices = [
        line
        for line in result.output.splitlines()
        if line.startswith("::notice::")
        and line.endswith("[target-ambiguous/git-page]")
    ]
    assert [", branch dev [" in line for line in notices] == ([True] if query else [])
