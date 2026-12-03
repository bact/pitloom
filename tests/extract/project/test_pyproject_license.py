# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for read_pyproject()'s license-classifier-conflict recovery and
its license-hint-resolution private helpers. Split out of test_pyproject.py
to keep that file under this repo's file-size soft limit.

See also: test_pyproject.py for the rest of read_pyproject()'s
[project]-focused parsing paths; test_pyproject_dynamic.py for PEP 621
``dynamic`` field resolution; test_poetry_pyproject.py for the
[tool.poetry] fallback/override behaviour.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pyproject_metadata import ConfigurationError, License, StandardMetadata

from pitloom.extract.project._pyproject_license import (
    _resolve_license_hint,
    license_from_project_table,
    stated_pyproject_license,
)
from pitloom.extract.project._pyproject_parse import (
    _drop_redundant_license_classifiers,
    _is_license_classifier_conflict,
)
from pitloom.extract.project.pyproject import read_pyproject
from tests._code_records import coded

# ---------------------------------------------------------------------------
# read_pyproject -- PEP 639 SPDX-license/classifier transitional conflict
# ---------------------------------------------------------------------------


def test_read_pyproject_spdx_license_with_redundant_classifier_recovers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A modern SPDX ``license`` string alongside a ``License ::`` classifier
    is a hard error for ``pyproject-metadata`` but a common transitional
    state in PEP 639 migration (colorama, redis-py, httpx, platformdirs and
    virtualenv ship both). ``read_pyproject()`` drops the redundant
    classifier, keeps the SPDX expression and emits a ``WARNING:``.

    Also guards `_is_license_classifier_conflict`'s fragility (it matches
    pyproject-metadata's exception message verbatim): this runs against the
    real, installed pyproject-metadata, so a reworded message fails here
    (``ValueError`` instead of a clean recovery) rather than silently
    degrading in production."""
    content = """
[project]
name = "transitional-license-pkg"
version = "1.0.0"
license = "MIT"
classifiers = [
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
]
"""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "pyproject.toml").write_text(content)
        with caplog.at_level(logging.WARNING):
            metadata, _config = read_pyproject(tmp_path / "pyproject.toml")

    assert metadata.name == "transitional-license-pkg"
    assert metadata.license_name == "MIT"
    assert [code for code, _ in coded(caplog)] == ["license-conflict"]
    assert "kept the expression, dropped the classifiers" in caplog.text


def test_read_pyproject_retry_still_failing_raises_value_error() -> None:
    """If the PEP 639 recovery retry itself fails (an unrecoverable error on
    the second parse), it surfaces as ``ValueError``, neither the raw
    exception nor swallowed. Patches ``_drop_redundant_license_classifiers``
    to a no-op so the retry hits the same classifier conflict again."""
    content = """
[project]
name = "transitional-license-pkg"
version = "1.0.0"
license = "MIT"
classifiers = [
    "License :: OSI Approved :: MIT License",
]
"""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "pyproject.toml").write_text(content)
        with patch(
            "pitloom.extract.project._pyproject_parse"
            "._drop_redundant_license_classifiers",
            side_effect=lambda data: data,
        ):
            with pytest.raises(ValueError, match=r"not valid \[project\] metadata"):
                read_pyproject(tmp_path / "pyproject.toml")


def test_drop_redundant_license_classifiers_ignores_non_list_classifiers() -> None:
    """Defensive branch, not reachable through ``read_pyproject()`` itself
    (pyproject-metadata's own ``validate()`` only raises the classifier-
    conflict error this function recovers from when ``self.classifiers``
    is already iterable-of-strings, so a genuinely non-list value never
    gets this far in the real pipeline) -- exercised directly: a
    malformed ``classifiers`` value is left untouched rather than
    crashing the recovery path."""
    data = {"project": {"name": "pkg", "classifiers": "not-a-list"}}
    assert _drop_redundant_license_classifiers(data) == data


def test_read_pyproject_non_configuration_error_still_raises() -> None:
    """Not every ``StandardMetadata.from_pyproject()`` failure is a
    ``ConfigurationError``: a malformed ``dynamic`` field (a bare string, not
    an array) raises a raw ``AttributeError`` inside pyproject-metadata, which
    surfaces as ``ValueError`` via the sibling ``except Exception`` clause."""
    content = """
