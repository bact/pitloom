# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` for an input over a cap
(:func:`pitloom.messages.files.warn_over_cap`), and a drift guard: every cap
Pitloom defines as a module constant is wrapped in a ``Cap`` that its own
module passes to it, or is listed with why not.

See also: tests/test_logging_config.py (the shared log formatting).
"""

from __future__ import annotations

import ast
import logging
import re
from pathlib import Path

import pytest

from pitloom import logging_config
from pitloom.core.source_metadata import model_cap
from pitloom.extract._license_detect import LICENSE_FILE_MAX_BYTES, read_license_members
from pitloom.messages.files import (
    Cap,
    over_cap_of,
    warn_over_cap,
)

_LOG = logging.getLogger("pitloom.test_cap_warnings")


@pytest.mark.parametrize(
    ("cap", "where", "once", "expected"),
    [
        (
            Cap(10, "byte", "usage-scan"),
            "a.py",
            False,
            "FILE=a.py: larger than the 10-byte usage-scan cap; skipped",
        ),
        (
            Cap(3, "entry", "self-reference expansion", "FIELD"),
            "x\n::error::\x1b",
            True,
            "FIELD='x\\n::error::\\x1b': larger than the 3-entry self-reference"
            " expansion cap; skipped",
        ),
        (
            model_cap(Cap(4, "level", "GGUF-array-nesting"), "gguf"),
            "m.gguf",
            True,
            "FORMAT=gguf FILE=m.gguf: larger than the 4-level GGUF-array-nesting"
            " cap; skipped",
        ),
    ],
    ids=["file", "field-escaped-once", "model"],
)
def test_warn_over_cap(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    cap: Cap,
    where: str,
    once: bool,
    expected: str,
) -> None:
    """*where* is escaped (no forged second line); *once* logs a repeat
    at DEBUG; each record carries its cap for a relay."""
    monkeypatch.setattr(logging_config, "_WARNED_ONCE", set())
    with caplog.at_level(logging.DEBUG, logger=_LOG.name):
        warn_over_cap(_LOG, cap, where, once=once)
        warn_over_cap(_LOG, cap, where, once=once)
    levels = [logging.WARNING, logging.DEBUG if once else logging.WARNING]
    assert [r.levelno for r in caplog.records] == levels
    assert caplog.messages == [expected, expected]
    assert [over_cap_of(r) for r in caplog.records] == [(cap, "skipped")] * 2
    assert over_cap_of(logging.makeLogRecord({})) is None


def test_a_licence_file_over_its_cap_warns_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The licence-detection cap, through the shared wording: a project
    read twice in one run (a lock-file re-read) warns once."""
    licence = tmp_path / "LICENSE"
    licence.write_bytes(b"x" * (LICENSE_FILE_MAX_BYTES + 1))
    with caplog.at_level(logging.WARNING):
        assert not read_license_members(tmp_path)
        assert not read_license_members(tmp_path)
    assert caplog.messages == [
        "FILE=LICENSE: larger than the 1048576-byte license-detection cap; not read, "
        "so Pitloom concludes no licence"
    ]
    assert str(tmp_path) not in caplog.text  # named below its project


_DISPLAY = "cuts only what a message or an element name shows"
_SHOWN = "representation: the output text says what was left out"
_NOT_INPUT = "not a cap on input"
_HEURISTIC = "classification: a longer value is not that kind of value"
_SUMMARY = "a summary: the description is a card's opening paragraph, cut short"

