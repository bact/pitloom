# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's metadata files Pitloom cannot read as metadata: a
``setup.py`` that is no Python it can parse (``metadata-malformed``), a
value of the wrong type or shape (``metadata-invalid``) and no project
name anywhere (``project-name-missing``). As an ``ERROR`` no SBOM is
written. An ``ERROR`` line a reader may catch and go on past has a
``WARNING`` twin (:func:`~pitloom.messages._types.warning_twins`), said by
:func:`~pitloom.messages._metadata_say.relay_coded_warning`.

A ``pyproject.toml`` or ``setup.cfg`` that is not valid TOML or INI says
``config-malformed``; one that cannot be read, ``file-unreadable``, read
``for the project metadata``.

See also: :mod:`pitloom.messages.metadata` (the public names),
:mod:`pitloom.extract.project` (the readers).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message, warning_twins

_SINCE: Final = "0.25.0"
#: What the user does not let an agent do.
_NO_EDIT: Final = f"Do not edit the project for them; {ASK_FIRST}"
#: What every ERROR here does.
_NOT_WRITTEN: Final = (
    "As an ERROR, wrote nothing: the command exits 1 (the Action step "
    "fails), the library raises ValueError carrying the code."
)
#: The tail of a WARNING about a ``setup()`` keyword; that of one that may
#: override setup.cfg's.
_UNDECLARED: Final = "; treated as undeclared"
_UNKNOWN: Final = "; value not read, nor is setup.cfg's used"


def _setup_keyword(
    condition: str, outcome: str = _UNDECLARED, since: str = _SINCE
) -> Line:
    """The ``WARNING`` line naming a ``setup()`` keyword of a setup.py,
    then *condition*, then the *outcome*."""
    return Line(
        level="WARNING",
        template=f"FILE=%(file)s: setup() keyword %(name)s {condition}{outcome}",
        since=since,
    )


#: A setup.py the parser refuses (a syntax error, a NUL byte).
PYTHON_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: not valid Python; %(failure)s"
)
#: A setup.py over a limit of the parser (nesting, size, the digits of an
#: integer), which may be valid Python.
PYTHON_LIMIT_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: Python not parsed; %(failure)s",
    since="0.26.0",
)

METADATA_MALFORMED: Final = Message(
    code="metadata-malformed",
    condition="malformed",
    lines=warning_twins((PYTHON_LINE, PYTHON_LIMIT_LINE)),
    summary="A setup.py is not Python the parser of the Python Pitloom runs on "
    "can read: a syntax error or a NUL byte; the failure is the parser's. The "
    "'Python not parsed' line is a setup.py over a limit of the parser (nested "
    "too deeply, too long, an integer of too many digits), which may be valid "
    "Python; as a WARNING it can also be the module that an attr: directive "
    "(setup.cfg, tool.setuptools.dynamic) names for the version.",
    did=f"{_NOT_WRITTEN} As a WARNING, read the project without it: a "
    "setup.py that does not parse while setup.cfg names the project leaves "
    "setup.cfg read alone; one read for pyproject.toml's dynamic fields fills "
    "none of them; a module of an attr: directive leaves the version unset, "
    "said once per file and process.",
    effect="not-written",
    actor="user",
    advice="Tell the user which file does not parse and the parser's failure, "
    "as the line says. They fix the syntax (setup.py runs as Python 3), try a "
    "newer Python for a file over a limit of the parser, or "
    f"write the value as a literal, and generate again. {_NO_EDIT}",
    subject_key="FILE",
    since=_SINCE,
)

