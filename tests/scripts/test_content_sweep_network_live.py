# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The content-facts sweep with ``--network``, for real: a Hub model and a
PyPI wheel fetched over the network, this tree against itself. Marked
``network`` (not run by default; the release gate and the live-host
workflow run it). A fetch that failed skips the test, or fails it in
strict mode (``tests/_network.py``).

See also: ``test_content_sweep_network.py`` (the same logic, no network).
"""

from pathlib import Path
from types import ModuleType

import pytest

from tests._network import network_unavailable

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.network
def test_the_sweep_reaches_the_hub_and_pypi_over_the_real_network(
    content_sweep: dict[str, ModuleType],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = tmp_path / "out"
    argv = ["--base", str(REPO), "--head", str(REPO), "--same-tree", "--out", str(out)]
    argv += ["--network", "--only", "network-*", "--jobs", "2"]
    argv += ["--expect-kinds", "digest,count", "--expect-writers", "W5"]
    code = content_sweep["main"].main(argv)
    shown = capsys.readouterr()
    # The hint is printed for a fetch that failed only, never for a run that
    # ended well without what it must show (a failure of the tree);
    # with both in one sweep the test fails.
    refetch = "run the sweep again" in shown.err and "ended well" not in shown.err
    if code == 2 and refetch:
        errors = [x for x in shown.err.splitlines() if x.startswith("ERROR: ")]
        network_unavailable("a fetch of the sweep failed:\n" + "\n".join(errors))
    assert code == 0, shown.err
    assert shown.out == ""
    assert "INFO: writer=W5 base_records=4 base_with_entry=4\n" in shown.err
    assert "network used; fetched PyPI file https://files.pythonhosted.org/" in (
        shown.err
    )
    assert "INFO: changes=0 lost_inputs=0 files_different=0\n" in shown.err
    summary = (out / "summary.md").read_text("utf-8")
    assert "Result: identical" in summary and "## Network" in summary