#: ``module:constant`` -> why it does not warn through warn_over_cap.
_DEFAULT = "a setting's default"
_ALLOWED = {
    "assemble/spdx3/_fragments_equal.py:MAX_JSON_DEPTH": (
        "a comparison: deeper JSON is not read as the same, and the plain merge "
        "reports a differing value"
    ),
    "assemble/spdx3/_fragments_package_groups.py:_MAX_APART": (
        "a comparison bound: packages past it stay apart, and nothing is lost"
    ),
    "assemble/spdx3/_fragments_package_groups.py:_MAX_RELEASES": (
        "a comparison bound: packages past it stay apart, and nothing is lost"
    ),
    "extract/_license_link.py:_LINKS_MAX": (
        "validity: more links than a system follows is a loop, and is said so"
    ),
    "extract/_license_link.py:_PATH_MAX": (
        "validity: a longer path is none of a system's, and the link is said so"
    ),
    "extract/project/_requirements_files.py:_MAX_ITEM_PARTS": (
        "a bound on joining: a part past it is an item of its own, skipped with "
        "its own dependency-skipped line"
    ),
    "extract/remote/_card_description.py:MAX_DESCRIPTION_CHARS": _SUMMARY,
    "core/run_settings.py:RUN_RECORD_TEXT_MAX": (
        "validity: a scope naming a longer id is malformed, and the record "
        "is not adopted with its own fragment-invalid/provenance line; a "
        "longer PyPI address is refused as pypi-url-invalid"
    ),
    "core/claim/later_words.py:MAX_LATER_WORD": (
        "validity: a longer word is not taken for a later one, so it is "
        "treated as any wrong word"
    ),
    "assemble/spdx3/_license_elements.py:_MAX_NAME_LENGTH": _DISPLAY,
    "assemble/spdx3/deps_pypi.py:_PYPI_LICENSE_FIELD_MAX_LEN": _HEURISTIC,
    "assemble/spdx3/deps_pypi.py:_PYPI_MAX_CONCURRENT_FETCHES": _NOT_INPUT,
    # scanner_wheel.py and dataset_hash.py warn with the configured value's Cap.
    "core/model_extract_limit.py:DEFAULT_MAX_DATASET_HASH_BYTES": _DEFAULT,
    "core/model_extract_limit.py:DEFAULT_MAX_MODEL_EXTRACT_BYTES": _DEFAULT,
    "core/_models_wheel_build_kill.py:_GROUP_POLL_MAX_SECONDS": _NOT_INPUT,
    "core/bounded_run.py:_MAX_POLL_SECONDS": _NOT_INPUT,
    "core/own_process.py:_MAX_ANSWER_BYTES": "over it: file-discovery-unusable",
    "enrich/provenance_kit/_kit_folder.py:INDEX_MAX_BYTES": (
        "over it: the folder is not scanned, said by provenance-scan-no-effect"
    ),
    "enrich/provenance_kit/_kit_cache.py:_REF_MAX_BYTES": (
        "a format rule: a ref holds a 40-hex commit"
    ),
    "enrich/provenance_kit/_kit_reference.py:_MAX_NAMES": (
        "a search bound: past it, whether anything was compared is not known, "
        "and the reason is the wider no-match"
    ),
    "enrich/provenance_kit/_shape.py:REPORT_DEPTH_MAX": (
        "over it: the output is no report, said by provenance-report-malformed"
    ),
    "core/temp_dirs.py:MAX_PATIENCE_SECONDS": _NOT_INPUT,
    "core/_models_wheel_types.py:MAX_BUILD_TIMEOUT_SECONDS": "over it: ERROR",
    "core/provenance_scan_options.py:MAX_SCAN_TIMEOUT_SECONDS": "over it: ERROR",
    "core/_models_wheel_types.py:_ECHO_LIMIT": _DISPLAY,
    "core/_models_wheel_types.py:_MAX_SIGNIFICANT_DIGITS": "over it: ERROR",
    "core/source_metadata.py:SOURCE_METADATA_MAX_DEPTH": _SHOWN,
    "core/claim/numbered_keys.py:_MAX_NUMBER_DIGITS": (
        "over it: the parser gives a problem"
    ),
    "core/rfc8785_text.py:MAX_SAFE_INTEGER": _NOT_INPUT,
    "extract/ai_model/coreml_package.py:_MAX_PARTS": (
        "over it: the path is refused, said by model-unreadable"
    ),
    "core/lfs_pointer.py:LFS_POINTER_MAX_BYTES": "a format rule: longer is content",
    "assemble/spdx3/_run_record_check.py:UNKNOWN_SETTING_MAX": (
        "over it: the record is malformed, which the merge warns of"
    ),
    "assemble/spdx3/_run_record_check.py:DEFAULT_FIELD_MAX": (
        "over it: the record is malformed, which the merge warns of"
    ),
    "core/run_settings.py:LIMIT_SETTINGS": "the limits' names, no cap",
    "core/run_settings.py:READER_LIMIT_SETTINGS": "two settings' names, no cap",
    "core/path_probe.py:NAME_MAX_BYTES": (
        "a file system rule: a longer name cannot exist, so the path is missing"
    ),
    "core/lfs_pointer.py:_MAX_SIZE": "a format rule: git-lfs states no more",
    "core/url_masking/_params.py:MAX_QUERY_MARKS": (
        "classification: such a value is read as a secret and removed, with the "
        "URL's own strip warning"
    ),
    # extract/remote/pypi.py refuses with the configured value's Cap.
    "core/model_extract_limit.py:DEFAULT_MAX_DOWNLOAD_BYTES": "a setting's default",
    "core/pep440.py:MAX_VERSION_NUMBER_DIGITS": (
        "over it: not a version, and the caller's own warning or a string compare"
    ),
    "core/provenance.py:_BUDGET_PARAMETER": (
        "a parameter name (the stage of a validator), not a cap"
    ),
    "core/scalar_text.py:MAX_INTEGER_DIGITS": _SHOWN,
    "core/wheel_dist_info.py:MAX_NAME_CHARS": _HEURISTIC,
    "extract/project/_static_module.py:MAX_ATTR_VERSION_CHARS": (
        "warned by its caller, _setup_cfg_directives.py, with its own Cap of it"
    ),
    # extract/_wheel_container.py and extract/_sdist_container.py warn with
    # their own Cap of it (wheel-name, sdist-name).
    "core/wheel_canonical_name.py:MAX_WHEEL_NAME_CHARS": (
        "warned by its callers, the wheel and sdist containers"
    ),
    "core/wheel_canonical_name.py:_MAX_TAGS": (
        "a format rule: more tags give no canonical name, the kind word"
    ),
    "extract/ai_model/formats/gguf_header.py:MAX_DIMS": (
        "a format rule: ggml refuses more dimensions"
    ),
    "extract/ai_model/hf_tokenizer.py:MAX_DEPTH": (
        "a parser's rule: deeper nesting is json-malformed, as a parser's "
        "recursion limit refuses it"
    ),
    "extract/_file_headers.py:_HEADER_SCAN_MAX_BYTES": "headers lead a file",
    "extract/_file_headers.py:_HEADER_SCAN_MAX_LINES": "headers lead a file",
    "extract/_interrupt_hold.py:HOLD_LIMIT": _NOT_INPUT,
    "extract/_usage_match.py:MAX_TEMPLATE_CHARS": (
        "warned by _usage_attach.py, which knows the script, with its own Cap of it"
    ),
    "extract/_usage_outcomes.py:MAX_SCRIPTS": (
        "a listing bound: the last outcome says how many more, and each script "
        "has its own warning"
    ),
    "extract/_usage_paths.py:_MAX_DEPTH": "over it: the expression gives no edge",
    "extract/_usage_paths.py:_MAX_PATH_CHARS": "over it: the expression gives no edge",
    "extract/_license_each.py:_MAX_KEPT": (
        "a memory bound of a cache: an answer let go is found again"
    ),
    "extract/_license_family.py:_MAX_NAME": (
        "a memory bound of a cache: a longer value is looked up each time"
    ),
    "extract/_license_resolve.py:_MAX_RESOLUTIONS": (
        "a cache size: answers are asked again"
    ),
    "cli/commands/utils.py:_MAX_LIST_ENDS": "a search bound: the text stays as is",
    "extract/_license_classify.py:_MAX_EXPRESSION_LENGTH": _HEURISTIC,
    "extract/_license_notice.py:_MAX_NOTICE_LINE": _HEURISTIC,
    "extract/ai_model/_header_confirm.py:_MAX_GGUF_VERSION": _HEURISTIC,
    "extract/ai_model/safetensors.py:SAFETENSORS_FORMAT_MAX_HEADER_BYTES": _HEURISTIC,
    "extract/remote/_git_folder.py:_HINT_LIMIT": _DISPLAY,
    "extract/remote/_git_redirect.py:MAX_REDIRECTS": "over it: ERROR",
    "extract/remote/_git_redirect.py:PROBE_BUDGET_SECONDS": _NOT_INPUT,
    "extract/remote/_git_run.py:MAX_OUTPUT_BYTES": "over it: ERROR",
    "extract/remote/_http_fetch.py:MAX_REDIRECTS": "over it: ERROR",
    "extract/remote/pypi_select.py:_MAX_NAME": (
        "a format rule: a longer name is no file name, refused with a WARNING"
    ),
    "extract/ai_model/hf_config.py:TOKENIZER_MAX_LENGTH_UNLIMITED": _NOT_INPUT,
    # A larger id number cannot be a mint's, so harvest reserves none for it.
    "id_registry/_counters.py:MAX_ID_NUMBER": "over it: ERROR",
}

