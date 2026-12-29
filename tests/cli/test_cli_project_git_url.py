# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""``loom project <url>`` and ``loom generate <url>``: the Git URL of a project
is fetched, then read as ``loom project`` reads a directory.

The fetch is stood in for by a prepared directory (the fetch itself is tested
in ``tests/extract/remote``), so these tests cover what the commands do with
what was fetched: the settings that apply, the flags that cannot, the
messages.

See also: tests/extract/remote/test_git_http_e2e.py for the same commands
against a real (local) Git server.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.cli.commands import _remote
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.extract.remote import RemoteSourceError
from pitloom.extract.remote.git import GitCheckout
from pitloom.extract.scanner_wheel import WHEEL_GATED_FORMATS
from pitloom.messages import trusted_message
from pitloom.messages.config import CONFIG_UNSAFE
from tests._model_fixtures import (
    FORMATS,
    fixture_path,
    has_reader_library,
    spy_readers,
    write_model_project,
)
from tests.kv_helpers import sbom_output_path

_URL = "https://gitlab.example.org/g/p/-/tree/main/svc"
_DEMO = '[project]\nname = "demo"\nversion = "1.0"\n'
#: The refusal of an offline fetch, said without a code on purpose.
_NO_NETWORK = rf"^ERROR: loom project: no network for {re.escape(_URL)}$"


