# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run Cisco's Model Provenance Kit on a local model folder
(``--provenance-scan``, the ``provenance_scan`` argument): an explicit
opt-in that no ``[tool.pitloom]`` key turns on.

Never passed: ``--trust-remote-code`` (and ``PROVENANCEKIT_TRUST_REMOTE_CODE``
is set to ``false``); never run: ``download-deepsignals-fingerprint`` or
any other subcommand than ``scan`` and ``compare`` (:data:`SUBCOMMANDS`).

The kit must be there when it is asked for. The command stops before any
model is read (:meth:`KitRunner.create`) when: none is on ``PATH``
(``provenance-kit-missing``); the named one is no file
(``input-not-found``); it is a file not run
(``provenance-scan-unusable/kit-command``,
:func:`pitloom.enrich.provenance_kit._kit_executable.executable_refusal`);
or the system will not start it (``provenance-scan-unusable/start``:
started once with ``--help`` and stopped at once as the runner is made,
:mod:`._kit_start`; a later run the system will not start is the same
error). A kit of a version outside the supported range runs, said once
(``provenance-kit-unsupported``) and noted on each claim. Per model folder:

- ``provenancekit scan --json --cache-dir <dir> -- <folder>``, once;
- ``provenancekit compare --json --cache-dir <dir> -- <folder> <base>``,
  once, when the model declares a base model that is a Hugging Face model
  id, unless offline or ``HF_ENDPOINT`` is refused.

The folder is passed as an absolute path, checked first to be a directory
holding a regular ``config.json`` (the kit takes a path that is not there
for a Hub id, and looks it up). A base model is passed only as a Hub id the
strict grammar accepts (:func:`pitloom.core.hub_repo_id.is_hub_repo_id`:
no leading ``-``, no ``..``, no ``:``, no white space): a model card is
attacker text, and an id can then be no option, path or URL. The kit loads
the model's weights, and it contacts the Hugging Face Hub for a Hub id (it
may download the base model's weights) and for a model's Hub metadata;
offline (``--offline``), or with an ``HF_ENDPOINT`` Pitloom's own Hub route
refuses (said once, ``url-unsafe/hf-endpoint``; not passed on), Pitloom
passes it no Hub id and sets ``HF_HUB_OFFLINE=1`` and
``TRANSFORMERS_OFFLINE=1`` (:mod:`._kit_env`).

Each run is started (:func:`._kit_start.kit_process`: a start the
system refuses stops the command; the process is stopped however the run
ends, an interrupt included) and bounded
(:func:`~pitloom.core.bounded_run.capture_started`: a failure after the
start is a warning): its own process group, a wall-clock limit
(``--provenance-scan-timeout``, 600 s by default), standard output capped at
the report reader's cap, standard error drained keeping its last bytes,
where a failing kit says why; the group is killed on a breach, said once,
and a kill the system refuses is waited for a bounded time, then said
(the run is left). It runs in an environment of a few variables
(:mod:`._kit_env`), in an empty working directory of a private temporary
directory that also holds its cache and temporary files, removed after it
(also after a kill, within a bounded time). Everything the kit writes is
another program's text: its standard output is read as a report
(:func:`~._report.read_report`), within a cap; its standard error is never
read for a decision: relayed after :data:`_STDERR_PREFIX`, a partial first
line of a cut tail dropped, its ANSI sequences taken out, one line each,
credentials masked, escaped, cut, at most :data:`_STDERR_LINES` lines (a
``WARNING`` for a failed run, ``DEBUG`` otherwise).

