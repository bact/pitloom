# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a run of the Model Provenance Kit (``--provenance-scan``) says:
``provenance-kit-missing``, ``provenance-scan-unusable`` (and its
``/kit-command`` variant: an executable Pitloom does not run),
``provenance-scan-no-effect``, the command line of each run, the kit's own
standard error after ``provenancekit: `` (the frame of the run's
temporary directory is :data:`~pitloom.messages._frames.KIT_FRAME`). A run
whose output is no report says the report lines as a ``WARNING``
(``json-malformed``, ``provenance-report-malformed``); one whose output is
over the report's cap, ``over-cap``.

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


#: No kit to run.
KIT_MISSING_LINE: Final = Line(
    level="WARNING",
    template="provenancekit is not on PATH; no provenance scan run",
)
PROVENANCE_KIT_MISSING: Final = Message(
    code="provenance-kit-missing",
    condition="missing",
    lines=(KIT_MISSING_LINE,),
    summary="--provenance-scan (provenance_scan= in the library) asks Pitloom "
    "to run Cisco's Model Provenance Kit, and no provenancekit program is on "
    "PATH (and no --provenance-kit-command names one). Pitloom does not "
    "install the kit and does not depend on it.",
    did="Ran no kit: the SBOM is written with every model listed, without "
    "findings of a run (a --provenance-report file is still read); the exit "
    "status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user the Model Provenance Kit is not installed where "
    "Pitloom can find it. They install it separately (the PyPI package "
    "cisco-ai-provenance-kit, in an environment of its own: it needs Python "
    "3.12 or later) and put provenancekit on PATH or name it with "
    "--provenance-kit-command, or pass the kit's --json output with "
    "--provenance-report, and run again. Do not install it for them; "
    f"{ASK_FIRST}",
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
#: A program that could not be started.
SCAN_START_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: could not be started: %(error)s; no report read",
)
PROVENANCE_SCAN_UNUSABLE: Final = Message(
    code="provenance-scan-unusable",
    condition="unusable",
    lines=(SCAN_TIMEOUT_LINE, SCAN_EXIT_LINE, SCAN_EMPTY_LINE, SCAN_START_LINE),
    summary="A run of the Model Provenance Kit (--provenance-scan) gave no "
    "report: it did not finish in the time allowed "
    "(--provenance-scan-timeout, 600 seconds by default; its process group "
    "was killed), it exited with a status other than 0 (the kit's own "
    "standard error follows as provenancekit: lines), it exited 0 and wrote "
    "nothing, or the program could not be started. The line names the run: "
    "provenancekit, its subcommand and its operands.",
    did="Read nothing of that run and removed its temporary directory; the "
    "model is still listed, with the findings of any other run or report "
    "file. The exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user which run of the kit gave no report and why, as "
    "the line and the provenancekit: lines after it say: a model the kit "
    "cannot load, a Hub model it could not fetch, or a run that needs more "
    "time. They can raise --provenance-scan-timeout, or run the kit "
    "themselves and pass its --json output with --provenance-report, and "
    f"generate again. Do not run the kit for them; {ASK_FIRST}",
    subject_key="FILE",
    since=_SINCE,
)

#: A ``--provenance-kit-command`` Pitloom does not run.
KIT_COMMAND_REFUSED_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: not run as the provenance kit: %(why)s"
)
#: A ``provenancekit`` found on ``PATH`` that Pitloom does not run.
KIT_PATH_REFUSED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: provenancekit on PATH not run: %(why)s; no "
    "provenance scan run",
)
PROVENANCE_KIT_COMMAND_UNUSABLE: Final = Message(
    code="provenance-scan-unusable/kit-command",
    condition="unusable",
    lines=(KIT_COMMAND_REFUSED_LINE, KIT_PATH_REFUSED_LINE),
    summary="The Model Provenance Kit's executable (--provenance-kit-command, "
    "or provenancekit as PATH finds it) is a batch file (.bat or .cmd, in "
    "any letter case, trailing dots and spaces ignored), which Windows runs "
    "through cmd.exe: an operand, such as the model directory's path, whose "
    "name the model's author chooses, could then run a command. Refused on "
    "every operating system, so a command line means the same everywhere. "
    "On Windows, an executable whose name does not end in .exe is refused "
    "too: Windows adds .exe to a name without a suffix, and runs another "
    "kind of file through another program or not at all.",
    did="As an ERROR (the command named): started nothing and wrote no SBOM; "
    "the call raises ValueError carrying the code, and a command exits 1. "
    "As a WARNING (found on PATH): ran no kit; the SBOM is written with "
    "every model listed, without findings of a run, and the exit status "
    "does not change.",
    effect="not-written",
    actor="user",
    advice="Tell the user which executable Pitloom did not run as the "
    "provenance kit, and why, as the line says. They name the kit's own "
    "provenancekit.exe (pip installs it in the Scripts directory of the "
    "environment it installed the kit into) with --provenance-kit-command, "
    "and run again. Do not write a wrapper, rename a file or change PATH for "
    f"them; {ASK_FIRST}",
    subject_key="FILE",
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
    "config.json beside it); a declared base model is compared by its "
    "Hugging Face model id only, and never with offline mode on (--offline, "
    "offline in the --config file) or with an HF_ENDPOINT Pitloom does not "
    "use (url-unsafe/hf-endpoint), since the kit would fetch it from the "
    "Hub. The line names the model file and, for a base model, each one "
    "not compared.",
    did="Started no program for it; the model is still listed with what its "
    "own files and card state, and each declared base model with its "
    "descendantOf as stated. The exit status does not change.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model or base model the kit did not check "
    "and why, as the line says. For an offline run, they run again without "
    "--offline; for a refused HF_ENDPOINT, they set it to an https URL "
    "without credentials, or unset it; or they download the base model, run "
    "the kit on both directories themselves and pass its --json output with "
    "--provenance-report. Do not turn offline mode off or change HF_ENDPOINT "
    f"for them; {ASK_FIRST}",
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
    PROVENANCE_SCAN_UNUSABLE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_SCAN_NO_EFFECT,
)
SUMMARIES: Final = (KIT_COMMAND,)
