# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Run Cisco's Model Provenance Kit on a local AI model folder, behind the
explicit opt-in ``--provenance-scan`` (the ``provenance_scan`` argument;
never a ``[tool.pitloom]`` key, so never the Hatchling build hook).

The one program started is the kit's executable: ``provenancekit`` on
``PATH``, or the file ``--provenance-kit-command`` names, as an argv list
(never a shell), with ``--json``, a ``--cache-dir`` of its own and ``--``
before the operands; never ``--trust-remote-code``. A batch file (``.bat``,
``.cmd``, any letter case, trailing dots and spaces ignored) is never run,
on any operating system: Windows runs one through ``cmd.exe``, where an
operand (the model folder's path, named by the model's author) could run a
command; on Windows, nor is any file whose name does not end in ``.exe``
(Windows adds ``.exe`` to a name without a suffix, so another file would
run). A scan asked for with no kit to run stops the run before any model is
read (:meth:`KitRunner.create`): none on ``PATH`` (``provenance-kit-missing``),
a refused one, named or found on ``PATH``
(``provenance-scan-unusable/kit-command``,
:func:`pitloom.enrich.provenance_kit._kit_executable.executable_refusal`),
and an executable the system will not start
(``provenance-scan-unusable/start``: started once with ``--help`` and
stopped at once as the runner is made, :mod:`._kit_start`; a later run the
system will not start is the same error). A kit of a version
Pitloom was not tested with runs, said once (``provenance-kit-untested``).
Per model folder:

- ``provenancekit scan --json --cache-dir <dir> -- <folder>``, once;
- ``provenancekit compare --json --cache-dir <dir> -- <folder> <base>``,
  once per declared base model known by a Hugging Face model id
  (:func:`pitloom.core.base_model.hub_model_id`, as the base model's own
  Hub read decides it), unless offline or ``HF_ENDPOINT`` is refused.

The folder is passed as an absolute path, checked first to be a directory
holding a regular ``config.json`` (the kit takes a path that is not there
for a Hub id, and looks it up). A base model is passed only as a Hub id the
strict grammar accepts (:func:`pitloom.core.dataset_names.is_hub_repo_id`:
no leading ``-``, no ``..``, no ``:``, no white space): a model card is
attacker text, and an id can then be no option, path or URL. The kit loads
the model's weights, and it contacts the Hugging Face Hub for a Hub id (it
may download the base model's weights) and for a model's Hub metadata;
offline (``--offline``), or with an ``HF_ENDPOINT`` Pitloom's own Hub route
refuses (said once, ``url-unsafe/hf-endpoint``; not passed on), Pitloom
passes it no Hub id and sets ``HF_HUB_OFFLINE=1`` and
``TRANSFORMERS_OFFLINE=1`` (:mod:`._kit_env`).

Each run is started (:func:`._kit_start.kit_process`: a start the
system refuses stops the run; the process is stopped however the run ends,
an interrupt included) and bounded
(:func:`~pitloom.core.bounded_run.capture_started`: a failure after the
start is a warning): its own process group, a wall-clock limit
(``--provenance-scan-timeout``, 600 s by default), standard output capped at
the report reader's cap, standard error drained keeping its last bytes,
where a failing kit says why; the group is killed on a breach, said once.
It runs in
an environment of a few variables (:mod:`._kit_env`), in an empty working
directory of a private temporary directory that also holds its cache and
temporary files, removed after it (also after a kill). Its standard output
is read as a report file is (:func:`~._report.read_run_report`); its
standard error is another program's text, never read for a decision:
relayed after :data:`_STDERR_PREFIX`, a partial first line of a cut tail
dropped, its ANSI sequences taken out, one line each, masked, escaped, cut,
at most :data:`_STDERR_LINES` lines (a
``WARNING`` for a failed run, ``DEBUG`` otherwise).