[project]
name = "bad-dynamic-pkg"
version = "1.0.0"
dynamic = "version"
"""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "pyproject.toml").write_text(content)
        with pytest.raises(ValueError, match=r"not valid \[project\] metadata"):
            read_pyproject(tmp_path / "pyproject.toml")


def test_is_license_classifier_conflict_rejects_pre_spdx_metadata_version_error() -> (
    None
):
    """pyproject-metadata raises ``ConfigurationError`` with
    ``key == "project.license"`` for *two* failures: the classifier conflict
    this module recovers from, and an SPDX license string paired with an
    explicit pre-2.4 ``metadata_version``. ``.key`` cannot tell them apart, so
    ``_is_license_classifier_conflict`` also checks the message. The second
    case is unreachable through ``read_pyproject()`` (it never pins
    ``metadata_version``; ``auto_metadata_version`` resolves to >= 2.4 for a
    string ``license``), so it is exercised against ``StandardMetadata``."""
    with pytest.raises(ConfigurationError) as excinfo:
        StandardMetadata.from_pyproject(
            {"project": {"name": "pkg", "version": "1.0.0", "license": "MIT"}},
            metadata_version="2.1",
        )
    exc = excinfo.value
    assert exc.key == "project.license"
    assert not _is_license_classifier_conflict(exc)


def test_read_pyproject_genuine_license_error_still_raises() -> None:
    """A ``project.license``-adjacent failure unrelated to the classifier
    conflict (here: ``license-files`` with the legacy dict-style
    ``license = {text = ...}``, a different validation error and key) still
    surfaces as ``ValueError``: the transitional-state recovery covers only
    the one narrow case."""
    content = """
