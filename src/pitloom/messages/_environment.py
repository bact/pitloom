# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The installed environment ``loom env`` could not read:
``environment-unreadable``. ``pipdeptree --json`` lists what is installed;
when it fails to run, exits with an error, or prints what is not its flat
``--json`` list, no SBOM is written. What it printed is third-party text:
the ``output`` field masks a credential in it, cuts it and escapes it.

``environment-unreadable/package``: one installed package whose own metadata
cannot be read, which ``pipdeptree`` leaves out of its list without a word.

See also: :mod:`pitloom.messages._environment_say` (the errors),
:mod:`pitloom.extract.env` (where they are raised) and
:mod:`pitloom.messages.dependencies` (the public names).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: What ``loom env`` runs, as its lines name it.
_PIPDEPTREE: Final = "pipdeptree"

#: ``pipdeptree`` exited with an error: its last line of output.
EXITED_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} exited with code %(exit_code)s; last output: %(output)s",
)
#: ``pipdeptree`` could not be started (no interpreter at the path).
NOT_RUN_LINE: Final = Line(
    level="ERROR", template=f"could not run {_PIPDEPTREE}; %(failure)s"
)
#: ``pipdeptree`` printed what is not JSON.
NOT_JSON_LINE: Final = Line(
    level="ERROR", template=f"{_PIPDEPTREE} output is not JSON; %(failure)s"
)
#: ``pipdeptree`` printed JSON that is not its flat ``--json`` list.
SHAPE_LINE: Final = Line(
    level="ERROR",
    template=f"{_PIPDEPTREE} output is not its --json list: %(why)s",
)

#: Why a JSON output is not the flat list (:data:`SHAPE_LINE`'s ``why``):
#: a closed table, one per check.
NOT_A_LIST: Final = "expected a JSON list"
NO_PACKAGE_KEY: Final = "expected 'package' with a string 'key' per node"
NO_DEPENDENCY_KEY: Final = "expected 'dependencies' entries with a string 'key'"
SHAPE_PROBLEMS: Final = (NOT_A_LIST, NO_PACKAGE_KEY, NO_DEPENDENCY_KEY)

#: What :data:`EXITED_LINE` says when ``pipdeptree`` printed nothing.
NO_OUTPUT: Final = "(no output)"

ENVIRONMENT_UNREADABLE: Final = Message(
    code="environment-unreadable",
    condition="unreadable",
    lines=(EXITED_LINE, NOT_RUN_LINE, NOT_JSON_LINE, SHAPE_LINE),
    summary="'loom env' (the library: generate_env_sbom) could not read the "
    "installed environment: pipdeptree, which lists it, exited with an error "
    "(the line shows its last line of output: most often 'No module named "
    "pipdeptree' when it is not installed in the interpreter Pitloom runs "
    "under), could not be started, or printed what is not its flat --json "
    "list (a pipdeptree too old or too new, or a wrapper printing other "
    "text).",
    did="Wrote no SBOM: the command exits 1; the library raises RuntimeError "
    "carrying the code.",
    effect="not-written",
    actor="user",
    advice="Tell the user what pipdeptree reported. Most often it is not "
    "installed where Pitloom runs: they install it there (pip install "
    "pipdeptree) and run again. Do not install it for them; ask first, and "
    "with nobody to ask, report it only.",
    since="0.25.0",
)

#: Why an installed package is not in ``pipdeptree``'s list
#: (:data:`PACKAGE_LEFT_OUT_LINE`'s ``why``): a closed table.
METADATA_NOT_UTF8: Final = "not UTF-8"
METADATA_REFUSED: Final = "could not be opened"
METADATA_ABSENT: Final = "no such file"
METADATA_NO_NAME: Final = "names no package"
PACKAGE_PROBLEMS: Final = (
    METADATA_NOT_UTF8,
    METADATA_REFUSED,
    METADATA_ABSENT,
    METADATA_NO_NAME,
)

#: One installed package ``pipdeptree`` left out for its metadata file.
PACKAGE_LEFT_OUT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: metadata of an installed package: %(why)s; "
    "the package is left out",
)

ENVIRONMENT_UNREADABLE_PACKAGE: Final = Message(
    code="environment-unreadable/package",
    condition="unreadable",
    lines=(PACKAGE_LEFT_OUT_LINE,),
    summary="A package installed in the environment 'loom env' describes has a "
    "metadata file (METADATA of its .dist-info, PKG-INFO of its .egg-info) "
    "whose headers are not UTF-8 or name no package, that could not be opened, "
    "or that is not there. pipdeptree, which lists the environment, passes over such a "
    "package and does not say so.",
    did="Left the package and its dependency relationships out of the SBOM, and "
    "went on: a package that only it requires is listed under the root. The root "
    "package's provenance has a source outcome (failed) for each such file.",
    effect="thinner",
    actor="user",
    advice="Tell the user which installed package is not in the SBOM: the "
    "directory in the line names it. They reinstall it, or remove that one if "
    "it is left from an uninstall, and run again. Do not reinstall or delete "
    f"it for them; {ASK_FIRST}",
    subject_key="FILE",
    since="0.26.0",
)


ENTRIES: Final = (ENVIRONMENT_UNREADABLE, ENVIRONMENT_UNREADABLE_PACKAGE)
