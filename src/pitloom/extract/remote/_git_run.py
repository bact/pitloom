# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run ``git`` for a remote source: no redirect followed, no credential
prompt, no LFS download, a time and an output limit."""

from __future__ import annotations

import contextlib
import logging
import os
import re
import shlex
import subprocess  # nosec B404
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import IO, cast

from pitloom.core.bounded_run import REFUSED_KILL_WAIT_SECONDS
from pitloom.core.child_cwd import child_environ, empty_dir
from pitloom.core.model_extract_limit import MAX_DOWNLOAD_BYTES_KEY
from pitloom.core.process_kill import POSIX, contained, kill_tree
from pitloom.core.program_lookup import path_lookup
from pitloom.core.url_masking import (
    mask_checkout,
    sanitize_url,
    sanitize_url_credentials,
)
from pitloom.extract.remote import git_url
from pitloom.extract.remote._git_credentials import (
    RESET_HELPERS,
    GitCredentials,
    credential_config,
    split_credentials,
)
from pitloom.extract.remote._git_dirs import noted
from pitloom.extract.remote._git_settings import (
    SAFE_CONFIG,
    no_redirect_environment,
    server_url,
)
from pitloom.extract.remote._git_size import SizeCap, tree_bytes
from pitloom.extract.remote._http_errors import remote_error
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.log_masking import masked_lines
from pitloom.logging_config import collapsed, escaped_literal
from pitloom.messages import say_summary, whole_seconds
from pitloom.messages.files import (
    CLONE_LINE,
    GIT_OUTPUT_LINE,
    OVER_CAP,
    Cap,
)
from pitloom.messages.git import (
    GIT_COMMAND,
    GIT_FAILED_LINE,
    GIT_MISSING,
    GIT_MISSING_LINE,
    GIT_REPOSITORY_UNUSABLE,
)
from pitloom.messages.network import (
    DOWNLOAD_FAILED,
    DOWNLOAD_TIMEOUT,
    GIT_NETWORK_FAILED_LINE,
    GIT_TIMEOUT_LINE,
)

log = logging.getLogger(__name__)

#: How git is found.
_which = path_lookup

__all__ = [
    "GIT_TIMEOUT_SECONDS",
    "MAX_OUTPUT_BYTES",
    "GitRunner",
    "is_network_failure",
]

#: Seconds one ``git`` call may take; the calls of one fetch share a deadline.
GIT_TIMEOUT_SECONDS = 600.0

#: Bytes of output one call may produce (a server listing a million refs).
MAX_OUTPUT_BYTES = 8 * 1024 * 1024

_READ_CHUNK = 64 * 1024

#: Seconds between looks at how much a running call has written.
_SIZE_POLL_SECONDS = 0.25

#: The git subcommands that contact the server, so need the credential
#: (``checkout`` of a partial clone fetches the blobs it lacks).
_TALKS_TO_SERVER = frozenset({"clone", "fetch", "ls-remote", "checkout"})

#: Environment variables that point git at another repository, add
#: settings, run another program (``GIT_EXEC_PATH``'s ``git-remote-https``,
#: ``GIT_SSH_COMMAND``, a ``GIT_TEMPLATE_DIR`` hook), turn TLS checks off
#: or move git's output; and those that trace what git sends
#: (``GIT_TRACE_CURL`` writes the ``Authorization`` header, in full with
#: ``GIT_TRACE_REDACT=0``). One set by the caller (a git hook, a debugging
#: shell) must not reach the fetch. Those choosing which of the user's own
#: configuration files git reads (``HOME``, ``GIT_CONFIG_GLOBAL``,
#: ``GIT_CONFIG_SYSTEM``, ``GIT_CONFIG_NOSYSTEM``) stay, as for ``git
#: clone``.
_SCRUBBED_ENV = re.compile(
    r"GIT_(DIR|WORK_TREE|INDEX_FILE|OBJECT_DIRECTORY|NAMESPACE|COMMON_DIR|"
    r"ALTERNATE_OBJECT_DIRECTORIES|CONFIG|CONFIG_COUNT|CONFIG_PARAMETERS|"
    r"CONFIG_KEY_\d+|CONFIG_VALUE_\d+|TRACE\w*|CURL_VERBOSE|REDACT_COOKIES|"
    r"EXEC_PATH|TEMPLATE_DIR|SSH|SSH_COMMAND|SSH_VARIANT|PROXY_COMMAND|"
    r"SSL_NO_VERIFY|REDIRECT_STDIN|REDIRECT_STDOUT|REDIRECT_STDERR)"
)

#: Lines of git's standard error that say what went wrong.
_ERROR_LINE = re.compile(r"(fatal|error|remote): ")

#: The lines of those that git (or curl through it) writes itself; a
#: ``remote:`` line is the server's own text.
_OWN_ERROR_LINE = re.compile(r"(fatal|error): ")

#: What a line of git's says that is not git's own words: a quoted span (a
#: URL, a path, a repository name; a quote after a letter is an apostrophe,
#: ``Couldn't``), a URL and what follows ``remote error:`` (the server's
#: text).
_NOT_GITS_WORDS = re.compile(
    r"(?<![A-Za-z])'[^']*'|[A-Za-z][A-Za-z0-9+.-]*://\S*|remote error:.*",
    re.IGNORECASE,
)

#: What git (through curl) says when the server could not be reached or the
#: transfer broke: a ``download-network-failed``. Any other failure (a
#: repository, ref or sign-in the server refused, an HTTP 4xx answer) is no
#: network failure but a ``git-repository-unusable``. Each is a phrase of
#: curl's, its TLS library's or git's own (a ref name holds no space): a single
#: word such as ``SSL`` would match a repository or branch named for it.
_NETWORK_FAILURE = re.compile(
    r"Could(n't| not) resolve (host|proxy)|Failed to connect|Couldn't connect"
    r"|Connection (refused|reset|timed out)|Operation timed out"
    r"|Network is unreachable|No route to host"
    r"|SSL certificate problem|SSL peer certificate|(SSL|TLS) connect error"
    r"|(Open|Libre|Boring)SSL SSL_|SSL routines|SSL: (no alternative|certificate)"
    r"|gnutls_handshake\(\) failed|server certificate verification failed"
    r"|schannel: |error setting certificate"
    r"|Empty reply from server|transfer closed|Recv failure|Send failure"
    r"|early EOF|unexpected disconnect|Proxy CONNECT aborted"
    r"|RPC failed; curl \d+|RPC failed; HTTP 5\d\d"
    r"|The requested URL returned error: 5\d\d"
    r"|Received HTTP code 5\d\d from proxy"
    r"|CONNECT tunnel failed, response 5\d\d",
    re.IGNORECASE,
)

#: The locale every call runs in: git translates its messages (Git for
#: Windows into the display language), and :func:`is_network_failure` and
#: the callers that read a failure's text read git's English.
_LOCALE = "C"

#: Variables that would choose another language over :data:`_LOCALE`.
_LOCALE_ENV = ("LANGUAGE", "LC_MESSAGES", "LANG")


@dataclass
class GitRunner:
    """Runs ``git`` calls that share one deadline.

    Every call runs with ``http.followRedirects=false`` (redirects are followed
    by hand, each hop checked), git-lfs off (it fetches from an address the
    repository names), no credential prompt (a private repository fails fast)
    and only the allowed transports. A URL without user information is
    fetched with the user's own credential helpers, as ``git clone`` would;
    once one carried user information, every helper and ask-pass program of
    the user's is reset for the runner's calls
    (:mod:`pitloom.extract.remote._git_credentials`).
    """

    seconds: float = field(default_factory=lambda: GIT_TIMEOUT_SECONDS)
    started: float = field(default_factory=time.monotonic)
    #: The most bytes a call that fetches may write below its *watch*
    #: directory; ``None`` for no limit.
    max_bytes: int | None = None
    #: The user information of the URL a call named: later calls of this
    #: runner (a ``fetch`` of the remote ``remote add`` made) need it, and it
    #: is never in an argument (:mod:`pitloom.extract.remote._git_credentials`).
    credentials: GitCredentials | None = None
    #: Whether a URL a call named carried user information (sent or not).
    userinfo_given: bool = False
    #: The URL a call named, without user information: a later ``checkout``
    #: fetches from it.
    server: str | None = None

    def remaining(self) -> float:
        """Seconds left of the shared deadline."""
        return self.seconds - (time.monotonic() - self.started)

    def run(
        self,
        args: list[str],
        what: str,
        *,
        echo: bool = True,
        watch: str | None = None,
    ) -> str:
        """Run ``git`` with *args*; return its standard output. With *watch*
        (a directory the call writes to) and :attr:`max_bytes`, the call is
        stopped once that directory holds more.

        Raises:
            RemoteSourceError: ``git.not-found`` (no ``git``),
                ``git.url-invalid`` (a URL whose user information cannot be
                taken out of the arguments),
                ``git.timeout`` (the deadline passed), ``git.too-large``
                (the cap was passed), ``git.output-too-large`` or
                ``git.clone-failed`` (git failed; the message is its own).
        """
        git = _which("git")
        if git is None:
            raise remote_error("git.not-found", GIT_MISSING, GIT_MISSING_LINE)
        command, sent = self._command(git, args)
        if echo:
            say_summary(
                log,
                GIT_COMMAND,
                command_line=sanitize_url_credentials(
                    shlex.join(map(sanitize_url, command))
                ),
            )
        left = self.remaining()
        if left <= 0:
            raise _timed_out(self.seconds, what)
        cap = None
        if watch is not None and self.max_bytes is not None:
            cap = SizeCap(watch, self.max_bytes)
        status, out, err = _capture(command, left, cap, sent, self.server)
        if cap is not None and (cap.exceeded or tree_bytes(watch or "") > cap.limit):
            reason = Cap(cap.limit, "byte", MAX_DOWNLOAD_BYTES_KEY).reason_values()
            raise RemoteSourceError(
                "git.too-large",
                CLONE_LINE.render({**reason, "command": what}),
                pitloom_code=OVER_CAP.code,
            )
        if status is None:
            raise _timed_out(self.seconds, what)
        if out is None:
            raise RemoteSourceError(
                "git.output-too-large",
                GIT_OUTPUT_LINE.render({"command": what, "size": MAX_OUTPUT_BYTES}),
                pitloom_code=OVER_CAP.code,
            )
        if status != 0:
            raise _failed(what, err, status)
        return out

    def _command(
        self, git: str, args: list[str]
    ) -> tuple[list[str], GitCredentials | None]:
        """The command line of a call of *git* with *args*, their user
        information taken out and kept, and the credentials it sends."""
        plain, found = split_credentials(args)
        self.credentials = found or self.credentials
        self.server = server_url(plain) or self.server
        self.userinfo_given = self.userinfo_given or plain != args
        # Only a call that talks to the server gets the credential, in its
        # helper and its environment: not a hook or helper of a local call.
        sent = self.credentials if _TALKS_TO_SERVER.intersection(plain) else None
        command = [git]
        settings = credential_config(sent, reset=self.userinfo_given)
        for setting in (*SAFE_CONFIG, *settings):
            command += ["-c", setting]
        return command + plain, sent


def _timed_out(seconds: float, what: str) -> RemoteSourceError:
    """``git.timeout``: the shared deadline of *seconds* passed before or
    during the call *what* (``download-timeout``)."""
    return remote_error(
        "git.timeout",
        DOWNLOAD_TIMEOUT,
        GIT_TIMEOUT_LINE,
        command=what,
        duration=whole_seconds(seconds),
    )


def _failed(what: str, err: str, status: int) -> RemoteSourceError:
    """``git.clone-failed`` for the call *what* that exited *status*, git's
    own text in the line (:func:`_failure`): ``download-network-failed``
    when git could not reach the server (:data:`_NETWORK_FAILURE`), else
    ``git-repository-unusable``."""
    text = _failure(err, status)
    if is_network_failure(err):
        return remote_error(
            "git.clone-failed",
            DOWNLOAD_FAILED,
            GIT_NETWORK_FAILED_LINE,
            command=what,
            error=text,
        )
    return remote_error(
        "git.clone-failed",
        GIT_REPOSITORY_UNUSABLE,
        GIT_FAILED_LINE,
        command=what,
        error=text,
    )


def is_network_failure(err: str) -> bool:
    """Whether git's standard error *err* says, in its own words on one of
    its ``fatal:``/``error:`` lines, that the server could not be reached or
    the transfer broke. A ``remote:`` line, and a quoted span, a URL or a
    ``remote error:`` of a line (:data:`_NOT_GITS_WORDS`), are text the
    user or the server chose, never a cause."""
    return any(
        _NETWORK_FAILURE.search(_NOT_GITS_WORDS.sub(" ", line))
        for line in err.splitlines()
        if _OWN_ERROR_LINE.match(line.strip())
    )


def _failure(err: str, status: int) -> str:
    """What git said went wrong, as one line fit for ``ERROR:``: its
    ``fatal:``/``error:``/``remote:`` lines (a server writes the last kind
    itself), without credentials, the temporary path or control characters.

    *err* is masked whole before its lines are picked
    (:func:`~pitloom.log_masking.masked_lines`), so a password holding a
    line break is not cut to the piece on a ``fatal:`` line; what is picked
    is masked again once on one line
    (:func:`~pitloom.logging_config.collapsed`), then escaped: an escaped tab
    (backslash and t) would hide the word boundary a bare token needs."""
    lines = masked_lines(mask_checkout(sanitize_url_credentials(err)))
    picked = [ln.strip() for ln in lines if _ERROR_LINE.match(ln.strip())]
    text = collapsed("; ".join(picked) or " ".join(lines))
    return escaped_literal(text or f"git exited {status}")


def _environment(
    credentials: GitCredentials | None = None,
    *,
    reset: bool = False,
    server: str | None = None,
) -> dict[str, str]:
    """The environment git runs in: the caller's, without what points git
    elsewhere or traces it, with no terminal prompt, no LFS download, only
    the allowed transports and English messages (:data:`_LOCALE`); with
    *reset* (a URL carried user information), no ask-pass program; and no
    redirect of *server*'s followed (:func:`no_redirect_environment`)."""
    env = {k: v for k, v in child_environ().items() if not _SCRUBBED_ENV.fullmatch(k)}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_LFS_SKIP_SMUDGE"] = "1"
    if reset:
        # An empty program is no program: no ask-pass of the caller's runs.
        env["GIT_ASKPASS"] = ""
        env["SSH_ASKPASS"] = ""
    if credentials is not None:
        env.update(credentials.environment())
    env.update(no_redirect_environment(server))
    env["GIT_ALLOW_PROTOCOL"] = ":".join(sorted(git_url.ALLOWED_SCHEMES))
    for name in _LOCALE_ENV:
        env.pop(name, None)
    env["LC_ALL"] = _LOCALE
    return env


