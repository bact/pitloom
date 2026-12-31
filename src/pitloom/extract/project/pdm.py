# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""PDM-backend-backed dynamic-version resolution.

PDM-backend is PEP 621-native -- ``read_pyproject()``'s generic
``StandardMetadata.from_pyproject`` path already handles a PDM project's
``[project]`` table on its own. The one gap this module closes is PEP 621
``dynamic = ["version"]`` resolved via ``[tool.pdm.version]``, which only
pdm-backend's own resolution logic knows how to interpret (``source =
"file"``: read a version string out of a named file; ``source = "scm"``:
derive it from a Git tag).

Delegates to ``pdm.backend.hooks.version.DynamicVersionBuildHook``'s
``resolve_version_from_file``/``resolve_version_from_scm`` methods
directly -- the exact functions a real PDM build calls -- rather than
re-implementing their file/regex or SCM-tag logic by hand.

``source = "call"`` (an arbitrary ``module:attr`` callable) is
deliberately **not** resolved: unlike ``"file"``/``"scm"``, invoking it
would execute project code merely to read a version number, which
:mod:`pitloom.extract.project.setuptools` treats as out of scope for the same
reason (its ``setup.py`` AST-scan never executes the file either). Left
unresolved with a ``WARNING:`` instead. A ``version_format`` of the project and
a filter in its repository's Git settings run in a real build's ``"scm"`` too,
and a ``pattern``, ``tag_regex`` or Mercurial ``tag_filter`` of its own is a
regular expression that can take time without end: each is resolved only where
the user allowed a build, and never in a Git URL's clone.

**Caveat inherent to delegating to pdm-backend itself** (not specific to
this module): simply constructing ``pdm.backend.base.Builder(project_dir)``
executes the top-level code of a project's ``[tool.pdm.build] custom-hook``
file (``pdm_build.py``), which may set what the version is read from. The
builder loads it only where the user allowed a build, as a real build does
(:func:`pitloom.core._models_wheel_pdm.wheel_builder`).

See also: :mod:`pitloom.core._models_wheel_pdm` (the sibling wheel
file-discovery module, sharing this same ``Builder``/``Context``
construction pattern); :mod:`pitloom.extract.project.pyproject_dynamic` (the caller).
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, TypeAlias

from pitloom.core import claim as cm
from pitloom.core._project_code import ProjectCode, project_code
from pitloom.core.claim_entry import claims_entry
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.discovery_limit import DiscoveryTimeoutError
from pitloom.core.field_origin import backend_tool
from pitloom.core.internal_error import reraise_internal
from pitloom.core.stdout_guard import printing_to_stderr
from pitloom.core.vcs_ask import (
    RepositoryFilterError,
    RepositoryTimeoutError,
    RepositoryUnansweredError,
    ask_for_pdm,
    say_unanswered,
)
from pitloom.extract.project._pdm_version_process import resolved_in_own_process
from pitloom.extract.project._setup_cfg_directives import (
    listed_file_readable,
    project_file_source,
    read_listed_file,
)
from pitloom.extract.project._unresolved_version import table_at
from pitloom.messages import emit
from pitloom.messages.dynamic_fields import (
    DYNAMIC_FIELD_NEEDS_BUILD,
    DYNAMIC_FIELD_UNUSABLE,
    PDM_FAILED_LINE,
    PDM_PATTERN_BUILD_LINES,
    PDM_PATTERN_LINE,
    PDM_SOURCE_BUILD_LINES,
    PDM_SOURCE_LINE,
)

if TYPE_CHECKING:
    from pitloom.messages import Line, Twins

    #: A version source left to a build, and the line that tells of it.
    UnreadVersions: TypeAlias = list[tuple[str, Line | Twins[Line]]]

log = logging.getLogger(__name__)

_RESOLVABLE_SOURCES = frozenset({"file", "scm"})
#: What the line of a resolution past the time limit says was done.
NOT_RECORDED = "version not recorded"
#: The source returned for a version that Git was asked and no answer came in
#: time (or, of an ``scm`` one, no time was left): none is taken from elsewhere.
PDM_UNANSWERED: Final = "no answer from version control"
#: Those that run code of the project, only where a build is allowed.
_FORMATTED = "scm with version_format"
_FILTERED = "scm with a filter in the Git settings"
_PATTERNED = "file with a pattern of the project's own"
_TAG_PATTERNED = "scm with a tag_regex of the project's own"
_HG_FILTERED = "scm with a tag_filter in a Mercurial repository"
_PATTERN_REFUSALS = (_PATTERNED, _TAG_PATTERNED, _HG_FILTERED)

#: The same as pdm-backend writes it: written out in a project's ``pattern``,
#: it is no pattern of the project's own.
_PDM_DEFAULT_PATTERN = r"^(?:__version__|VERSION)\s*=\s*[\"'](.+?)[\"']\s*(?:#.*)?$"