#: What a value read as project metadata must be and is not. The ERROR is
#: refused (a [project] or [tool.poetry] that is no table, a name that is
#: no string); the WARNING twin is the same refusal relayed.
TYPE_ERROR_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: %(field)s is %(got)s, expected %(expected)s",
)
#: The same, for a value left out and the read going on.
TYPE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s is %(got)s, expected %(expected)s; ignored",
)
#: [project] that pyproject-metadata refuses; the failure is its own.
PROJECT_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: not valid [project] metadata; %(failure)s",
)
#: A pyproject-metadata warning given before it refuses the [project];
#: the warning's text is its own.
PROJECT_WARNED_REFUSED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: [project] value pyproject-metadata warns about "
    "(%(failure)s)",
    since="0.26.0",
)
#: A [project] version or requires-python with a number too long to parse.
NUMBER_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: %(field)s has a number over %(number)s digits",
)
#: [project] present with no name, or a blank one.
PROJECT_NO_NAME_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: [project] has no name; read setup.cfg and "
    "setup.py instead",
)
#: A ``setup()`` keyword read from a ``**`` unpack.
KEYWORD_UNPACKED_LINE: Final = _setup_keyword("is not read")
#: The ``setup()`` keyword ``name`` whose value is no literal.
KEYWORD_NOT_LITERAL_LINE: Final = _setup_keyword("is not a literal")
#: Another ``setup()`` keyword whose value is no literal.
KEYWORD_COMPUTED_LINE: Final = _setup_keyword("is not a literal", _UNKNOWN, "0.26.1")
#: A computed ``version`` of an unpacked sdist.
KEYWORD_SDIST_LINE: Final = _setup_keyword(
    "is not a literal", "; PKG-INFO's %(value)s taken", "0.26.1"
)
#: ``name``, stated differently by two calls, either of which may run.
KEYWORD_NAME_DIFFERS_LINE: Final = _setup_keyword(
    "differs between the setup() calls", "; that of %(value)s read", "0.26.1"
)
#: Another ``setup()`` keyword that two calls, either of which may run, give
#: differently (or only one gives).
KEYWORD_DIFFERS_UNKNOWN_LINE: Final = _setup_keyword(
    "differs between the setup() calls", _UNKNOWN, "0.26.1"
)
#: A ``setup()`` keyword one call gives, which another may in its ``**``.
KEYWORD_ELSEWHERE_LINE: Final = _setup_keyword(
    "may differ in a ** of another setup() call", _UNKNOWN, "0.26.1"
)
#: A ``setup()`` keyword whose literal Pitloom does not read.
KEYWORD_UNREAD_LINE: Final = _setup_keyword(
    "has a value Pitloom does not read (%(value)s)"
)
#: A ``setup()`` keyword given a blank string.
KEYWORD_BLANK_LINE: Final = _setup_keyword("is blank")
#: A ``tool.setuptools.dynamic`` requirements entry that is not a
#: ``{file = ...}`` table.
DIRECTIVE_NOT_FILE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s is not a table with 'file'; ignored",
)
#: A ``tool.setuptools.dynamic`` requirements entry given as ``attr``.
DIRECTIVE_ATTR_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s has 'attr', not supported for "
    "requirements; ignored",
)
#: A setup.cfg value holding a '%', of a key Pitloom reads as written.
CFG_PERCENT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s has a percent sign and is not read; ignored",
    since="0.26.1",
)
#: A setup.cfg licence given as a ``file:``, which setuptools refuses.
CFG_FILE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(field)s cannot be a 'file:' directive; ignored",
    since="0.26.1",
)
#: A file a setting lists that is not there.
LISTED_NOT_FOUND_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: listed by %(field)s, not found; skipped",
)
#: A requirements file a setting lists by a name no file can have (a NUL).
LISTED_NO_FILE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: listed by %(field)s, not a file name; skipped",
)

