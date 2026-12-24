# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The corpus of the remote-route sweep (``scripts/content_sweep
--remote``), the servers that answer it on ``127.0.0.1``, what a run is
given, the guard that fails a run which connects anywhere else, and what
is made equal between two sweeps.

See also: ``test_content_sweep_remote_main.py`` (the mode),
``tests/_fake_pypi_server.py`` and ``tests/_git_http_server.py`` (the
servers, reused).
"""

import json
import os
import socket
import struct
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

pytestmark = pytest.mark.platform

#: An address of TEST-NET-1 (RFC 5737): the guard refuses it before any
#: packet is sent.
ELSEWHERE = "192.0.2.1"
CASES = {
    "hub-401",
    "hub-403",
    "hub-403-gated",
    "hub-404",
    "hub-404-repo-not-found",
    "hub-card-datasets",
    "hub-dataset-failure",
    "hub-dataset-tags",
    "hub-endpoint-refused",
    "hub-file-over-limit",
    "hub-flag-cap",
    "hub-full",
    "hub-gguf-total",
    "hub-long-description",
    "hub-many-datasets",
    "hub-moved",
    "hub-name-case",
    "hub-no-card",
    "hub-no-sha",
    "hub-offline-variable",
    "hub-relation-tags",
    "hub-timeout",
    "hub-unreadable-answer",
    "hub-url-revision",
    "pypi-invisible-character",
    "pypi-name-spelling",
    "pypi-over-2048",
    "pypi-prerelease",
    "pypi-project-page",
    "pypi-release-page",
    "pypi-sdist-only",
    "pypi-user-information",
    "pypi-version-spelling",
    "pypi-wheel-only",
    "pypi-yanked",
}
GIT_CASES = {"git-model-file", "git-moved", "git-project", "git-tag-folder"}


def _get(url: str, timeout: float = 30.0) -> tuple[int, bytes]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as answer:  # nosec B310
            return int(answer.status), answer.read()
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.read()


# --- the corpus ------------------------------------------------------------


def test_every_case_is_named_and_the_git_cases_need_a_server(
    remote_sweep: dict[str, ModuleType],
) -> None:
    corpus = remote_sweep["_cs_remote_corpus"]
    plain = corpus.build_corpus("")
    assert [case.id for case in plain] == sorted(CASES)
    served = corpus.build_corpus("http://127.0.0.1:9")
    assert [case.id for case in served] == sorted(CASES | GIT_CASES)
    by_id = {case.id: case for case in served}
    assert by_id["git-project"].address == "http://127.0.0.1:9/g/demo"
    assert by_id["git-project"].command == "project"
    assert by_id["git-model-file"].address.endswith(
        "/-/blob/main/models/tiny.safetensors"
    )
    # The real command line where Pitloom has a setting; the driver else.
    real = {case.id for case in served if case.command != "loom"}
    assert real == GIT_CASES | {"hub-endpoint-refused"}
    assert all(c.source == corpus.DRIVER for c in served if c.command == "loom")
    assert corpus.DRIVER.is_file()


def test_the_cases_that_need_more_than_a_target(
    remote_sweep: dict[str, ModuleType],
) -> None:
    corpus = remote_sweep["_cs_remote_corpus"]
    by_id = {case.id: case for case in corpus.build_corpus("")}
    # The time limit is a small configured one, not a wait in the sweep.
    assert by_id["hub-timeout"].env == ((corpus.TIMEOUT_ENV, "0.5"),)
    assert by_id["hub-offline-variable"].env == (("HF_HUB_OFFLINE", "1"),)
    assert by_id["hub-flag-cap"].extra[2:] == ("--max-download-bytes", "64")
    assert by_id["hub-url-revision"].extra[1].endswith("/sweep/full/tree/v1.0")
    assert by_id["pypi-name-spelling"].extra == (
        "wheel",
        "https://pypi.org/project/Flask_SQLAlchemy/3.1.1/",
    )
    assert "user:secret@" in by_id["pypi-user-information"].extra[1]
    assert len(by_id["pypi-over-2048"].extra[1]) > 2048
    assert "demo\u200bwheel" in by_id["pypi-invisible-character"].extra[1]
    assert by_id["pypi-sdist-only"].extra[0] == "project"
    failing = {case.id for case in by_id.values() if case.exit_code}
    assert failing == {
        "hub-404-repo-not-found",
        "pypi-invisible-character",
        "pypi-over-2048",
        "pypi-user-information",
    }
    configs = [(fmt, detail) for _, fmt, detail in corpus.CONFIGS]
    assert sorted(configs) == [
        ("annotation", "full"),
        ("annotation", "minimal"),
        ("comment", "full"),
        ("comment", "minimal"),
    ]


def test_the_model_file_is_synthetic_safetensors(
    remote_sweep: dict[str, ModuleType],
) -> None:
    data = remote_sweep["_cs_remote_git"].safetensors_bytes()
    (size,) = struct.unpack("<Q", data[:8])
    header = json.loads(data[8 : 8 + size])
    assert header["w"] == {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}
    assert data[8 + size :] == bytes(8)


# --- the servers -----------------------------------------------------------


@pytest.mark.loopback
def test_the_hub_and_the_index_answer_on_loopback(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    hub = remote_sweep["_cs_remote_hub"]
    with remote_sweep["_cs_remote_fake"].serving_corpus(tmp_path, False) as servers:
        base = servers.base
        assert base.startswith("http://127.0.0.1:")
        assert servers.git == ""
        # Git's global configuration: an empty file, the same on every OS.
        assert Path(servers.git_config).read_bytes() == b""
        assert Path(servers.git_config).parent == tmp_path
        status, body = _get(f"{base}/api/models/sweep/full")
        assert (status, json.loads(body)["sha"]) == (200, hub.SHA)
        # Another letter case, and a moved model: the Hub's own id.
        assert (
            json.loads(_get(f"{base}/api/models/Sweep/Full")[1])["id"] == "sweep/full"
        )
        moved = json.loads(_get(f"{base}/api/models/sweep/old-name")[1])
        assert moved["id"] == "sweep/new-name"
        assert "sha" not in json.loads(_get(f"{base}/api/models/sweep/no-sha")[1])
        for repo, code in (
            ("secret-401", 401),
            ("secret-403", 403),
            ("gated-403", 403),
            ("missing-404", 404),
            ("unknown-404", 404),
        ):
            assert _get(f"{base}/api/models/sweep/{repo}")[0] == code
        assert _get(f"{base}/api/models/sweep/unreadable") == (200, b"{not json")
        assert _get(f"{base}/api/datasets/org/broken")[0] == 500
        assert json.loads(_get(f"{base}/api/datasets/org/many-20")[1])["sha"] == (
            hub.DATA_SHA
        )
        # A file is read through the redirect the Hub answers with, at the
        # commit stated and at ``main``; a repository with no card has none.
        for revision in (hub.SHA, "main"):
            status, card = _get(f"{base}/sweep/full/resolve/{revision}/README.md")
            assert status == 200
            assert b"https://huggingface.co/datasets/org/data-two" in card
        assert _get(f"{base}/sweep/no-card/resolve/main/README.md")[0] == 404
        assert _get(f"{base}/sweep/no-sha/resolve/main/config.json")[0] == 200
        over = _get(f"{base}/sweep/over-limit/resolve/main/README.md")[1]
        assert len(over) == 1024 * 1024 + 1
        assert _get(f"{base}/datasets/org/data-one/resolve/main/README.md")[0] == 200
        # The index: a name and a version spelled otherwise, a yanked file.
        named = json.loads(_get(f"{base}/pypi/Flask_SQLAlchemy/3.1.1/json")[1])
        assert named["info"]["name"] == "Flask-SQLAlchemy"
        assert _get(f"{base}/pypi/demo-wheel/1.0/json") == _get(
            f"{base}/pypi/demo-wheel/1.0.0/json"
        )
        latest = json.loads(_get(f"{base}/pypi/demo-wheel/json")[1])
        assert latest["info"]["version"] == "1.0.0"
        assert len(latest["urls"]) == 2
        yanked = json.loads(_get(f"{base}/pypi/demo-yanked/2.0.0/json")[1])
        assert yanked["urls"][0]["yanked"] is True
        sdist = json.loads(_get(f"{base}/pypi/demo/1.0.0/json")[1])
        assert [u["packagetype"] for u in sdist["urls"]] == ["sdist"]
        assert _get(sdist["urls"][0]["url"])[0] == 200


@pytest.mark.loopback
def test_the_silent_route_never_answers(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    with remote_sweep["_cs_remote_fake"].serving_corpus(tmp_path, False) as servers:
        with pytest.raises((TimeoutError, urllib.error.URLError)):
            _get(f"{servers.base}/api/models/sweep/silent", timeout=0.3)


@pytest.mark.loopback
def test_without_git_the_git_server_is_left_out(
    remote_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = remote_sweep["_cs_remote_fake"]
    monkeypatch.setattr(fake, "git_available", lambda: False)
    with fake.serving_corpus(tmp_path) as servers:
        assert servers.git == ""
    assert not (tmp_path / "git").exists()


def _heads(base: str, repo: str) -> str:
    done = subprocess.run(  # nosec B603 B607
        ["git", "ls-remote", "--heads", f"{base}/{repo}.git"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        check=True,
    )
    return done.stdout.decode("ascii")


@pytest.mark.loopback
def test_the_git_repositories_are_made_at_run_time_with_fixed_commits(
    remote_sweep: dict[str, ModuleType],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    git = remote_sweep["_cs_remote_git"]
    if not git.git_available():
        pytest.skip("git or its http-backend is not installed")
    monkeypatch.setenv("GIT_AUTHOR_DATE", "1700000000 +0000")
    monkeypatch.delenv("GIT_COMMITTER_DATE", raising=False)
    seen = []
    for stage in (tmp_path / "one", tmp_path / "two"):
        with remote_sweep["_cs_remote_fake"].serving_corpus(stage) as servers:
            assert servers.git.startswith("http://127.0.0.1:")
            assert servers.git != servers.base
            seen.append([_heads(servers.git, repo) for repo in git.REPOS])
    # The same commit ids in two folders at two times: nothing of the
    # clock or the path is in them.
    assert seen[0] == seen[1]
    assert all("refs/heads/main" in heads for heads in seen[0])
    # The dates of the caller are put back as they were.
    assert os.environ["GIT_AUTHOR_DATE"] == "1700000000 +0000"
    assert "GIT_COMMITTER_DATE" not in os.environ


# --- what a run is given, and what is made equal ---------------------------


def test_the_environment_of_a_loopback_run(remote_sweep: dict[str, ModuleType]) -> None:
    env_of = remote_sweep["_cs_remote_env"]
    servers = env_of.Servers("http://127.0.0.1:4321", "")
    given = {
        "PATH": "/bin",
        "HF_HUB_OFFLINE": "1",
        "HF_TOKEN": "hf_secret",
        "HUGGING_FACE_HUB_TOKEN": "hf_secret",
        "https_proxy": "http://proxy:1",
        "ALL_PROXY": "http://proxy:1",
        "LICENCE_SWEEP_NETGUARD": "net.log",
    }
    env = env_of.loopback_env(given, servers)
    assert env["PATH"] == "/bin"
    assert env["LICENCE_SWEEP_NETGUARD"] == "net.log"
    assert env["LICENCE_SWEEP_NETGUARD_ALLOW"] == "127.0.0.1"
    assert env["HF_ENDPOINT"] == env["CONTENT_SWEEP_REMOTE_BASE"] == servers.base
    assert env["HF_HUB_DISABLE_IMPLICIT_TOKEN"] == "1"
    assert env["no_proxy"] == env["NO_PROXY"] == "*"
    # No Git configuration of the user's or of the system's is read.
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull
    given_file = env_of.Servers(servers.base, "", "empty.gitconfig")
    assert env_of.loopback_env({}, given_file)["GIT_CONFIG_GLOBAL"] == "empty.gitconfig"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    dropped = ("HF_HUB_OFFLINE", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "https_proxy")
    assert not [name for name in (*dropped, "ALL_PROXY") if name in env]
    assert "hf_secret" not in json.dumps(env)


def test_only_the_ports_are_made_equal(remote_sweep: dict[str, ModuleType]) -> None:
    env_of = remote_sweep["_cs_remote_env"]
    both = env_of.Servers("http://127.0.0.1:4321", "http://127.0.0.1:8765")
    assert env_of.masks(both) == [
        ("127.0.0.1:4321", "127.0.0.1:<port>"),
        ("127.0.0.1%3A4321", "127.0.0.1%3A<port>"),
        ("127.0.0.1:8765", "127.0.0.1:<git-port>"),
        ("127.0.0.1%3A8765", "127.0.0.1%3A<git-port>"),
    ]
    assert len(env_of.masks(env_of.Servers("http://127.0.0.1:4321", ""))) == 2


def _saved(remote_sweep: dict[str, ModuleType], tmp_path: Path, port: int) -> bytes:
    """What a run that prints its server's address saves, the server at
    *port*."""
    run = remote_sweep["_cs_run"]
    tree = sys.modules["_sweep_run"].Tree("base", tmp_path / "tree")
    script = tmp_path / "say.py"
    script.write_bytes(
        b"import os, sys\n"
        b"base = os.environ['HF_ENDPOINT']\n"
        b"said = base + ' ' + base.replace(':', '%3A') + ' 4321 2026\\n'\n"
        # Bytes: text-mode stdout writes CRLF on Windows.
        b"sys.stdout.buffer.write(said.encode('ascii'))\n"
    )
    case = remote_sweep["_cs_corpus"].Case("say", "loom", script, configured=False)
    servers = remote_sweep["_cs_remote_env"].Servers(f"http://127.0.0.1:{port}", "")
    where = tmp_path / f"out-{port}"
    setting = run.Setting(where, where, tmp_path, 1, 120, False, (), servers)
    return bytes(run.run_one(tree, (case, "default", "say/default"), setting).stdout)


def test_two_sweeps_on_two_ports_save_the_same_bytes(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    (tmp_path / "tree" / "src").mkdir(parents=True)
    one = _saved(remote_sweep, tmp_path, 50001)
    two = _saved(remote_sweep, tmp_path, 50002)
    assert one == two
    # The port and nothing else: the other numbers stay as written.
    assert one.split() == [
        b"http://127.0.0.1:<port>",
        b"http%3A//127.0.0.1%3A<port>",
        b"4321",
        b"2026",
    ]


# --- the guard -------------------------------------------------------------

_CONNECT = """
import socket, sys
port = int(sys.argv[1])
socket.create_connection(("127.0.0.1", port)).close()
s = socket.socket(); s.connect(("127.0.0.1", port)); s.close()
socket.getaddrinfo("127.0.0.1", port)
for call in (
    lambda: socket.create_connection((sys.argv[2], 9), 1),
    lambda: socket.socket().connect((sys.argv[2], 9)),
    lambda: socket.socket().connect_ex((sys.argv[2], 9)),
    lambda: socket.getaddrinfo("example.invalid", 80),
    lambda: socket.getaddrinfo(b"localhost", 80),
    lambda: socket.getaddrinfo(),
):
    try:
        call()
    except OSError as error:
        assert "NETGUARD" in str(error), error
    else:
        raise SystemExit("not blocked")