#: The label of the repository a ``source = "scm"`` version is made from
#: (pdm-backend asks Git, else Mercurial, and does not say which, nor
#: which repository answered).
SCM_LABEL = "scm"

#: pdm-backend's own pattern of a version assignment (``source = "file"``
#: with no ``pattern``), the name it matched kept: the claim's location.
_VERSION_ASSIGNMENT = re.compile(
    r"^(__version__|VERSION)\s*=\s*[\"'](.+?)[\"']\s*(?:#.*)?$", re.MULTILINE
)


def _assigned_name(project_dir: Path, options: dict[str, Any]) -> str | None:
    """The name pdm-backend's default pattern matched in the file of
    ``source = "file"`` (``__version__`` or ``VERSION``); ``None`` with a
    ``pattern`` of the project's own, or none found."""
    if options.get("pattern") not in (None, _PDM_DEFAULT_PATTERN):
        return None
    _, text = read_listed_file(project_dir, options["path"], "tool.pdm.version.path")
    match = _VERSION_ASSIGNMENT.search(text or "")
    if match is None:
        return None
    return match.group(1)


def _pdm_entry(
    project_dir: Path, source: str, options: dict[str, Any], tool: str
) -> str:
    """The entry of a version pdm-backend (*tool*) resolved from *source*:
    for ``file``, the claim that the file states it, ``parsed`` at the name
    matched (``module-attribute``); for ``scm``, the version it made from
    the repository's tags (``vcs-tag``, ``synthesized``, ruled 2026-12-08:
    ``sbom-tool``, ``inferred``)."""
    if source == "file":
        claim = cm.Claim(
            field="version",
            source=project_file_source(
                options["path"], project_dir, _assigned_name(project_dir, options)
            ),
            asserter=cm.ORIGINATOR,
            method=cm.PARSED,
            technique=cm.TECHNIQUE_MODULE_ATTRIBUTE,
            tool=tool,
            basis=cm.DECLARED,
        )
    else:
        claim = cm.Claim(
            field="version",
            source=cm.SourceRef(label=SCM_LABEL, kind=cm.KIND_REPOSITORY),
            asserter=cm.SBOM_TOOL,
            method=cm.SYNTHESIZED,
            technique=cm.TECHNIQUE_VCS_TAG,
            tool=tool,
            basis=cm.INFERRED,
        )
    return claims_entry(claim)


def _version_file_inside(project_dir: Path, version_config: dict[str, Any]) -> bool:
    """Whether pdm-backend may read the ``source = "file"`` *path*: not
    when it is present but outside *project_dir*, not a regular file or
    over the cap
    (:func:`~pitloom.extract.project._setup_cfg_directives.listed_file_readable`,
    which warns about it). A missing or non-string one is left to
    pdm-backend to report, as is its encoding."""
    path = version_config.get("path")
    if not isinstance(path, str):
        return True
    return listed_file_readable(project_dir, path, "tool.pdm.version.path")


def _own_pattern(
    project_dir: Path, source: str, version_config: dict[str, Any]
) -> str | None:
    """Which of :data:`_PATTERN_REFUSALS` *source* is: one that has a regular
    expression the project wrote run, which can take time without end with
    nothing to stop it. pdm-backend runs a ``pattern`` and a ``tag_regex`` in
    this process, and gives ``tag_filter`` to Mercurial as one (Git takes it
    as a glob). ``None`` with pdm-backend's own, or none."""
    if source == "file":
        pattern = version_config.get("pattern")
        own = bool(pattern) and pattern != _PDM_DEFAULT_PATTERN
        return _PATTERNED if own else None
    if source != "scm" or os.environ.get("PDM_BUILD_SCM_VERSION"):
        return None
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version.scm import DEFAULT_TAG_REGEX

    if version_config.get("tag_regex") not in (None, "", DEFAULT_TAG_REGEX.pattern):
        return _TAG_PATTERNED
    root = project_dir.resolve()
    if version_config.get("tag_filter") and any(
        (folder / ".hg").is_dir() for folder in (root, *root.parents)
    ):
        return _HG_FILTERED
    return None


def pattern_refused(
    project_dir: Path, data: dict[str, Any], allow_build: bool | None
) -> bool:
    """Whether the version is left unread for a pattern of the project's own
    (:func:`_own_pattern`): no version is then guessed from another file."""
    version_config = table_at(data, "tool", "pdm", "version")
    if not version_config:
        return False
    code = project_code(allowed=allow_build)
    found = _version_source(project_dir, version_config, code)
    return found in _PATTERN_REFUSALS