def _blocks(stream: IO[bytes] | None) -> Iterator[bytes]:
    """The bytes of *stream*, a pipe ``subprocess.PIPE`` set, to its end."""
    pipe = cast(IO[bytes], stream)
    while block := pipe.read(_READ_CHUNK):
        yield block


def _drain(stream: IO[bytes], keep: list[bytes]) -> None:
    """Read *stream* to its end and close it, keeping the first
    :data:`MAX_OUTPUT_BYTES` bytes: a server cannot fill the disk or memory
    with its messages."""
    kept = 0
    with stream:
        for block in _blocks(stream):
            if kept < MAX_OUTPUT_BYTES:
                keep.append(block[: MAX_OUTPUT_BYTES - kept])
                kept += len(block)


def _watch_size(
    proc: subprocess.Popen[bytes], cap: SizeCap, done: threading.Event
) -> None:
    """Kill *proc* once more than ``cap.limit`` bytes are below ``cap.path``;
    return when *done* is set."""
    while not done.wait(_SIZE_POLL_SECONDS):
        if tree_bytes(cap.path) > cap.limit:
            cap.exceeded = True
            kill_tree(proc)
            return


@contextlib.contextmanager
def _size_watch(proc: subprocess.Popen[bytes], cap: SizeCap | None) -> Iterator[None]:
    """Watch the size of *cap*'s directory while *proc* runs (nothing when
    *cap* is ``None``)."""
    if cap is None:
        yield
        return
    done = threading.Event()
    watcher = threading.Thread(target=_watch_size, args=(proc, cap, done), daemon=True)
    watcher.start()
    try:
        yield
    finally:
        done.set()
        watcher.join()