METADATA_INVALID: Final = Message(
    code="metadata-invalid",
    condition="invalid",
    lines=(
        TYPE_ERROR_LINE,
        Line(level="WARNING", template=TYPE_ERROR_LINE.template),
        TYPE_LINE,
        # Twinned: 'loom fragment list' says them as a WARNING and goes on.
        *warning_twins((PROJECT_LINE, NUMBER_LINE)),
        PROJECT_WARNED_REFUSED_LINE,
        PROJECT_NO_NAME_LINE,
        KEYWORD_UNPACKED_LINE,
        KEYWORD_NOT_LITERAL_LINE,
        KEYWORD_COMPUTED_LINE,
        KEYWORD_SDIST_LINE,
        KEYWORD_NAME_DIFFERS_LINE,
        KEYWORD_DIFFERS_UNKNOWN_LINE,
        KEYWORD_ELSEWHERE_LINE,
        KEYWORD_UNREAD_LINE,
        KEYWORD_BLANK_LINE,
        DIRECTIVE_NOT_FILE_LINE,
        DIRECTIVE_ATTR_LINE,
        LISTED_NOT_FOUND_LINE,
        LISTED_NO_FILE_LINE,
        CFG_PERCENT_LINE,
        CFG_FILE_LINE,
    ),
    summary="A project metadata value is not what its format allows: a "
    "[project] that pyproject-metadata refuses (its words), a [project] or "
    "[tool.poetry] that is no table, a name that is no string, a version with "
    "a number too long to parse, a [project] with no name, a value of the "
    "wrong type, a setup() keyword Pitloom cannot read statically or that "
    "several setup() calls give differently, a setup.cfg value with a '%' "
    "where Pitloom reads no interpolation or a licence there that is a 'file:' "
    "directive, a "
    "tool.setuptools.dynamic entry that is no {file = ...} table, or a "
    "requirements file a setting lists that is not there.",
    did=f"{_NOT_WRITTEN} As a WARNING, read on without the value: a wrong "
    "type is ignored; a setup() keyword that is treated as undeclared leaves "
    "the field to setup.cfg, and one whose value only running setup.py tells "
    "leaves it out, setup.cfg's too, as a build may use either, but for a version "
    "that the PKG-INFO of an unpacked sdist states; beside a licence so left out a "
    "licence classifier still counts, and a licence file with nothing that agrees "
    "concludes none; of several setup() calls "
    "that name different projects, one project's are read; a setup.cfg value "
    "that is not read is left out; a [project] with no name "
    "leaves setup.cfg and setup.py to name the project; a listed file not "
    "there gives no requirements; a [tool.poetry] relayed from a Poetry read "
    "skips Poetry's gap-fill, while poetry.lock's pins still apply. 'loom "
    "fragment list' says a refused [project] or too long a number as a "
    "WARNING too, and lists the fragments with SAME_DOCUMENT=-. A warning "
    "pyproject-metadata gives before it refuses the [project] is said as a "
    "WARNING ahead of the ERROR, once per file and text per process.",
    effect="not-written",
    actor="user",
    advice="Tell the user which value is refused or ignored and what was "
    "expected, as the line says; a WARNING leaves the field out of the SBOM "
    "or takes it from another source. They fix the value in the file named "
    f"and generate again. {_NO_EDIT}",
    subject_key="FILE",
    since=_SINCE,
)

#: No name in a Poetry project.
POETRY_NAME_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: neither [tool.poetry] nor [project] has a project name",
)
#: No name in a setuptools project's setup.cfg nor its setup.py.
SETUPTOOLS_NAME_LINE: Final = Line(
    level="ERROR",
    template="DIR=%(dir)s: no project name in setup.cfg [metadata] or a "
    "literal setup(name=...)",
)
#: No name in setup.cfg [metadata], read alone.
SETUP_CFG_NAME_LINE: Final = Line(
    level="ERROR", template="FILE=%(file)s: [metadata] has no project name"
)
#: No literal name in setup.py, read alone.
SETUP_PY_NAME_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: no project name: setup(name=...) is not a string literal",
)

#: A ``[project]`` table with no name, and no setup.cfg or setup.py to read.
PYPROJECT_NAME_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: [project] has no name (PEP 621 requires it)",
    since="0.25.2",
)

#: A pyproject.toml with no table that could name the project.
NO_TABLE_NAME_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: no project name: it has no [project] table and no "
    "[tool.poetry] settings",
    since="0.26.0",
)

#: A pyproject.toml with neither table, and a build backend that refuses it.
BACKEND_NAME_LINE: Final = Line(
    level="ERROR",
    template="FILE=%(file)s: no project name, which the build backend "
    "%(backend)s needs: it has no [project] table and no [tool.poetry] settings",
    since="0.26.1",
)