def _version_source(
    project_dir: Path, version_config: dict[str, Any], code: ProjectCode
) -> str | None:
    """The source of the version that *version_config* names, else a ``path``
    that exists; ``None`` for none, or a file out of the project. An SCM one
    with a ``version_format``, a function of the project, and one with a
    pattern of its own (:func:`_own_pattern`) are no
    :data:`_RESOLVABLE_SOURCES`, but where the project's *code* runs or the
    environment variable gives the version, which is not formatted."""
    source: str | None = version_config.get("source")
    if not source:
        path = version_config.get("path")
        named = isinstance(path, str) and path and (project_dir / path).exists()
        source = "file" if named else None
    if source == "file" and not _version_file_inside(project_dir, version_config):
        return None
    formatted = source == "scm" and "version_format" in version_config
    if formatted and not (code.runs or os.environ.get("PDM_BUILD_SCM_VERSION")):
        return _FORMATTED
    pattern = None
    if source is not None and not code.runs:
        pattern = _own_pattern(project_dir, source, version_config)
    return pattern or source


def _ask_at_the_root(builder: Any, project_dir: Path) -> None:
    """Have pdm-backend's *builder* ask Git at the root of the clone that holds
    *project_dir*; nothing out of a clone. Git takes settings, which can name a
    program, from the directory it is asked in: the root's are those Pitloom's
    own clone wrote, a folder of the clone may hold others."""
    if not in_remote_clone():
        return
    # pylint: disable-next=import-outside-toplevel
    from pitloom.core._models_wheel_clone import clone_root

    builder.location = Path(clone_root(project_dir))


def _version_context(builder: Any, project_dir: Path) -> Any:
    """The context in which pdm-backend's *builder* resolves the version of
    *project_dir*."""
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.base import Context

    # A plain Context, never through Builder.build_context() -- that
    # helper mkdir()s dist_dir as a build-time side effect. Neither
    # resolve_version_from_file nor resolve_version_from_scm reads
    # dist_dir, so pointing it at project_dir (already on disk, never
    # written to) keeps this a pure declarative read.
    #
    # build_dir is not read here either (only written by
    # resolve_version_from_scm's write_to option, which the caller strips). It
    # points at a path that never exists, not project_dir /
    # ".pdm-build", so a pdm-backend that starts *reading* build_dir
    # (e.g. caching) cannot pick up stale content from a real build,
    # the same guard as _models_wheel_pdm.py's build_dir.
    return Context(
        build_dir=Path(tempfile.gettempdir()) / f"pitloom-unused-{uuid.uuid4().hex}",
        dist_dir=project_dir,
        kwargs={},
        builder=builder,
    )


# pylint: disable-next=too-many-arguments
def _tell_needs_build(
    project_dir: Path,
    source: str,
    code: ProjectCode,
    *,
    quiet: bool,
    said: set[str] | None,
    later: UnreadVersions | None,
) -> None:
    """Tell that the version's *source* is resolved by project code alone, and
    by which option where one lets it run (*code*): put in *later* for the
    caller to say, else said here, as *quiet* and *said* have it."""
    offered = code is ProjectCode.LEFT_OUT and not in_remote_clone()
    if source in _PATTERN_REFUSALS:
        line = PDM_PATTERN_BUILD_LINES if offered else PDM_PATTERN_LINE
    elif offered and source in (_FORMATTED, _FILTERED):
        line = PDM_SOURCE_BUILD_LINES
    else:
        line = PDM_SOURCE_LINE
    if later is not None:
        later.append((source, line))
        return
    _add_version(said)
    if quiet:
        return
    emit(
        log,
        DYNAMIC_FIELD_NEEDS_BUILD,
        logging.WARNING,
        line=line,
        file=project_dir / "pyproject.toml",
        value=source,
    )


def _add_version(said: set[str] | None) -> None:
    if said is not None:
        said.add("version")