[project]
name = "bad-license-pkg"
version = "1.0.0"
license = {text = "MIT"}
license-files = ["LICENSE"]
"""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "pyproject.toml").write_text(content)
        with pytest.raises(ValueError, match=r"not valid \[project\] metadata"):
            read_pyproject(tmp_path / "pyproject.toml")


# ---------------------------------------------------------------------------
# _resolve_license_hint -- direct unit tests for each licence object shape
# ---------------------------------------------------------------------------


def test_read_pyproject_license_toml_dotted_key_matches_inline_table(
    tmp_path: Path,
) -> None:
    """PEP 621's TOML dotted-key license form (``license.text = "..."``, as in
    apple/tree-sitter-pkl's ``pyproject.toml``; see
    ``tests/fixtures/projects/sampleproject-setuptools-license-dotted/``)
    parses to the same nested dict as the inline-table form (``license =
    {text = "..."}``), so ``read_pyproject()`` needs no special handling:
    both forms resolve to the same ``license_name``."""
    dotted_fixture = (
        Path(__file__).parent.parent.parent
        / "fixtures"
        / "projects"
        / "sampleproject-setuptools-license-dotted"
        / "pyproject.toml"
    )
    dotted_metadata, _ = read_pyproject(dotted_fixture)

    inline_dir = tmp_path / "inline"
    inline_dir.mkdir()
    inline_pyproject = inline_dir / "pyproject.toml"
    inline_pyproject.write_text(
        '[build-system]\nrequires = ["setuptools>=42"]\n'
        'build-backend = "setuptools.build_meta"\n\n'
        "[project]\n"
        'name = "sampleproject-setuptools-license-dotted"\n'
        'version = "0.1.0"\n'
        'license = {text = "Apache-2.0"}\n',
        encoding="utf-8",
    )
    inline_metadata, _ = read_pyproject(inline_pyproject)

    assert dotted_metadata.license_name == inline_metadata.license_name


@pytest.mark.parametrize(
    ("stated", "field"),
    [(SimpleNamespace(text="Terms"), "project.license.text"),
     # pyproject-metadata reads a ``file`` table's content into ``text``
     (License("Terms", Path("L")), "project.license"),
     ({"text": "Terms"}, "project.license.text"),
     ({"file": "L"}, "project.license")],
    ids=["text", "file", "sdist-text", "sdist-file"],
)  # fmt: skip
def test_only_a_text_table_is_project_license_text(stated: Any, field: str) -> None:
    """A ``{text = ...}`` table is ``project.license.text``; a
    ``{file = ...}`` table is ``project.license``, as on the hook."""
    got = (
        license_from_project_table({"license": stated}, lambda _: b"Terms")
        if isinstance(stated, dict)
        else _resolve_license_hint(stated, Path("."))
    )
    assert got[1] == f"Source: pyproject.toml | Field: {field}"


def test_resolve_license_hint_file_object_reads_content() -> None:
    """A License object exposing ``.file`` reads the referenced file's
    content as the detection hint."""
    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        (tmp_path / "LICENSE.txt").write_text("MIT License text", encoding="utf-8")
        license_obj = SimpleNamespace(file="LICENSE.txt")
        hint, base_prov, fallback = _resolve_license_hint(license_obj, tmp_path)
    assert hint == "MIT License text"
    assert base_prov == "Source: LICENSE.txt"
    assert fallback == (None, None)


def test_resolve_license_hint_file_object_missing_file() -> None:
    """A License object whose ``.file`` does not exist on disk: the ``OSError``
    is caught, ``hint`` is ``None``, and the filename is no fallback."""
    license_obj = SimpleNamespace(file="does-not-exist.txt")
    with tempfile.TemporaryDirectory() as d:
        hint, base_prov, fallback = _resolve_license_hint(license_obj, Path(d))
    assert hint is None
    assert base_prov == "Source: pyproject.toml | Field: project.license"
    assert fallback == (None, None)


def test_resolve_license_hint_unrecognised_object() -> None:
    """A license object with neither ``.text`` nor ``.file`` falls through to
    the catch-all branch, stringifying the object as the fallback id."""
    license_obj = object()
    with tempfile.TemporaryDirectory() as d:
        hint, base_prov, fallback = _resolve_license_hint(license_obj, Path(d))
    assert hint is None
    assert base_prov == "Source: pyproject.toml | Field: project.license"
    assert fallback == (str(license_obj), None)


# ---------------------------------------------------------------------------
# stated_pyproject_license -- branches around _resolve_license_hint /
# detect_license_for_project interplay
# ---------------------------------------------------------------------------


_DETECT = "pitloom.extract.project._pyproject_license.stated_license"


def _stated(
    license_obj: object, project_dir: Path, classifiers: list[str] | None = None
) -> tuple[str | None, str | None]:
    return stated_pyproject_license(license_obj, classifiers or [], project_dir)


def test_stated_pyproject_license_hint_none_returns_fallback() -> None:
    """When ``_resolve_license_hint`` cannot produce a hint (missing license
    file), ``stated_pyproject_license`` states no licence, not the name."""
    with tempfile.TemporaryDirectory() as d:
        license_id, prov = _stated(SimpleNamespace(file="missing-license.txt"), Path(d))
    assert license_id is None
    assert prov is None


@pytest.mark.parametrize(
    ("license_obj", "detected", "expected"),
    [
        # LicenseID identified the text: its provenance, method included.
        pytest.param(
            "Some custom license text",
            ("Apache-2.0", "Source: x | Method: licenseid_detection"),
            ("Apache-2.0", "Source: x | Method: licenseid_detection"),
            id="identified",
        ),
        # Not identified: the text as written, from its field (no method).
        pytest.param(
            SimpleNamespace(text="MIT-like text\n", file=None),
            ("MIT-like text\n", None),
            ("MIT-like text\n", "Source: pyproject.toml | Field: project.license.text"),
            id="text-kept",
        ),
        pytest.param(
            "Some Custom License Text",
            ("Some Custom License Text", None),
            ("Some Custom License Text", None),
            id="string-kept",
        ),
        # An id once stripped: the id, from the field it was read from.
        pytest.param(
            SimpleNamespace(text="MIT\n", file=None),
            ("MIT", None),
            ("MIT", "Source: pyproject.toml | Field: project.license.text"),
            id="stripped-id",
        ),
    ],
)
def test_stated_pyproject_license_tags_a_method_only_for_a_detection(
    license_obj: object,
    detected: tuple[str, str | None],
    expected: tuple[str, str | None],
) -> None:
    with tempfile.TemporaryDirectory() as d:
        with patch(_DETECT, autospec=True, return_value=detected) as detect:
            got = _stated(license_obj, Path(d))
    assert got == expected
    # The hint's own source is passed on, for a detection to name it.
    assert detect.call_args.args[1].startswith("Source: pyproject.toml")


_MIT_CLASSIFIER = "License :: OSI Approved :: MIT License"
_CLASSIFIER_SOURCE = "Source: pyproject.toml | Field: project.classifiers"


@pytest.mark.parametrize(
    ("license_obj", "expected"),
    [
        pytest.param(None, ("MIT License", _CLASSIFIER_SOURCE), id="absent"),
        pytest.param(
            SimpleNamespace(text="UNKNOWN", file=None),
            ("MIT License", _CLASSIFIER_SOURCE),
            id="weak",
        ),
        pytest.param("Apache-2.0", ("Apache-2.0", None), id="stated"),
        pytest.param("NONE", ("NONE", None), id="none-is-a-statement"),
    ],
)
def test_a_license_classifier_follows_project_license(
    license_obj: object, expected: tuple[str, str | None]
) -> None:
    """The rule a wheel and an sdist use; a classifier is never dropped as
    redundant when ``project.license`` states nothing or a placeholder."""
    with tempfile.TemporaryDirectory() as d:
        got = _stated(license_obj, Path(d), ["Topic :: Utilities", _MIT_CLASSIFIER])
    assert got == expected


@pytest.mark.parametrize("text", ["MIT License", "MIT License\n"])
def test_license_text_with_or_without_a_trailing_newline_is_declared(
    tmp_path: Path, text: str
) -> None:
    """``{text = "MIT License\\n"}`` gets no ``Method: licenseid_detection`` (so
    no ``hasConcludedLicense``) from a stripped fallback that differs from the
    hint. The text is kept as written."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "p"\nversion = "1"\n'
        f"license = {{text = {text!r}}}\n".replace("'", '"'),
        encoding="utf-8",
    )
    metadata, _ = read_pyproject(tmp_path / "pyproject.toml")
    assert metadata.license_name == text
    assert metadata.provenance["license"] == (
        "Source: pyproject.toml | Field: project.license.text"
    )