#: An sdist, or a wheel, whose metadata names no project.
SDIST_NAME_LINE: Final = Line(
    level="WARNING",
    template="ARCHIVE=%(archive)s: no project name read from PKG-INFO or the "
    "[project] table of pyproject.toml; the SBOM names it 'unknown'",
    since="0.26.1",
)
WHEEL_NAME_LINE: Final = Line(
    level="WARNING",
    template="ARCHIVE=%(archive)s: no project name in its METADATA; the SBOM "
    "names it 'unknown'",
    since="0.26.1",
)

PROJECT_NAME_MISSING: Final = Message(
    code="project-name-missing",
    condition="missing",
    lines=(
        *warning_twins((POETRY_NAME_LINE,)),
        # Twinned: 'loom fragment list' says them as a WARNING and goes on.
        *warning_twins(
            (
                SETUPTOOLS_NAME_LINE,
                SETUP_CFG_NAME_LINE,
                SETUP_PY_NAME_LINE,
                PYPROJECT_NAME_LINE,
                BACKEND_NAME_LINE,
            )
        ),
        NO_TABLE_NAME_LINE,
        SDIST_NAME_LINE,
        WHEEL_NAME_LINE,
    ),
    summary="No project name is found where the project's build backend "
    "reads it: a Poetry project names it in neither [tool.poetry] nor "
    "[project]; a [project] table without name, and no setup.cfg or "
    "setup.py to read instead; a pyproject.toml with neither table; "
    "an sdist or wheel whose metadata has none; "
    "a setuptools project in neither setup.cfg [metadata] nor a "
    "setup(name=...) string literal (a name computed by code is not read). A "
    "setup.py that does not parse says metadata-malformed first.",
    did=f"{_NOT_WRITTEN} The setuptools line raises FileNotFoundError, also "
    "carrying the code. A Poetry project is an ERROR, as Poetry refuses it, "
    "and so is a pyproject.toml with neither table whose build backend needs "
    "a name. As a WARNING, said once, for one that needs none (a Poetry "
    "project with package-mode = false; a project of setuptools, or of a "
    "backend that may read the name elsewhere): wrote the "
    "SBOM of a package with an empty name, or the name in setup.cfg or "
    "setup.py, with nothing of [tool.poetry] but what poetry.lock pins. For an "
    "sdist or a wheel, the SBOM names the package 'unknown', with no PURL. "
    "'loom fragment list' says the lines of a [project] or a setuptools "
    "project as a WARNING and lists the fragments with SAME_DOCUMENT=-.",
    effect="not-written",
    actor="user",
    advice="Tell the user that the project has no name Pitloom can read, and "
    "where it looked, as the line says. They declare name in [project] (or "
    "[tool.poetry], setup.cfg [metadata], or setup() as a string literal) "
    f"and generate again. {_NO_EDIT}",
    since=_SINCE,
)

#: [project] metadata pyproject-metadata warns about and accepts; the
#: warning's text is its own.
PROJECT_WARNED_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: [project] value pyproject-metadata warns about "
    "(%(failure)s); kept as written",
)

METADATA_INVALID_KEPT: Final = Message(
    code="metadata-invalid/kept",
    condition="invalid",
    lines=(PROJECT_WARNED_LINE,),
    summary="pyproject-metadata warns about a [project] value it still "
    "accepts (its words): any warning it gives while reading "
    "pyproject.toml, such as a description of several lines, an invalid "
    "extra name, or License :: classifiers beside license-files.",
    did="Kept the value as written, as a build with pyproject-metadata "
    "keeps it. Said once per file and text per process, whatever Python's "
    "warning filter is: under -W ignore it is still said, under -W error "
    "it is said and the run goes on.",
    effect="none",
    actor="user",
    advice="Tell the user what pyproject-metadata warns about, as the line "
    "says; the SBOM holds the value as written. They may fix the value in "
    f"the file named and generate again. {_NO_EDIT}",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    METADATA_MALFORMED,
    METADATA_INVALID,
    METADATA_INVALID_KEPT,
    PROJECT_NAME_MISSING,
)