def resolved(
    project_dir: Path, source: str, version_config: dict[str, Any], code: ProjectCode
) -> tuple[str, dict[str, Any]]:
    """The version pdm-backend resolves from *source*, a file or an SCM, and
    the options it took. Git is asked as in a build where the project's *code*
    runs, else with settings that start no program.

    Raises:
        pitloom.core.vcs_ask.RepositoryFilterError: Git would start a filter
            of the repository, and no code runs.
    """
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import DynamicVersionBuildHook

    # pylint: disable-next=import-outside-toplevel
    from pitloom.core._models_wheel_guard import discovery_deadline, exits_fail

    # pylint: disable-next=import-outside-toplevel
    from pitloom.core._models_wheel_pdm import wheel_builder

    options = {k: v for k, v in version_config.items() if k != "source"}
    if source == "scm":
        # resolve_version_from_scm() unconditionally writes the
        # resolved version to context.build_dir when write_to is
        # set -- a real disk write this pure metadata read must
        # never trigger (the same side effect
        # _models_wheel_pdm.py's discover() avoids by skipping
        # initialize() entirely). Stripping write_to/write_template
        # here still resolves the version correctly; it only
        # suppresses the file write pdm-backend does as a side
        # effect of resolving it.
        options.pop("write_to", None)
        options.pop("write_template", None)
    with (
        printing_to_stderr() if code.runs else ask_for_pdm(),
        exits_fail(),
        discovery_deadline(project_dir, NOT_RECORDED),
    ):
        # WheelBuilder, not the plain Builder base: Builder never sets
        # its own `target` class attribute (no default at all), and
        # resolve_version_from_scm()'s write path (see options-stripping
        # below) reads context.target -- accessing it on a plain Builder
        # raises AttributeError, silently losing the resolved version
        # for any project using `source = "scm"` together with
        # `write_to` (a common, documented PDM idiom for auto-embedding
        # a _version.py). WheelBuilder sets target = "wheel", same as
        # the sibling _models_wheel_pdm.py discovery module already
        # uses, so this attribute is always defined.
        #
        # Where no code runs, no line names the hooks: that of the file list does.
        loaded = code if code.runs else ProjectCode.UNUSED
        builder = wheel_builder(project_dir, code=loaded)
        context = _version_context(builder, project_dir)
        if source == "scm":
            _ask_at_the_root(builder, project_dir)
        resolve = getattr(DynamicVersionBuildHook(), f"resolve_version_from_{source}")
        return str(resolve(context, **options)), options


# pylint: disable-next=too-many-arguments,too-many-return-statements
def resolve_pdm_dynamic_version(
    project_dir: Path,
    data: dict[str, Any],
    dynamic_fields: list[str],
    *,
    quiet: bool = False,
    said: set[str] | None = None,
    allow_build: bool | None = None,
    own_process: bool = False,
    later: UnreadVersions | None = None,
) -> tuple[str | None, str | None]:
    """Resolve PDM's dynamic ``version`` field from ``[tool.pdm.version]``.

    Returns ``(version, provenance_source)``, or ``(None, None)`` when
    ``"version"`` isn't dynamic, no ``[tool.pdm.version]`` table is
    present, the declared ``source`` is ``"call"`` or unrecognised, or
    resolution otherwise fails (logged as a ``WARNING:``, never raised --
    the caller falls back to its own generic dynamic-version heuristic).
    ``(None,`` :data:`PDM_UNANSWERED` ``)`` when the time limit passed instead
    of an answer about the repository: the caller takes no version from
    elsewhere.

    ``quiet`` suppresses this resolution's own ``WARNING:`` lines (default
    ``False``) -- for a caller re-reading the same file a second time; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``. *said*
    gets ``"version"`` when such a line tells of it, *quiet* or not.
    *allow_build*: see :func:`pitloom.extract.project.read_project`.
    *own_process*: pdm-backend reads the file in a process of its own, within
    the time limit on file discovery, as it matches ``license-files`` patterns.
    So it does whenever the project's code runs.
    *later* gets a source left to a build, *quiet* or not, in place of its
    line and *said*: a source read later may still give the version.
    """
    if "version" not in dynamic_fields:
        return None, None

    version_config = table_at(data, "tool", "pdm", "version")
    if not version_config:
        return None, None

    code = project_code(allowed=allow_build)
    source = _version_source(project_dir, version_config, code)
    if source is None:
        return None, None
    if source not in _RESOLVABLE_SOURCES:
        _tell_needs_build(
            project_dir, source, code, quiet=quiet, said=said, later=later
        )
        return None, None

    try:
        # What the project's code leaves behind (a thread, an exit handler) ends
        # with that process, and prints nothing to this one's stdout.
        if own_process or code.runs:
            version, options = resolved_in_own_process(
                log,
                project_dir,
                source,
                version_config,
                code,
                over_limit=NOT_RECORDED,
                quiet=quiet,
            )
        else:
            version, options = resolved(project_dir, source, version_config, code)
    except RepositoryFilterError:
        _tell_needs_build(
            project_dir, _FILTERED, code, quiet=quiet, said=said, later=later
        )
        return None, None
    except (RepositoryTimeoutError, RepositoryUnansweredError):
        _add_version(said)
        if not quiet:
            say_unanswered(project_dir, NOT_RECORDED)
        return None, PDM_UNANSWERED
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        _add_version(said)
        # One past the time limit was said.
        if not quiet and not isinstance(exc, DiscoveryTimeoutError):
            emit(
                log,
                DYNAMIC_FIELD_UNUSABLE,
                logging.WARNING,
                line=PDM_FAILED_LINE,
                file=project_dir / "pyproject.toml",
                failure=exc,
            )
        timed_out = isinstance(exc, DiscoveryTimeoutError) and source == "scm"
        return None, PDM_UNANSWERED if timed_out else None

    return version, _pdm_entry(
        project_dir, source, options, backend_tool("pdm-backend")
    )