"""


def _listening() -> socket.socket:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(4)
    return server


def _loopback_env(
    remote_sweep: dict[str, ModuleType], tmp_path: Path, log: Path
) -> dict[str, str]:
    child = sys.modules["_sweep_run"]
    env = child.child_env(child.Tree("base", tmp_path), log)
    servers = remote_sweep["_cs_remote_env"].Servers("http://127.0.0.1:1", "")
    return dict(remote_sweep["_cs_remote_env"].loopback_env(env, servers))


@pytest.mark.loopback
def test_the_guard_lets_loopback_through_and_names_any_other_host(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    log = tmp_path / "net.log"
    with _listening() as server:
        done = subprocess.run(  # nosec B603
            [sys.executable, "-c", _CONNECT, str(server.getsockname()[1]), ELSEWHERE],
            env=_loopback_env(remote_sweep, tmp_path, log),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=120,
            check=False,
        )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert log.read_bytes().decode("ascii").splitlines() == [
        f"create_connection {ELSEWHERE}",
        f"connect {ELSEWHERE}",
        f"connect_ex {ELSEWHERE}",
        "getaddrinfo example.invalid",
        # A name for this machine is not the address let through.
        "getaddrinfo localhost",
        "getaddrinfo ?",
    ]
    guard = remote_sweep["_cs_remote_env"].require_loopback_only
    with pytest.raises(Exception, match="tried to connect off 127.0.0.1") as caught:
        guard("case/config: head", log)
    assert f"connect {ELSEWHERE}; connect_ex {ELSEWHERE}" in str(caught.value)
    assert str(caught.value).startswith("case/config: head: ")


def test_no_refusal_noted_is_no_failure(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    guard = remote_sweep["_cs_remote_env"].require_loopback_only
    guard("run", tmp_path / "absent.log")
    (tmp_path / "empty.log").write_bytes(b"")
    guard("run", tmp_path / "empty.log")


def _run_script(
    remote_sweep: dict[str, ModuleType], tmp_path: Path, body: bytes, port: int
) -> Any:
    run = remote_sweep["_cs_run"]
    (tmp_path / "tree" / "src").mkdir(parents=True)
    tree = sys.modules["_sweep_run"].Tree("head", tmp_path / "tree")
    script = tmp_path / "connect.py"
    script.write_bytes(body)
    case = remote_sweep["_cs_corpus"].Case("reach", "loom", script, configured=False)
    servers = remote_sweep["_cs_remote_env"].Servers(f"http://127.0.0.1:{port}", "")
    out = tmp_path / "out"
    setting = run.Setting(out, out, tmp_path, 1, 120, False, (), servers)
    return run.run_one(tree, (case, "default", "reach/default"), setting)


@pytest.mark.loopback
def test_a_run_that_connects_off_loopback_fails_the_sweep(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    # The run itself ends well: it caught the refusal, as a library would.
    body = (
        b"import socket\n"
        b"try:\n"
        b"    socket.create_connection(('" + ELSEWHERE.encode("ascii") + b"', 9), 1)\n"
        b"except OSError:\n"
        b"    pass\n"
    )
    with pytest.raises(Exception, match="tried to connect off 127.0.0.1") as caught:
        _run_script(remote_sweep, tmp_path, body, 1)
    assert "reach/default: head: tried to connect off 127.0.0.1: " in str(caught.value)
    assert f"create_connection {ELSEWHERE}" in str(caught.value)
    assert type(caught.value).__name__ == "SweepError"


@pytest.mark.loopback
def test_a_run_that_connects_to_loopback_only_is_kept(
    remote_sweep: dict[str, ModuleType], tmp_path: Path
) -> None:
    body = (
        b"import os, socket, sys\n"
        b"port = int(os.environ['HF_ENDPOINT'].rsplit(':', 1)[1])\n"
        b"socket.create_connection(('127.0.0.1', port)).close()\n"
        # Bytes: text-mode stdout writes CRLF on Windows.
        b"sys.stdout.buffer.write(b'reached\\n')\n"
    )
    with _listening() as server:
        files = _run_script(remote_sweep, tmp_path, body, server.getsockname()[1])
    assert (files.exit_code, files.stdout) == (0, b"reached\n")
