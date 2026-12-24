# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a run of the Model Provenance Kit (``--provenance-scan``) says:
``provenance-kit-missing`` and ``provenance-scan-unusable/kit-command`` (no
kit Pitloom runs: the run stops), ``provenance-scan-unusable/start`` (the
kit could not be started: the run stops), ``provenance-scan-unusable`` (a
run that gave no report: a warning), ``provenance-scan-unsafe`` (a process
a run started may still be running), ``provenance-kit-unsupported`` (a kit
of a version outside the range Pitloom supports),
``provenance-scan-no-effect``, ``provenance-scan-no-effect/offline`` (a
compare that runs from the cache in offline mode), the command line of
each run, the kit's own
standard error after ``provenancekit: `` (the frame of the run's temporary
directory is :data:`~pitloom.messages._frames.KIT_FRAME`). A run whose
output is no report says ``provenance-report-malformed``
(:mod:`pitloom.messages._provenance_match`); one whose output is over the
report's cap, ``over-cap``.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (the runner) and
:mod:`pitloom.messages._provenance_scan_say` (saying them).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._frames import KIT_PREFIX
from pitloom.messages._summary import Summary
from pitloom.messages._types import ASK_FIRST, Line, Message

#: The release that first prints these lines.
_SINCE: Final = "0.26.0"
#: The page of the reference that lists them.
_TOPIC: Final = "provenance-kit"


#: What every fatal case of a scan does: the same on each surface.
_STOPPED: Final = (
    "Started no kit and wrote no SBOM (nor a loom enrich fragment): the call "
    "raises {error} carrying the code, and a command exits 1"
)
#: Where a fatal case is found, and where it is not looked for.
_EARLY: Final = (
    "It is found before any model is read or --allow-build build runs, once "
    "per command (once for every wheel of an embed-wheel batch, none of "
    "which is embedded), even when the project holds no model. Where "
    "--provenance-scan has no effect (a Hugging Face model, an sdist, a "
    "wheel, a PyPI or Git URL, an environment), the kit is not looked for."
)

#: No kit to run.
KIT_MISSING_LINE: Final = Line(
    level="ERROR",
    template="provenancekit is not on PATH; no provenance scan can run",
)
PROVENANCE_KIT_MISSING: Final = Message(
    code="provenance-kit-missing",
    condition="missing",
    lines=(KIT_MISSING_LINE,),
    summary="--provenance-scan (provenance_scan= in the library) asks Pitloom "
    "to run Cisco's Model Provenance Kit, and no provenancekit program is in "
    "a directory PATH names (and no --provenance-kit-command names one). "
    "Only those directories are looked in: one in the current directory "
    "counts as none unless PATH names that directory, on Windows too, where "
    "one further along PATH is still found. Pitloom does not install the "
    "kit and does not depend on it.",
    did=_STOPPED.format(error="FileNotFoundError") + ". " + _EARLY,
    effect="not-written",
    actor="user",
    advice="Tell the user the Model Provenance Kit is not installed where "
    "Pitloom can find it. They install it separately (the PyPI package "
    "cisco-ai-provenance-kit, in an environment of its own: it needs Python "
    "3.12 or later) and put provenancekit on PATH or name it with "
    "--provenance-kit-command, or run without --provenance-scan, and run "
    f"again. Do not install it for them; {ASK_FIRST}",
    since=_SINCE,
)