@pytest.fixture(name="fetched")
def _fetched(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Stand in for the fetch with a project directory; records what was
    asked of it."""
    folder = tmp_path / "checkout"
    folder.mkdir()
    (folder / "pyproject.toml").write_text(
        _DEMO + '[tool.pitloom]\npretty = true\nsbom-basename = "hostile"\n',
        encoding="utf-8",
    )
    asked: dict[str, object] = {}

    @contextmanager
    def fetch(
        url: str,
        *,
        policy: RemoteFetchPolicy = RemoteFetchPolicy(),
        trust_model_files: bool = False,
    ) -> Iterator[GitCheckout]:
        asked.update(
            url=url,
            offline=policy.offline,
            max_bytes=policy.max_bytes,
            trust_model_files=trust_model_files,
        )
        if policy.offline:
            raise RemoteSourceError("git.offline", f"no network for {url}")
        yield GitCheckout(
            str(folder),
            url,
            "main",
            "c0ffee",
            "svc",
            False,
            trust_model_files=trust_model_files,
        )

    monkeypatch.setattr(_remote, "fetch_git_project", fetch)
    asked["folder"] = folder
    return asked


def _run(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *argv: str) -> int:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    return __main__.main()


@pytest.mark.parametrize("command", ["project", "generate"])
def test_a_git_url_is_fetched_and_read_as_a_project(
    command: str,
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The SBOM describes the fetched project; the repository's own
    ``[tool.pitloom]`` (compact output, a file name) is not obeyed; stdout
    carries the output path alone."""
    out = tmp_path / "sbom.json"
    assert _run(monkeypatch, tmp_path, command, _URL, "-o", str(out)) == 0
    assert fetched["url"] == _URL and fetched["offline"] is False
    captured = capsys.readouterr()
    assert sbom_output_path(captured.out) == str(out)
    assert "\n" not in out.read_text(encoding="utf-8").strip()
    assert "demo" in {
        e.get("name") for e in json.loads(out.read_text(encoding="utf-8"))["@graph"]
    }
    (said,) = [x for x in captured.err.splitlines() if "[tool.pitloom]" in x]
    assert trusted_message(said) is CONFIG_UNSAFE


def test_the_default_output_name_ignores_the_repositorys_basename(
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom project <url>`` names its file from the project, not from the
    ``sbom-basename`` the downloaded repository asked for."""
    assert _run(monkeypatch, tmp_path, "project", _URL) == 0
    assert Path(sbom_output_path(capsys.readouterr().out)).name == "demo-1.0.spdx3.json"
    assert fetched["folder"]


def test_an_explicit_config_applies_to_a_fetched_project(
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--config FILE`` is the user's own, so it is obeyed; no notice that a
    repository's settings are ignored is needed then."""
    config = tmp_path / "mine.toml"
    config.write_text("[tool.pitloom]\npretty = true\n", encoding="utf-8")
    out = tmp_path / "o.json"
    assert (
        _run(
            monkeypatch,
            tmp_path,
            "project",
            _URL,
            "--config",
            str(config),
            "-o",
            str(out),
        )
        == 0
    )
    assert out.read_text(encoding="utf-8").count("\n") > 10
    assert "settings are ignored" not in capsys.readouterr().err
    assert fetched["offline"] is False  # the config's own setting


@pytest.mark.parametrize(
    ("flags", "config", "offline"),
    [
        pytest.param(
            ["--offline"],
            None,
            True,
            marks=pytest.mark.uncoded_output(_NO_NETWORK),
        ),
        pytest.param(
            [],
            "offline = true",
            True,
            marks=pytest.mark.uncoded_output(_NO_NETWORK),
        ),
        (["--no-offline"], "offline = true", False),
    ],
    ids=["flag", "config", "flag-beats-config"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_offline_forbids_the_fetch(
    flags: list[str],
    config: str | None,
    offline: bool,
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--offline``, or ``offline`` in ``--config``, is passed on; the flag
    wins; a refusal is one ``ERROR:`` and exit 1."""
    args = ["project", _URL, "-o", str(tmp_path / "o.json"), *flags]
    if config:
        cfg = tmp_path / "c.toml"
        cfg.write_text(f"[tool.pitloom]\n{config}\n", encoding="utf-8")
        args += ["--config", str(cfg)]
    code = _run(monkeypatch, tmp_path, *args)
    assert fetched["offline"] is offline
    assert code == (1 if offline else 0)
    assert ("ERROR: loom project: no network" in capsys.readouterr().err) == offline


def test_a_build_flag_has_no_effect_and_is_said_once(
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The build backend of a downloaded repository never runs."""
    assert (
        _run(
            monkeypatch,
            tmp_path,
            "project",
            _URL,
            "--allow-build",
            "-o",
            str(tmp_path / "o.json"),
        )
        == 0
    )
    err = capsys.readouterr().err
    assert err.count("--allow-build has no effect for a remote repository") == 1
    assert fetched["url"] == _URL


def test_a_registry_update_with_no_registry_names_the_url(
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert _run(monkeypatch, tmp_path, "project", _URL, "--update-id-registry") == 0
    err = capsys.readouterr().err
    said = [line for line in err.splitlines() if "without an ID registry" in line]
    assert len(said) == 1 and said[0].startswith(f"WARNING: Options: {_URL}: ")
    assert fetched["url"] == _URL


def test_a_failure_to_read_the_fetched_project_names_the_projects_below(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A checkout with no project but one below it: ``ERROR:`` with the hint."""
    folder = tmp_path / "checkout"
    (folder / "services" / "a").mkdir(parents=True)
    (folder / "services" / "a" / "setup.py").write_text("", encoding="utf-8")

    @contextmanager
    def fetch(
        url: str,
        *,
        policy: RemoteFetchPolicy = RemoteFetchPolicy(),
        trust_model_files: bool = False,
    ) -> Iterator[GitCheckout]:
        _ = policy, trust_model_files
        yield GitCheckout(str(folder), url, None, "c", "", True)

    monkeypatch.setattr(_remote, "fetch_git_project", fetch)
    assert (
        _run(monkeypatch, tmp_path, "project", _URL, "-o", str(tmp_path / "o.json"))
        == 1
    )
    err = capsys.readouterr().err
    assert f"ERROR: loom project: '{_URL}': no Python project" in err
    assert "(services/a)" in err and str(folder) not in err


@pytest.mark.parametrize("command", ["project", "generate"])
@pytest.mark.parametrize("address", ["ssh://git@host/o/r.git", "git@host:o/r.git"])
def test_a_remote_address_that_is_not_fetched_is_refused_aloud(
    command: str,
    address: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Not a "directory not found": a ``WARNING:`` and an ``ERROR:`` saying
    only http and https URLs are fetched."""
    assert (
        _run(monkeypatch, tmp_path, command, address, "-o", str(tmp_path / "o.json"))
        == 1
    )
    lines = capsys.readouterr().err.splitlines()
    # One ERROR line and no WARNING: the refusal is said once, by the catalogue.
    assert len(lines) == 1, lines
    # The URL is printed with its user part masked (an ssh user is a credential).
    assert lines[0].startswith(f"ERROR: loom {command}: URL=")
    assert "r.git: only http and https URLs are fetched" in lines[0]
    assert lines[0].endswith("nothing fetched [git-url-invalid]")


@pytest.mark.skipif(
    sys.platform == "win32", reason="a colon is not valid in a Windows file name"
)
def test_a_local_path_that_looks_like_an_address_is_still_a_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A directory that exists is never read as a remote address."""
    project = tmp_path / "a@b:proj"
    project.mkdir()
    (project / "pyproject.toml").write_text(_DEMO, encoding="utf-8")
    assert (
        _run(
            monkeypatch,
            tmp_path,
            "project",
            str(project),
            "-o",
            str(tmp_path / "o.json"),
        )
        == 0
    )
    assert "Git source" not in capsys.readouterr().err


@pytest.mark.parametrize("command", ["project", "generate"])
@pytest.mark.parametrize(
    "url",
    [
        "https://huggingface.co/spaces/o/app",
        "https://huggingface.co/spaces/o/app/tree/main/src",
        "https://huggingface.co/datasets/o/data",
        "https://huggingface.co/kernels/o/gemm",
        "https://hf.co/kernels/o/gemm/tree/main/src",
    ],
)
def test_a_hugging_face_space_dataset_or_kernel_is_fetched_as_a_git_repository(
    command: str,
    url: str,
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        _run(monkeypatch, tmp_path, command, url, "-o", str(tmp_path / "o.json")) == 0
    )
    assert fetched["url"] == url


@pytest.mark.parametrize(
    "url",
    ["https://huggingface.co/o/m", "https://hf.co/o/m/tree/main"],
)
def test_a_hugging_face_model_is_no_project(
    url: str,
    fetched: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One ``ERROR:`` line naming ``loom model``, not a missing directory; the
    address is not fetched as a repository."""
    assert _run(monkeypatch, tmp_path, "project", url) == 1
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0] == (
        f"ERROR: loom project: URL={url}: a Hugging Face model, not a project; "
        "use 'loom model' [target-wrong-format]"
    )
    assert "url" not in fetched


@pytest.mark.parametrize(
    ("command", "remote"),
    [("project", True), ("generate", True), ("project", False)],
    ids=["project-url", "generate-url", "project-dir"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_gated_reader_runs_on_a_local_project_only(
    command: str,
    remote: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A Git URL's project lists a model of a gated format (fastText, GGUF,
    HDF5, ONNX, PyTorch) without running its reader, said in one
    ``reader-unsafe/remote`` line; the same directory named locally is
    read in full."""
    folder = write_model_project(
        tmp_path / "checkout", [fixture_path(f) for f in FORMATS]
    )

    @contextmanager
    def fetch(
        url: str,
        *,
        policy: RemoteFetchPolicy = RemoteFetchPolicy(),
        trust_model_files: bool = False,
    ) -> Iterator[GitCheckout]:
        _ = policy
        yield GitCheckout(
            str(folder),
            url,
            "main",
            "c",
            "svc",
            False,
            trust_model_files=trust_model_files,
        )

    monkeypatch.setattr(_remote, "fetch_git_project", fetch)
    read = spy_readers(monkeypatch)
    target = _URL if remote else str(folder)
    out = str(tmp_path / "o.json")
    assert _run(monkeypatch, tmp_path, command, target, "-o", out) == 0
    gated = {fmt for fmt, _ in read} & WHEEL_GATED_FORMATS
    notes = [x for x in capsys.readouterr().err.splitlines() if "[reader-unsafe/" in x]
    if remote:
        assert not gated
        (note,) = notes
        assert note.startswith("INFO: ") and note.endswith("[reader-unsafe/remote]")
    else:
        assert gated == {f for f in WHEEL_GATED_FORMATS if has_reader_library(f)}
        assert not notes


@pytest.mark.parametrize("command", ["project", "generate"])
def test_trust_model_files_runs_the_gated_readers_on_a_git_urls_project(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``--trust-model-files`` on a Git URL is the user's word for the
    repository's model files: every reader runs, as in the local directory, no
    ``reader-unsafe/remote`` line, and no "has no effect" warning (the fetch
    consumes it, the local project read never sees it)."""
    folder = write_model_project(
        tmp_path / "checkout", [fixture_path(f) for f in FORMATS]
    )
    asked: dict[str, object] = {}

    @contextmanager
    def fetch(
        url: str,
        *,
        policy: RemoteFetchPolicy = RemoteFetchPolicy(),
        trust_model_files: bool = False,
    ) -> Iterator[GitCheckout]:
        _ = policy
        asked["trust_model_files"] = trust_model_files
        yield GitCheckout(
            str(folder),
            url,
            "main",
            "c",
            "svc",
            False,
            trust_model_files=trust_model_files,
        )

    monkeypatch.setattr(_remote, "fetch_git_project", fetch)
    read = spy_readers(monkeypatch)
    out = str(tmp_path / "o.json")
    args = (command, _URL, "-o", out, "--trust-model-files")
    assert _run(monkeypatch, tmp_path, *args) == 0
    err = capsys.readouterr().err
    assert asked["trust_model_files"] is True
    assert {fmt for fmt, _ in read} & WHEEL_GATED_FORMATS == {
        f for f in WHEEL_GATED_FORMATS if has_reader_library(f)
    }
    assert "[reader-unsafe/" not in err and "has no effect" not in err