_CAP_NAME = re.compile(r"^_?(?:[A-Z0-9]+_)*(?:MAX|CAP|LIMIT|BUDGET)(?:_[A-Z0-9]+)*$")
_SRC = Path(__file__).resolve().parents[1] / "src" / "pitloom"


def _caps(tree: ast.Module) -> list[str]:
    """The module constants of *tree* named as a cap, string ones (message
    templates) and ``Cap(...)`` ones (the cap, wrapped) left out."""
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        template = isinstance(value, ast.Constant) and isinstance(value.value, str)
        if not (template or _calls(value, {"Cap"})):
            names += [t.id for t in targets if isinstance(t, ast.Name)]
    return [name for name in names if _CAP_NAME.match(name)]


def _calls(node: ast.AST, names: set[str]) -> bool:
    """Whether *node* is a call of one of the plain *names*."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in names
    )


def _names(node: ast.AST) -> set[str]:
    """The names and attribute names in *node*."""
    return {
        n.id if isinstance(n, ast.Name) else n.attr
        for n in ast.walk(node)
        if isinstance(n, (ast.Name, ast.Attribute))
    }


def _target(node: ast.AST) -> str | None:
    """The name, or attribute name, an assignment target binds."""
    if isinstance(node, ast.Name):
        return node.id
    return node.attr if isinstance(node, ast.Attribute) else None


def _assigned(node: ast.AST) -> tuple[list[str | None], ast.AST | None]:
    """What an assignment statement *node* binds, and its value."""
    if isinstance(node, ast.Assign):
        return [_target(t) for t in node.targets], node.value
    if isinstance(node, ast.AnnAssign):
        return [_target(node.target)], node.value
    return [], None


def _carried(node: ast.AST, carriers: set[str], holders: set[str]) -> set[str]:
    """The names *node* makes carriers, given those known (:func:`_flow`)."""
    targets, value = _assigned(node)
    if isinstance(node, ast.Call) and _calls(node, {"warn_over_cap", *holders}):
        return {n for arg in [*node.args, *node.keywords] for n in _names(arg)}
    if value is not None and carriers.intersection(targets):
        return _names(value)
    if isinstance(node, ast.FunctionDef) and node.name in carriers:
        return {
            n
            for returned in ast.walk(node)
            if isinstance(returned, ast.Return) and returned.value is not None
            for n in _names(returned.value)
        }
    return set()


def _flow(trees: list[ast.Module]) -> tuple[set[str], set[str]]:
    """The carriers and holders of *trees*, to a fixed point. A carrier is
    a name or attribute in the arguments of ``warn_over_cap`` or of a
    holder, or one in a value assigned to a carrier or returned by a
    function that is one; a holder, a class keeping a carrier attribute
    (``self.cap = cap``)."""
    carriers: set[str] = set()
    holders: set[str] = set()
    size = -1
    while size != len(carriers) + len(holders):
        size = len(carriers) + len(holders)
        for node in (n for tree in trees for n in ast.walk(tree)):
            carriers |= _carried(node, carriers, holders)
            if isinstance(node, ast.ClassDef) and any(
                isinstance(t, ast.Attribute) and t.attr in carriers
                for n in ast.walk(node)
                for t in getattr(n, "targets", [])
            ):
                holders.add(node.name)
    return carriers, holders


def _warned(
    call: ast.Call,
    parents: dict[ast.AST, ast.AST],
    carriers: set[str],
    holders: set[str],
) -> bool:
    """Whether the ``Cap(...)`` *call* reaches ``warn_over_cap``: as an
    argument of it or of a holder, assigned to a carrier, or returned by a
    function that is one."""
    node: ast.AST = call
    while node in parents and not isinstance(node, ast.stmt):
        node = parents[node]
        if _calls(node, {"warn_over_cap", *holders}):
            return True
    if carriers.intersection(_assigned(node)[0]):
        return True
    if not isinstance(node, ast.Return):
        return False
    while not isinstance(node, ast.FunctionDef):
        node = parents[node]
    return node.name in carriers


def _routed(tree: ast.Module, carriers: set[str], holders: set[str]) -> set[str]:
    """The names in the limit of each ``Cap(...)`` of *tree*, imported from
    :mod:`pitloom.messages.files`, whose value reaches ``warn_over_cap``
    (:func:`_warned`), given the *carriers* and *holders* of every module
    (:func:`_flow`)."""
    if not any(
        isinstance(node, ast.ImportFrom)
        and node.module == "pitloom.messages.files"
        and any(alias.name == "Cap" for alias in node.names)
        for node in ast.walk(tree)
    ):
        return set()
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    return {
        name
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and _calls(node, {"Cap"})
        and node.args
        and _warned(node, parents, carriers, holders)
        for name in _names(node.args[0])
    }


_IMPORT = "from pitloom.messages.files import Cap, over_cap_of, warn_over_cap\n"


@pytest.mark.parametrize(
    ("source", "routed"),
    [
        ("warn_over_cap(log, Cap(A, 'b', 'c'), w)", {"A"}),
        ("C = Cap(A, 'b', 'c')\ndef f():\n    warn_over_cap(log, C, w)", {"A"}),
        ("c = Cap(A, 'b', 'c') if x else Cap(B, 'b', 'c')\nwarn_over_cap(log, c, w)",
         {"A", "B"}),
        ("class O(Exception):\n    def __init__(self, cap):\n        self.cap = cap\n"
         "try:\n    raise O(Cap(A, 'b', 'c'))\nexcept O as o:\n"
         "    warn_over_cap(log, o.cap, w)", {"A"}),
        ("C = Cap(A * n, 'b', 'c')\nc = C if x else D\nwarn_over_cap(log, c, w)",
         {"A", "n"}),
        ("def f():\n    if x:\n        return Cap(A, 'b', 'c')\n"
         "warn_over_cap(log, f(), w)", {"A"}),
        ("self.c = Cap(A, 'b', 'c')\nwarn_over_cap(log, self.c, w)", {"A"}),
        ("C = Cap(A, 'b', 'c')\ndef f():\n    return L(C)\nT = {1: f()}\n"
         "s = T[1]\nwarn_over_cap(log, s, w)", {"A"}),
        ("C = Cap(A, 'b', 'c')\nwarn_over_cap(log, D, w)", set()),
        ("f(Cap(A, 'b', 'c'))\nwarn_over_cap(log, D, w)", set()),
        ("def f():\n    return Cap(A, 'b', 'c')\nwarn_over_cap(log, g(), w)", set()),
    ],
    ids=["argument", "named", "either", "held", "assigned-into", "returned",
         "attribute", "returned-inside", "never-passed", "passed-elsewhere",
         "returned-elsewhere"],
)  # fmt: skip
def test_routed_needs_the_cap_passed_to_the_helper(
    source: str, routed: set[str]
) -> None:
    """The guard's own rows: a ``Cap`` counts only when its value reaches
    ``warn_over_cap``, not when one is merely built."""
    tree = ast.parse(_IMPORT + source)
    assert _routed(tree, *_flow([tree])) == routed
    bare = ast.parse(source)
    assert _routed(bare, *_flow([bare])) == set()  # not the shared Cap


def test_every_cap_warns_through_the_shared_helper() -> None:
    """Each cap constant is wrapped in a ``Cap`` whose value reaches
    :func:`~pitloom.messages.files.warn_over_cap`, in any module
    (:func:`_routed`), or is listed with a reason; no listed entry is
    stale. Static: it proves the call is written, not that it is reached
    (each cap's own tests drive the warning)."""
    modules = {
        path.relative_to(_SRC).as_posix(): ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(_SRC.rglob("*.py"))
        if path.relative_to(_SRC).parts[0] != "messages"  # the catalogue's own
    }
    carriers, holders = _flow(list(modules.values()))
    unrouted: set[str] = set()
    routed: set[str] = set()
    for module, tree in modules.items():
        passed = _routed(tree, carriers, holders)
        for name in _caps(tree):
            (routed if name in passed else unrouted).add(f"{module}:{name}")
    assert len(routed) >= 20
    assert len(routed | unrouted) > 40  # the scan does find the caps
    assert sorted(unrouted - set(_ALLOWED)) == []  # route it, or list why not
    assert sorted(set(_ALLOWED) - unrouted) == []  # stale entries