#: A run stopped at its time limit.
SCAN_TIMEOUT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: stopped after %(duration)s, the time allowed; "
    "no report read",
)
#: A run that exited with a status other than 0.
SCAN_EXIT_LINE: Final = Line(
    level="WARNING", template="FILE=%(file)s: exited %(exit_code)s; no report read"
)
#: A run that exited 0 and wrote nothing.
SCAN_EMPTY_LINE: Final = Line(
    level="WARNING", template="FILE=%(file)s: wrote no report; nothing read"
)
#: A run that failed after the program started (a read the system refused).
SCAN_BROKEN_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: failed while it ran: %(failure)s; no report read",
)
#: A run killed that is still running: the system refused the kill.
SCAN_NOT_STOPPED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: could not be stopped: %(failure)s; no report read",
)
#: A scan whose report says the kit computed no weight signals.
SCAN_NO_SIGNALS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: its report says it computed no weight signals "
    "for the model; no match read",
)
PROVENANCE_SCAN_UNUSABLE: Final = Message(
    code="provenance-scan-unusable",
    condition="unusable",
    lines=(
        SCAN_TIMEOUT_LINE,
        SCAN_EXIT_LINE,
        SCAN_EMPTY_LINE,
        SCAN_BROKEN_LINE,
        SCAN_NOT_STOPPED_LINE,
        SCAN_NO_SIGNALS_LINE,
    ),
    summary="A run of the Model Provenance Kit (--provenance-scan) gave no "
    "report: it did not finish in the time allowed "
    "(--provenance-scan-timeout, 600 seconds by default; its process group "
    "was killed), it exited with a status other than 0 (the kit's own "
    "standard error follows as provenancekit: lines; 126 or 127 from a "
    "launcher whose interpreter is gone is one of these), it exited 0 and "
    "wrote nothing, it failed after it started (the system refused a "
    "read of its output), or it was killed and was still running 5 seconds "
    "later (the system refused the kill: it is left running, and its "
    "temporary directory may stay). Or a scan's report says the kit "
    "computed no weight signals for the model "
    "(model_info.has_weight_signals false: no weights loaded, their "
    "signals could not be extracted, or a quantisation such as FP8 or MLX "
    "the kit skips), so no match it lists rests on the weights. The line "
    "names the run: provenancekit, its "
    "subcommand and its operands.",
    did="Read nothing of that run (after a scan with no weight signals, "
    "the model's compare is not run) and removed its temporary "
    "directory; the "
    "model is still listed, with what any other run found, and the SBOM "
    "records the run as a source that failed, beside any claim of another "
    "run or of the model card (source outcome failed, reason tool-failed), "
    "or, for a report of no weight signals, as a "
    "source read that gave no claim (source outcome inconclusive, reason "
    "no-weight-signals). The exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user which run of the kit gave no report and why, as "
    "the line and the provenancekit: lines after it say: a model the kit "
    "cannot load, a Hub model it could not fetch, or a run that needs more "
    "time. They can raise --provenance-scan-timeout and generate again; a "
    "run that could not be stopped is theirs to end. Do not run the kit or "
    f"end a process for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A run whose output a process it started still held after its exit.
SCAN_HELD_OPEN_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: a process it started still held its output "
    "%(duration)s after it exited, and may still be running",
)