See also: :mod:`pitloom.enrich.provenance_kit._kit_executable` (the kit's
executable), :mod:`pitloom.enrich.provenance_kit._enricher` (which binds the
reports a run gives as it binds a file's) and
:mod:`pitloom.enrich.provenance_kit._kit_version` (the kit's version).
"""

from __future__ import annotations

import logging
import os
import shlex
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.base_model import base_model_key, hub_model_id
from pitloom.core.bounded_run import capture_started
from pitloom.core.dataset_names import is_hub_repo_id
from pitloom.core.provenance_finding import KitReport
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.core.untrusted_text import terminal_text
from pitloom.enrich.provenance_kit._kit_env import kit_environment, refused_endpoint
from pitloom.enrich.provenance_kit._kit_executable import KIT_PROGRAM, find_kit
from pitloom.enrich.provenance_kit._kit_start import (
    PROBE_ARGUMENT,
    kit_process,
    probe_kit,
    run_dirs,
)
from pitloom.enrich.provenance_kit._kit_version import kit_version, warn_if_untested
from pitloom.enrich.provenance_kit._report import (
    PROVENANCE_REPORT_CAP,
    PROVENANCE_REPORT_MAX_BYTES,
    read_run_report,
)
from pitloom.log_masking import masked_lines
from pitloom.logging_config import one_line
from pitloom.messages import RELAY_EXTRA, CodedValueError, emit, url_text
from pitloom.messages.files import warn_over_cap
from pitloom.messages.network import ENDPOINT_REFUSED
from pitloom.messages.provenance_kit import (
    say_kit_command,
    warn_not_compared,
    warn_not_scanned,
    warn_report_refused,
    warn_scan_broken,
    warn_scan_empty,
    warn_scan_exit,
    warn_scan_timeout,
)

__all__ = ["KitRunner"]

log = logging.getLogger(__name__)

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

    @property
    def folder_name(self) -> str:
        """The folder as the SBOM names it: its last part."""
        return PurePath(self.folder).name or self.folder

    def stated(self) -> str:
        """The run as the SBOM states it: the folder by its name only."""
        name = self.folder_name
        tail = (name,) if self.base is None else (name, self.base)
        return " ".join((KIT_PROGRAM, self.kind, *tail))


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


def _base_ids(model: AiModelMetadata) -> tuple[list[str], list[str]]:
    """The declared base models of *model*, each once, in order: those known
    by a Hub id, as :func:`~pitloom.core.base_model.hub_model_id` tells it
    (the one rule of the base model's Hub reads; a Hub model page's URL or
    the stated repository as its id), and the others as stated. What is
    passed to the kit must also pass the strict grammar
    (:func:`~pitloom.core.dataset_names.is_hub_repo_id`) itself: it becomes
    an operand."""
    hub: list[str] = []
    other: list[str] = []
    seen: set[str] = set()
    for reference in model.base_models or []:
        stated = reference.model_id.strip()
        named = hub_model_id(reference)
        if named is not None and not is_hub_repo_id(named):
            named = None
        key = base_model_key(stated if named is None else named)
        if not stated or key in seen:
            continue
        seen.add(key)
        if named is None:
            other.append(stated)
        else:
            hub.append(named)
    return hub, other


@dataclass
class KitRunner:
    """Runs the kit for each model of a run, each folder and base once.
    One per command (one for every wheel of an embed batch), made before
    any model is read (:meth:`create`), so a kit that is not there stops
    the run before any work.

    Attributes:
        options: The scan's options (command, time limit).
        offline: The run's resolved offline mode.
        executable: The kit's executable, as an absolute path.
        version: The kit's version, read from its installation; ``None``
            when it cannot be told.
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
    endpoint_refusal: str | None = None
    leading: tuple[str, ...] = ()
    _done: dict[_Run, KitReport | None] = field(default_factory=dict)

    @classmethod
    def create(cls, options: ProvenanceScanOptions, *, offline: bool) -> KitRunner:
        """The runner of *options*: its executable found, its version read
        and checked (one outside the tested range, or one that cannot be
        told, is one ``WARNING:``, ``provenance-kit-untested``), and, not
        *offline*, ``HF_ENDPOINT`` checked as Pitloom's own Hub route checks
        it (a refused one said once, ``url-unsafe/hf-endpoint``).

        Once found, before its version is read, the executable is started
        and stopped at once (:func:`._kit_start.probe_kit`), so a kit the
        system will not start stops the run whether or not a model is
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
        probe_kit([executable, PROBE_ARGUMENT], offline=offline)
        version = kit_version(executable)
        warn_if_untested(version)
        refused = None if offline else refused_endpoint()
        if refused is not None:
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
            None if refused is None else refused.why,
        )

    def reports_for(
        self, model: AiModelMetadata, model_dir: Path | None
    ) -> list[KitReport]:
        """The reports of the runs for *model*, whose file is in *model_dir*
        (``None``: a model with no local folder): each run done once per
        runner, a model the kit cannot read or a base model not compared
        said once, per model.

        Raises:
            pitloom.messages.CodedRuntimeError: The system would not start
                the kit's executable (``provenance-scan-unusable/start``).
        """
        shown = model.format_info.shown_path or model.resolve_name()[0]
        folder = self._folder(model, model_dir, shown)
        if folder is None:
            return []
        runs = [_Run("scan", folder)]
        hub, other = _base_ids(model)
        if other:
            warn_not_compared(log, shown, ", ".join(other), _NOT_HUB_ID)
        if hub and self.offline:
            warn_not_compared(log, shown, ", ".join(hub), _OFFLINE)
        elif hub and self.endpoint_refusal is not None:
            why = _ENDPOINT_NOT_USED.format(why=self.endpoint_refusal)
            warn_not_compared(log, shown, ", ".join(hub), why)
        elif hub:
            runs += [_Run("compare", folder, base) for base in hub]
        return [report for report in self._reports(runs) if report is not None]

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

    def _reports(self, runs: Iterable[_Run]) -> list[KitReport | None]:
        """The report of each of *runs*, each run once per runner."""
        found = []
        for run in runs:
            if run not in self._done:
                self._done[run] = self._run(run)
            found.append(self._done[run])
        return found

    def _run(self, run: _Run) -> KitReport | None:
        """Run *run* in a private temporary directory; its report, or
        ``None`` with the line saying why.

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
                except OSError as exc:  # started: the run failed, not the kit
                    warn_scan_broken(log, run.shown(), exc)
                    return None
        err = _whole_lines(captured.stderr, captured.stderr_dropped)
        return self._report(run, captured.status, captured.stdout, err)

    def _report(
        self, run: _Run, status: int | None, out: bytes | None, err: bytes
    ) -> KitReport | None:
        """The report of *run*, which exited *status* (``None``: killed for
        time) and wrote *out* (``None``: over the cap) and *err*."""
        shown = run.shown()
        if status is None:
            warn_scan_timeout(log, shown, self.options.seconds)
            _relay_stderr(err, logging.DEBUG)
            return None
        if out is None:
            warn_over_cap(log, PROVENANCE_REPORT_CAP, shown, "stopped, not read")
            _relay_stderr(err, logging.DEBUG)
            return None
        if status != 0 or not out.strip():
            if status != 0:
                warn_scan_exit(log, shown, status)
            else:
                warn_scan_empty(log, shown)
            _relay_stderr(err, logging.WARNING)
            return None
        _relay_stderr(err, logging.DEBUG)
        try:
            return read_run_report(
                out,
                shown,
                command=run.stated(),
                version=self.version,
                folder=(run.folder, run.folder_name),
            )
        except CodedValueError as exc:
            warn_report_refused(log, exc)
            return None