def _capture(
    command: list[str],
    seconds: float,
    cap: SizeCap | None = None,
    credentials: GitCredentials | None = None,
    server: str | None = None,
) -> tuple[int | None, str | None, str]:
    """Run *command* for at most *seconds*, until it has exited and nothing it
    started holds its output: its exit status (``None`` when killed for
    time), its standard output (``None`` when over
    :data:`MAX_OUTPUT_BYTES`, then killed) and its standard error. With *cap*,
    it is killed when it passes it (``cap.exceeded``). *credentials* go to
    its environment, and no ask-pass program when *command* resets the
    credential helpers (one rule for its settings and its environment);
    *server* is the URL it asks. It runs in an empty directory: the settings
    of a repository in the current one can name a program (a credential
    helper), and are not its."""
    # An argv list, run without a shell.
    with (
        empty_dir() as cwd,
        subprocess.Popen(  # nosec B603
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={
                **_environment(
                    credentials, reset=RESET_HELPERS in command, server=server
                ),
                # Nor a repository that a directory above it is in.
                "GIT_CEILING_DIRECTORIES": os.path.dirname(os.path.realpath(cwd)),
            },
            # Its own process group (Windows: its job), so a kill reaches what
            # git started (git-remote-https holds the pipe open).
            start_new_session=POSIX,
        ) as proc,
        contained(proc),
        noted(proc, cwd),
    ):
        timed_out = threading.Event()

        def expire() -> None:
            timed_out.set()
            kill_tree(proc)

        timer = threading.Timer(seconds, expire)
        err_chunks: list[bytes] = []
        drain = threading.Thread(
            target=_drain, args=(proc.stderr, err_chunks), daemon=True
        )
        chunks: list[bytes] = []
        size = 0
        try:
            # Started inside the try: a Ctrl-C landing in start() must kill git.
            timer.start()
            drain.start()
            with _size_watch(proc, cap):
                for block in _blocks(proc.stdout):
                    size += len(block)
                    if size > MAX_OUTPUT_BYTES:
                        kill_tree(proc)
                        break
                    chunks.append(block)
            # Inside the try: git may close its output and run on. Reaped
            # last: until then its id names no other process to the timer.
            drain.join()
            status = proc.wait()
        except BaseException:  # Ctrl-C must not leave git running
            if drain.ident is not None:
                # Left to the thread that reads it: closing it on the way out
                # would break that read, or wait for it. Asked by ident: after
                # an interrupted join, is_alive() is false on Python 3.10-3.12.
                proc.stderr = None
            kill_tree(proc)
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(REFUSED_KILL_WAIT_SECONDS)
            raise
        finally:
            timer.cancel()
    err = b"".join(err_chunks).decode("utf-8", "replace")
    if timed_out.is_set():
        return None, None, err
    if size > MAX_OUTPUT_BYTES:
        return status, None, err
    return status, b"".join(chunks).decode("utf-8", "replace"), err