@pytest.mark.parametrize(
    ("name", "outside"),
    [("L", False), ("s/../L", False), ("../out", True), ("{out}", True),
     ("link", True)],
    ids=["inside", "dotdot-inside", "dotdot-out", "absolute", "symlink-out"],
)  # fmt: skip
def test_a_license_file_outside_the_project_is_not_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, outside: bool
) -> None:
    """``pyproject-metadata`` reads ``project.license.file`` wherever it points;
    the field is dropped with one ``WARNING:``, worded as for a licence file."""
    project = tmp_path / "p"
    (project / "s").mkdir(parents=True)
    (project / "L").write_text("Inside terms", encoding="utf-8")
    (tmp_path / "out").write_text("Leaked terms", encoding="utf-8")
    if name == "link":
        try:
            (project / "link").symlink_to(tmp_path / "out")
        except OSError:  # Windows without the symlink privilege
            pytest.skip("cannot create a symlink here")
    name = name.format(out=(tmp_path / "out").as_posix())
    (project / "pyproject.toml").write_text(
        f'[project]\nname = "pkg"\nversion = "1"\nlicense = {{file = \'{name}\'}}\n',
        encoding="utf-8",
    )
    with caplog.at_level(logging.WARNING):
        metadata, _ = read_pyproject(project / "pyproject.toml")
        read_pyproject(project / "pyproject.toml", quiet=True)
    assert metadata.license_name == (None if outside else "Inside terms")
    assert caplog.messages == (
        [
            f"FILE={name}: could not read for project.license.file;"
            " outside the project directory"
        ]
        if outside
        else []
    )


def test_a_missing_license_file_is_left_to_pyproject_metadata(tmp_path: Path) -> None:
    """Only a file outside the project is dropped: a missing one still
    fails the parse, as ``pyproject-metadata`` reports it."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "pkg"\nversion = "1"\nlicense = {file = "gone"}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"not valid \[project\] metadata"):
        read_pyproject(tmp_path / "pyproject.toml")


def test_a_license_file_provenance_is_the_same_in_every_checkout(
    tmp_path: Path,
) -> None:
    """An empty licence file is not read again from the path
    ``pyproject-metadata`` joined onto the project directory, which would give
    an absolute ``Source:`` that differs between checkouts."""
    provenance = []
    for project in (tmp_path / "a", tmp_path / "b" / "c"):
        (project / "docs").mkdir(parents=True)
        (project / "docs" / "L").write_bytes(b"")
        (project / "pyproject.toml").write_text(
            '[project]\nname = "pkg"\nversion = "1"\nlicense = {file = "docs/L"}\n',
            encoding="utf-8",
        )
        metadata, _ = read_pyproject(project / "pyproject.toml")
        provenance.append(metadata.provenance["license"])
    assert provenance == ["Source: docs/L"] * 2


@pytest.mark.parametrize(
    ("file", "project_dir", "expected"),
    [("p/docs/L", "p", ("Terms", "Source: docs/L", (None, None))),
     ("{tmp}/p/docs/L", "{tmp}/p", ("Terms", "Source: docs/L", (None, None))),
     ("{tmp}/elsewhere/L", "{tmp}/p", (None, "Source: pyproject.toml | Field:"
                                       " project.license", (None, None)))],
    ids=["relative-dir", "absolute-below", "absolute-not-below"],
)  # fmt: skip
def test_resolve_license_hint_names_the_file_project_relative(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    file: str,
    project_dir: str,
    expected: tuple[str | None, str, tuple[None, None]],
) -> None:
    """The file ``pyproject-metadata`` joined onto the project directory is
    read there, and named relative to it, else by its name alone."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "p" / "docs").mkdir(parents=True)
    (tmp_path / "p" / "docs" / "L").write_text("Terms", encoding="utf-8")
    tmp = tmp_path.as_posix()
    license_obj = SimpleNamespace(text="", file=Path(file.format(tmp=tmp)))
    got = _resolve_license_hint(license_obj, Path(project_dir.format(tmp=tmp)))
    assert got == expected


@pytest.mark.platform
def test_the_conflict_line_names_the_path_given(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "demo"\nversion = "1.0.0"\nlicense = "MIT"\n'
        'classifiers = ["License :: OSI Approved :: MIT License"]\n',
        encoding="utf-8",
    )
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        read_pyproject(pyproject)
    ((code, message),) = coded(caplog)
    assert code == "license-conflict"
    # the path as given, not its name alone
    assert message.split(": ")[0].endswith(str(pyproject))