See also: :mod:`pitloom.enrich.provenance_kit._kit_executable` (the kit's
executable), :mod:`pitloom.enrich.provenance_kit._enricher` (which writes
what a run found) and :mod:`pitloom.enrich.provenance_kit._kit_version`
(the kit's version).
"""

from __future__ import annotations

import logging
import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.bounded_run import NotStopped, capture_started
from pitloom.core.hub_repo_id import is_hub_repo_id
from pitloom.core.kit_report import KitReport
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.terminal_text import terminal_text
from pitloom.enrich.provenance_kit._kit_env import kit_environment, refused_endpoint
from pitloom.enrich.provenance_kit._kit_executable import KIT_PROGRAM, find_kit
from pitloom.enrich.provenance_kit._kit_reference import reference_set
from pitloom.enrich.provenance_kit._kit_start import (
    PROBE_ARGUMENT,
    kit_process,
    probe_kit,
    run_dirs,
)
from pitloom.enrich.provenance_kit._kit_version import (
    kit_version,
    warn_if_unsupported,
)
from pitloom.enrich.provenance_kit._report import (
    PROVENANCE_REPORT_CAP,
    PROVENANCE_REPORT_MAX_BYTES,
    read_report,
)
from pitloom.log_masking import masked_lines
from pitloom.logging_config import one_line
from pitloom.messages import RELAY_EXTRA, emit, url_text
from pitloom.messages.files import warn_over_cap
from pitloom.messages.network import ENDPOINT_REFUSED
from pitloom.messages.provenance_kit import (
    say_kit_command,
    warn_not_compared,
    warn_not_scanned,
    warn_scan_broken,
    warn_scan_empty,
    warn_scan_exit,
    warn_scan_not_stopped,
    warn_scan_timeout,
)

__all__ = ["SUBCOMMANDS", "KitRunner", "RunResult"]

log = logging.getLogger(__name__)

#: The only subcommands of the kit ever run.
SUBCOMMANDS: Final = ("scan", "compare")

#: Why a run gave no report, as a source outcome's ``Note`` says it: fixed
#: words, never text of the kit's.
FAILED_TIMEOUT: Final = "stopped at the time limit"
FAILED_OVER_CAP: Final = "output over the cap"
FAILED_EXIT: Final = "exited with an error status"
FAILED_EMPTY: Final = "empty output"
FAILED_BROKEN: Final = "run broke off"
FAILED_NOT_STOPPED: Final = "left running after its kill"
FAILED_NO_REPORT: Final = "output is no report"

#: The weight formats the kit reads (safetensors, ``torch.save``).
_READ_FORMATS: Final = frozenset({AiModelFormat.SAFETENSORS, AiModelFormat.PYTORCH})
#: The file a folder the kit reads holds.
_CONFIG_NAME: Final = "config.json"

#: Bytes of a run's standard error kept, its last ones (the rest is drained
#: and counted).
_STDERR_KEEP: Final = 64 * 1024
#: What each relayed line of the kit's standard error starts with.
_STDERR_PREFIX = "provenancekit: "
#: Characters of one relayed line, and lines relayed, of a run.
_STDERR_LINE_CHARS = 300
_STDERR_LINES: Final = 20

#: Why a model is not scanned, or a base model not compared.
_NO_FOLDER: Final = "it has no local directory (the kit reads a model directory)"
_NOT_READ: Final = "the kit reads safetensors and PyTorch weights only, not {format}"
_NO_CONFIG: Final = (
    "no config.json beside the model file (the kit reads a Hugging Face-style "
    "directory)"
)
_OFFLINE: Final = "offline mode is on, and the kit would fetch it from the Hub"
_ENDPOINT_NOT_USED: Final = (
    "HF_ENDPOINT is not used ({why}), and the kit would fetch it from the Hub"
)
_NOT_HUB_ID: Final = "not a Hugging Face model id"


@dataclass(frozen=True)
class _Run:
    """One run of the kit: its subcommand, the model folder (absolute) and,
    for ``compare``, the base model's Hub id."""

    kind: str
    folder: str
    base: str | None = None

    @property
    def operands(self) -> tuple[str, ...]:
        return (self.folder,) if self.base is None else (self.folder, self.base)

    def shown(self) -> str:
        """The run as messages name it."""
        return " ".join((KIT_PROGRAM, self.kind, *self.operands))


def _relay_stderr_line(line: str, level: int) -> None:
    """Say *line*, one line the kit wrote to its standard error, at *level*
    after :data:`_STDERR_PREFIX`, the record's kind a relay."""
    # The prefix is a constant, the text a %s argument: the shape the
    # message inventory reads as a prefixed relay.
    # pylint: disable-next=logging-not-lazy
    log.log(
        level,
        _STDERR_PREFIX + "%s",
        one_line(line, _STDERR_LINE_CHARS),
        extra=RELAY_EXTRA,
    )


def _whole_lines(raw: bytes, dropped: int) -> bytes:
    """*raw*, the last bytes of a standard error whose first *dropped* bytes
    were not kept, from its first whole line: a line cut at its start (a
    credential its masking would no longer know) is not relayed."""
    if not dropped:
        return raw
    _, newline, rest = raw.partition(b"\n")
    return rest if newline else b""


def _relay_stderr(raw: bytes, level: int) -> None:
    """Relay the last :data:`_STDERR_LINES` lines of *raw* not blank once
    their terminal sequences are out; masked whole first
    (:func:`~pitloom.log_masking.masked_lines`)."""
    lines = [terminal_text(ln) for ln in masked_lines(raw.decode("utf-8", "replace"))]
    shown = [ln for ln in lines if ln][-_STDERR_LINES:]
    for line in shown:
        _relay_stderr_line(line, level)


@dataclass(frozen=True)
class RunResult:
    """What one run of the kit gave.

    Attributes:
        kind: The subcommand run (:data:`SUBCOMMANDS`).
        base: For ``compare``, the base model's Hub id it was run against.
        report: The report read; ``None`` when the run gave none.
        failure: Why it gave none, in fixed words (``FAILED_*``).
    """

    kind: str
    base: str | None = None
    report: KitReport | None = None
    failure: str | None = None


@dataclass
# pylint: disable-next=too-many-instance-attributes
class KitRunner:
    """Runs the kit for each model of a command, each folder and base once.
    One per command (one for every wheel of an embed batch), made before
    any model is read (:meth:`create`), so a kit that is not there stops
    the command before any work.

    Attributes:
        options: The scan's options (command, time limit).
        offline: The run's resolved offline mode.
        executable: The kit's executable, as an absolute path.
        version: The kit's version, read from its installation; ``None``
            when it cannot be told.
        unsupported: Whether *version* is outside the range Pitloom
            supports, or cannot be told or compared.
        reference: What identifies the kit's reference set
            (:func:`._kit_reference.reference_set`); ``None`` when the
            kit's version does, or nothing can be told.
        endpoint_refusal: Why the ``HF_ENDPOINT`` the kit would get is not
            used, when Pitloom's own Hub check refuses it (then no Hub id
            is passed and the run is offline for the kit); ``None`` when
            it is unset or accepted, or offline.
        leading: Arguments between the executable and the subcommand: none
            for the kit's own executable. Internal: a test runs a fake
            kit's script through an interpreter with it, where one file
            cannot be the fake (Windows runs an ``.exe`` only).
    """

    options: ProvenanceScanOptions
    offline: bool
    executable: str
    version: str | None = None
    unsupported: bool = False
    reference: str | None = None
    endpoint_refusal: str | None = None
    leading: tuple[str, ...] = ()
    _done: dict[_Run, RunResult] = field(default_factory=dict)

    @classmethod
    def create(cls, options: ProvenanceScanOptions, *, offline: bool) -> KitRunner:
        """The runner of *options*: its executable found, its version read
        and checked (one outside the supported range, or one that cannot be
        told, is one ``WARNING:``, ``provenance-kit-unsupported``), its
        reference set identified and, not *offline*, ``HF_ENDPOINT``
        checked as Pitloom's own Hub route checks it (a refused one said
        once, ``url-unsafe/hf-endpoint``, unless it is blank).

        Once found, before its version is read, the executable is started
        and stopped at once (:func:`._kit_start.probe_kit`), so a kit the
        system will not start stops the command whether or not a model is
        scanned.

        Raises:
            pitloom.messages.CodedFileNotFoundError: No ``provenancekit`` is
                on ``PATH`` (``provenance-kit-missing``), or the command the
                options name is no file (``input-not-found``).
            pitloom.messages.CodedValueError: The executable is a file not
                run (``provenance-scan-unusable/kit-command``).
            pitloom.messages.CodedRuntimeError: The system would not start
                it (``provenance-scan-unusable/start``).
        """
        executable = find_kit(options.command)
        probe_kit([executable, PROBE_ARGUMENT])
        version = kit_version(executable)
        unsupported = warn_if_unsupported(version)
        refused = None if offline else refused_endpoint()
        # A blank value is no URL a line can show: each model's
        # "not compared" line says why instead.
        if refused is not None and refused.url.strip():
            emit(
                log,
                ENDPOINT_REFUSED,
                logging.WARNING,
                url=url_text(refused.url),
                why=refused.why,
            )
        return cls(
            options,
            offline,
            executable,
            version,
            unsupported,
            reference_set(executable),
            None if refused is None else refused.why,
        )

    def results_for(
        self, model: AiModelMetadata, model_dir: Path | None
    ) -> list[RunResult]:
        """What the runs for *model*, whose file is in *model_dir*
        (``None``: a model with no local folder), gave: the scan first,
        then the compare with its declared base model, when one is run.
        None for a model the kit cannot read, said once. Each run is done
        once per runner.

        Raises:
            pitloom.messages.CodedRuntimeError: The system would not start
                the kit's executable (``provenance-scan-unusable/start``).
        """
        shown = model.format_info.shown_path or model.resolve_name()[0]
        folder = self._folder(model, model_dir, shown)
        if folder is None:
            return []
        runs = [_Run("scan", folder)]
        base = (model.base_model or "").strip()
        if base and not is_hub_repo_id(base):
            warn_not_compared(log, shown, base, _NOT_HUB_ID)
        elif base and self.offline:
            warn_not_compared(log, shown, base, _OFFLINE)
        elif base and self.endpoint_refusal is not None:
            why = _ENDPOINT_NOT_USED.format(why=self.endpoint_refusal)
            warn_not_compared(log, shown, base, why)
        elif base:
            runs.append(_Run("compare", folder, base))
        return [self._result(run) for run in runs]

    def _folder(
        self, model: AiModelMetadata, model_dir: Path | None, shown: str
    ) -> str | None:
        """The absolute folder of *model* the kit can read, else ``None``
        with the line saying why (*shown*: the model as it names it)."""
        fmt = model.format_info.model_format
        why = None
        if model_dir is None:
            why = _NO_FOLDER
        elif fmt not in _READ_FORMATS:
            why = _NOT_READ.format(format=fmt.value)
        else:
            folder = os.path.abspath(os.path.normpath(model_dir))
            # isdir and isfile follow a link and never raise: a dangling
            # config.json, or one that is a directory, is none.
            if os.path.isdir(folder) and os.path.isfile(
                os.path.join(folder, _CONFIG_NAME)
            ):
                return folder
            why = _NO_CONFIG
        warn_not_scanned(log, shown, why)
        return None

    def _result(self, run: _Run) -> RunResult:
        """What *run* gave, run once per runner."""
        if run not in self._done:
            self._done[run] = self._run(run)
        return self._done[run]

    def _run(self, run: _Run) -> RunResult:
        """Run *run* in a private temporary directory; its report, or why
        it gave none, with the line saying so.

        Raises:
            pitloom.messages.CodedRuntimeError: The system would not start
                the executable (``provenance-scan-unusable/start``): only
                the start; a failure after it is a ``WARNING:``.
        """
        with run_dirs() as dirs:
            argv = [
                self.executable,
                *self.leading,
                run.kind,
                "--json",
                "--cache-dir",
                str(dirs.cache),
                "--",
                *run.operands,
            ]
            say_kit_command(log, shlex.join(argv))
            env = kit_environment(str(dirs.temp), offline=self.offline)
            # Stopped however the block ends: an interrupt before
            # capture_started() takes over kills it too.
            with kit_process(argv, env=env, cwd=str(dirs.work)) as proc:
                try:
                    captured = capture_started(
                        proc,
                        self.options.seconds,
                        stdout_limit=PROVENANCE_REPORT_MAX_BYTES,
                        stderr_limit=_STDERR_KEEP,
                        kill_group_after=True,
                        stderr_keep="tail",
                    )
                except NotStopped as exc:  # killed, and still running
                    warn_scan_not_stopped(log, run.shown(), exc)
                    return RunResult(run.kind, run.base, failure=FAILED_NOT_STOPPED)
                except OSError as exc:  # started: the run failed, not the kit
                    warn_scan_broken(log, run.shown(), exc)
                    return RunResult(run.kind, run.base, failure=FAILED_BROKEN)
        err = _whole_lines(captured.stderr, captured.stderr_dropped)
        failure = self._failure(run, captured.status, captured.stdout, err)
        report = None
        if failure is None and captured.stdout is not None:
            report = read_report(captured.stdout, run.shown(), base=run.base)
            if report is None:
                failure = FAILED_NO_REPORT
        return RunResult(run.kind, run.base, report, failure)

    def _failure(
        self, run: _Run, status: int | None, out: bytes | None, err: bytes
    ) -> str | None:
        """Why *run*, which exited *status* (``None``: killed for time) and
        wrote *out* (``None``: over the cap) and *err*, gave no output to
        read, said in one line; ``None`` when it gave some."""
        shown = run.shown()
        if status is None:
            warn_scan_timeout(log, shown, self.options.seconds)
            _relay_stderr(err, logging.DEBUG)
            return FAILED_TIMEOUT
        if out is None:
            warn_over_cap(log, PROVENANCE_REPORT_CAP, shown, "stopped, not read")
            _relay_stderr(err, logging.DEBUG)
            return FAILED_OVER_CAP
        if status != 0:
            warn_scan_exit(log, shown, status)
            _relay_stderr(err, logging.WARNING)
            return FAILED_EXIT
        if not out.strip():
            warn_scan_empty(log, shown)
            _relay_stderr(err, logging.WARNING)
            return FAILED_EMPTY
        _relay_stderr(err, logging.DEBUG)
        return None