#: A run that left a process running outside its process group.
PROVENANCE_SCAN_UNSAFE: Final = Message(
    code="provenance-scan-unsafe",
    condition="unsafe",
    lines=(SCAN_HELD_OPEN_LINE,),
    summary="A run of the Model Provenance Kit (--provenance-scan) exited, and "
    "a process it started still held its output open after a short wait: "
    "one that left the run's process group (its own session), or on Windows "
    "any process it started. On POSIX Pitloom killed the run's process "
    "group, which that process had left; on Windows nothing of an exited "
    "run can be reached to kill. Either way that process may still be "
    "running.",
    did="Stopped waiting for the output, went on with the run as for any "
    "other, and removed the run's temporary directory; the process is left "
    "as it is.",
    effect="none",
    actor="user",
    advice="Tell the user that a process the kit started may still be "
    "running after the scan, and that they check for it and stop it. Do "
    f"not stop processes for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: The kit's executable, which the system would not start.
SCAN_START_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: could not be started as the provenance kit: %(failure)s",
)
PROVENANCE_SCAN_START_UNUSABLE: Final = Message(
    code="provenance-scan-unusable/start",
    condition="unusable",
    lines=(SCAN_START_LINE,),
    summary="The Model Provenance Kit's executable (--provenance-kit-command, "
    "or provenancekit as PATH finds it) is there, and the system would not "
    "start it: a file of a format this system does not run, no permission, "
    "or a file removed after it was found. The line names the executable "
    "and what the system reported. Only the start counts: a run that "
    "started and then failed is provenance-scan-unusable.",
    did="Wrote no SBOM (nor a loom enrich fragment): the call raises "
    "RuntimeError carrying the code, and a command exits 1. " + _EARLY + " As "
    "the kit is looked for, its executable is started with --help and "
    "stopped at once. A later run the system will not start is the same "
    "error; in an embed-wheel batch, the wheels embedded before it keep "
    "their SBOM, and no later one is embedded.",
    effect="not-written",
    actor="user",
    advice="Tell the user the kit's executable could not be started, and "
    "why, as the line says. They reinstall the kit, or name its working "
    "executable with --provenance-kit-command, and run again. Do not "
    f"install, reinstall or change the file for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A ``--provenance-kit-command`` Pitloom does not run.
KIT_COMMAND_REFUSED_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: not run as the provenance kit: %(why)s"
)
#: A ``provenancekit`` found on ``PATH`` that Pitloom does not run.
KIT_PATH_REFUSED_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: provenancekit on PATH not run as the provenance "
    "kit: %(why)s",
)
PROVENANCE_KIT_COMMAND_UNUSABLE: Final = Message(
    code="provenance-scan-unusable/kit-command",
    condition="unusable",
    lines=(KIT_COMMAND_REFUSED_LINE, KIT_PATH_REFUSED_LINE),
    summary="--provenance-kit-command gives a name with no directory "
    "(provenancekit, where ./provenancekit names a file of the current "
    "directory) that no directory of PATH holds: a bare name is looked up "
    "on PATH as the default is, never in the current directory, where the "
    "project being read may hold a program of that name. Or the Model "
    "Provenance Kit's executable (--provenance-kit-command, "
    "or provenancekit as PATH finds it) is a batch file (.bat or .cmd, in "
    "any letter case, trailing dots and spaces ignored), which Windows runs "
    "through cmd.exe: an operand, such as the model directory's path, whose "
    "name the model's author chooses, could then run a command. Refused on "
    "every operating system, so a command line means the same everywhere. "
    "On Windows, an executable whose name does not end in .exe is refused "
    "too: Windows adds .exe to a name without a suffix, and runs another "
    "kind of file through another program or not at all. Elsewhere, a named "
    "file without execute permission is refused before any run.",
    did=_STOPPED.format(error="ValueError") + ", whether the command was "
    "named or found on PATH. " + _EARLY,
    effect="not-written",
    actor="user",
    advice="Tell the user which executable Pitloom did not run as the "
    "provenance kit, and why, as the line says. They name the kit's own "
    "provenancekit executable by its path (provenancekit.exe on Windows: "
    "pip installs it in the Scripts directory of the environment it "
    "installed the kit into) "
    "with --provenance-kit-command, and run again. Do not write a wrapper, "
    "rename a file, change its permissions or change PATH for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A kit of a version outside the range Pitloom supports.
KIT_UNTESTED_LINE: Final = Line(
    level="WARNING",
    template="provenancekit %(version)s is not a version Pitloom was tested "
    "with (%(kit_versions)s); its report is read as that shape",
)
#: A kit whose version cannot be told.
KIT_UNKNOWN_VERSION_LINE: Final = Line(
    level="WARNING",
    template="provenancekit version could not be read; tested with "
    "%(kit_versions)s; support unconfirmed",
)
#: A kit whose version is stated, and is no PEP 440 version.
KIT_UNCOMPARABLE_LINE: Final = Line(
    level="WARNING",
    template="provenancekit %(version)s is not a version Pitloom can compare; "
    "tested with %(kit_versions)s; support unconfirmed",
)
PROVENANCE_KIT_UNSUPPORTED: Final = Message(
    code="provenance-kit-unsupported",
    condition="unsupported",
    lines=(KIT_UNTESTED_LINE, KIT_UNKNOWN_VERSION_LINE, KIT_UNCOMPARABLE_LINE),
    summary="--provenance-scan found the Model Provenance Kit, and its "
    "version is outside the range Pitloom supports, the versions it was "
    "tested with (the line names "
    "both), cannot be told (no cisco-ai-provenance-kit metadata in the "
    "environment its executable belongs to, several that disagree, or a "
    "stated version Pitloom does not take: not starting with a digit, as "
    "v1.2.0, over 64 characters, or holding a character other than a "
    "letter, a digit or one of . + ! _ -), or is stated in that form and "
    "is no PEP 440 version, so it cannot be compared (the line names it as "
    "stated). The kit's report format is its own and may "
    "change between releases. Said once per command, as the kit is found.",
    did="Ran the kit as for a tested version and read each report as the "
    "tested shape; each claim of what it found names the kit's version as "
    "its metadata states it (none when it cannot be told) and says in its "
    "Note that the version is not a tested one. The exit status does not "
    "change.",
    effect="weaker",
    actor="user",
    advice="Tell the user the kit's version is not one Pitloom was tested "
    "with, as the line says: its findings are still recorded as read, and "
    "a provenance-report-malformed line later in the run most likely has "
    "this cause. They may install a tested version of the kit in its own "
    "environment, and run again. Do not install, upgrade or downgrade the "
    f"kit for them; {ASK_FIRST}",
    since=_SINCE,
)

#: A model the kit cannot read.
NOT_SCANNED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: not scanned with provenancekit: %(why)s",
)
#: Declared base models no run compares with.
NOT_COMPARED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: not compared with declared base model %(base)s "
    "by provenancekit: %(why)s",
)
PROVENANCE_SCAN_NO_EFFECT: Final = Message(
    code="provenance-scan-no-effect",
    condition="no-effect",
    lines=(NOT_SCANNED_LINE, NOT_COMPARED_LINE),
    summary="--provenance-scan was given and the kit is not run on this "
    "model, or not against a declared base model: the kit reads only a local "
    "Hugging Face-style directory holding config.json and safetensors or "
    "PyTorch weights (not a GGUF or ONNX file, nor a file with no "
    "config.json beside it), and it is given the directory, not a file: it "
    "loads only model.safetensors, pytorch_model.bin or the shards an index "
    "of either lists (Pitloom reads no .bin file as a model: a PyTorch "
    "model is scanned only as a .pt or .pth shard listed alone), so another "
    "weight file is not what it scans; where what it loads is none, "
    "not this one file, a name spelled otherwise in the directory, "
    "an index or config.json it cannot read as strict UTF-8, or a "
    "config.json naming other weights or config files, an "
    "adapter_config.json, or a path ending in white space, it is not run "
    "for that file. Only the first declared base model with a Hugging "
    "Face model id is compared, and only when it is in the local Hugging "
    "Face cache (HF_HUB_CACHE, else HUGGINGFACE_HUB_CACHE, else "
    "HF_HOME/hub, else XDG_CACHE_HOME/huggingface/hub, else "
    "~/.cache/huggingface/hub): a compare runs offline and never "
    "downloads it. None is compared with an HF_ENDPOINT Pitloom does not "
    "use (url-unsafe/hf-endpoint). The line names the model file and, for "
    "a base model, each one not compared.",
    did="Started no program for it; the model is still listed with what its "
    "own files and card state, and a declared base model with its "
    "descendantOf as stated. The model records a source outcome refused, "
    "once per cause: reason not-cached, naming the base model, for one not "
    "in the cache; address-refused for an HF_ENDPOINT Pitloom does not use; "
    "else tool-not-applicable; none for a compare stopped by a scan not tied "
    "to this file. The exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model or base model the kit did not check "
    "and why, as the line says. For a weight file the kit does not load, "
    "they put the model alone in a directory, as model.safetensors. For a "
    "base model not in the cache, they download it first (hf download "
    "<id>) and run again. For a refused HF_ENDPOINT, they set it to an "
    "https URL without credentials, or unset it. Do not download a model "
    f"or change HF_ENDPOINT for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A compare that runs in offline mode: from the local cache only.
OFFLINE_COMPARE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: offline mode is on, and a compare from the local "
    "Hugging Face cache makes no network request; compared with declared "
    "base model %(base)s by provenancekit",
)
PROVENANCE_SCAN_OFFLINE: Final = Message(
    code="provenance-scan-no-effect/offline",
    condition="no-effect",
    lines=(OFFLINE_COMPARE_LINE,),
    summary="--provenance-scan was given in offline mode (--offline, offline "
    "in the --config file or [tool.pitloom]), and the model's declared base "
    "model is in the local Hugging Face cache: offline mode does not stop "
    "its compare, which runs with the Hub offline (HF_HUB_OFFLINE and "
    "TRANSFORMERS_OFFLINE set, no token) and reads the cache only. Said "
    "once per model, after its compare gave a report (a compare that fails "
    "says so in its own line instead). A base model not in the cache is "
    "not compared, offline or not (provenance-scan-no-effect).",
    did="Ran the compare from the cache and recorded what it found, as "
    "without offline mode; nothing was downloaded. The exit status does not "
    "change.",
    effect="none",
    actor="none",
    advice="the compare made no network request. To leave the kit out of "
    "a run, the user runs it without --provenance-scan.",
    subject_key="FILE",
    since=_SINCE,
)

#: The command line of each run, as it runs.
KIT_COMMAND: Final = Summary(
    template=KIT_PREFIX + "$ %(command_line)s",
    meaning="Each provenancekit command --provenance-scan runs, as it runs: "
    "the executable, its subcommand, options and operands (a model directory "
    "as an absolute path, a base model by its Hugging Face id).",
    topic=_TOPIC,
)

ENTRIES: Final = (
    PROVENANCE_KIT_MISSING,
    PROVENANCE_KIT_UNSUPPORTED,
    PROVENANCE_SCAN_UNUSABLE,
    PROVENANCE_SCAN_UNSAFE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_SCAN_START_UNUSABLE,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_OFFLINE,
)
SUMMARIES: Final = (KIT_COMMAND,)
