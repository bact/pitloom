# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence lines where a user meets them: ``loom project`` on stderr
with their ``[code]``, the library's records, the Hatchling hook, a
licence file that is only a notice (``license-ambiguous/notice``, once per
file), and LicenseID's database missing or unusable (one ``WARNING:`` per
process for both, no home directory included).

See also: tests/messages/test_licences.py (the readers),
tests/test_licence_db_missing_surfaces.py (a missing database on every
surface).
"""

from __future__ import annotations

import functools
import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import pytest
from licenseid import LicenseDetector

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.extract import _license_text_match
from pitloom.extract._license import license_from_candidates
from pitloom.extract._license_detect import LicenseCandidate
from pitloom.extract._license_entries import file_origin
from pitloom.extract._license_text_match import detect_license_from_text
from pitloom.extract.remote._hub_files import HubFiles
from pitloom.extract.remote._hub_outcomes import FileOutcomes
from pitloom.extract.remote.huggingface_fetch import _detect_license_from_hf_files
from tests._code_records import coded
from tests._license_graph import dependency_graph
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "license-texts"

_MIT = '"License :: OSI Approved :: MIT License"'
_GPL2 = '"License :: OSI Approved :: GNU General Public License v2 or later (GPLv2+)"'
_BSD = '"License :: OSI Approved :: BSD License"'
_APACHE = '"License :: OSI Approved :: Apache Software License"'
_TEXT = "Permission is hereby granted, free of charge, to any person " * 5


def _project(root: Path, table: str, licence: str | None = None) -> Path:
    """A Hatchling project whose ``[project]`` table adds *table*, with a
    ``LICENSE`` of *licence* when given."""
    root.mkdir()
    if licence is not None:
        (root / "LICENSE").write_bytes(licence.encode("utf-8"))
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        f'[project]\nname = "demo"\nversion = "1.0.0"\n{table}\n',
        encoding="utf-8",
    )
    (root / "demo").mkdir()
    (root / "demo" / "__init__.py").write_text("", encoding="utf-8")
    return root


_CLI_CASES = [
    (
        'license = "MIT OR"',
        "WARNING: FIELD=project.license LICENSE='MIT OR': malformed SPDX license "
        "expression (parse failed: Unexpected 'OR'); recorded as licence text "
        "[license-expression-malformed]",
    ),
    (
        f'license = "MIT"\nclassifiers = [{_MIT}]',
        "; kept the expression, dropped the classifiers (PEP 639 transitional "
        "state) [license-conflict]",
    ),
    (
        f'license = "MIT"\nclassifiers = [{_APACHE}]',
        "FILE=pyproject.toml: the SPDX license expression MIT does not name the "
        f"licence of the classifiers {_APACHE.replace(chr(34), chr(39))}; kept the "
        "expression, dropped the classifiers [license-conflict]",
    ),
    (
        f"classifiers = [{_MIT}, {_BSD}]",
        "; each declared, none concluded [license-ambiguous]",
    ),
]


@pytest.mark.parametrize(
    ("table", "line"), _CLI_CASES, ids=["malformed", "conflict", "differs", "ambiguous"]
)
def test_loom_project_prints_the_line_with_its_code(
    table: str,
    line: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _project(tmp_path / "p", table)
    out = tmp_path / "sbom.spdx3.json"
    argv = ["loom", "project", str(root), "-o", str(out), "--offline"]
    monkeypatch.setattr(
        sys, "argv", [*argv, "--creation-datetime", "2026-01-01T00:00:00Z"]
    )
    assert main() == 0
    err = capsys.readouterr().err.splitlines()
    code = line.rpartition(" ")[2]
    assert [ln for ln in err if ln.endswith(code)] == [
        ln for ln in err if ln.endswith(line) and ln.startswith("WARNING: ")
    ]
    assert sum(ln.endswith(code) for ln in err) == 1


def _generate(root: Path) -> None:
    generate_project_sbom(
        root,
        output_path=root.parent / "sbom.spdx3.json",
        creation_metadata=CreationMetadata(),
        offline=True,
    )


def _build(root: Path) -> None:
    """One wheel's run of the Hatchling hook."""
    build_data: dict[str, Any] = {}
    hook = make_hook(str(root), {})
    hook.initialize("standard", build_data)
    hook.finalize("standard", build_data, "")


_AGREES = (
    "an SPDX license expression and License :: classifiers both state a licence; "
    "kept the expression, dropped the classifiers (PEP 639 transitional state)"
)


def _differs(expression: str, *classifiers: str) -> str:
    named = ", ".join(repr(one.strip('"')) for one in classifiers)
    return (
        f"the SPDX license expression {expression} does not name the licence of the "
        f"classifiers {named}; kept the expression, dropped the classifiers"
    )


@pytest.mark.parametrize("surface", [_generate, _build], ids=["library", "hook"])
@pytest.mark.parametrize(
    ("stated", "classifiers", "text"),
    [
        ("MIT", [_MIT], _AGREES),
        ("MIT", [_APACHE], _differs("MIT", _APACHE)),
        ("MIT", [_MIT, _BSD, _APACHE], _differs("MIT", _APACHE, _BSD)),
        ("LicenseRef-Acme", [_BSD], _AGREES),
        ("LicenseRef-Acme OR MIT", [_BSD], _AGREES),
        ("GPL-2.0-or-later WITH Classpath-exception-2.0", [_GPL2], _AGREES),
        ("GPL-2.0-with-GCC-exception", [_GPL2], _AGREES),
        (
            "Apache-2.0 WITH LLVM-exception",
            [_MIT],
            _differs("Apache-2.0 WITH LLVM-exception", _MIT),
        ),
        ("MIT", ['"License :: OSI Approved"'], None),
    ],
    ids=[
        "agrees",
        "differs",
        "one-of-three",
        "cannot-tell",
        "cannot-tell-one",
        "with-an-exception",
        "exception-in-the-id",
        "exception-of-another",
        "category",
    ],
)
def test_an_expression_beside_classifiers_has_the_line_of_what_they_name(
    surface: Callable[[Path], None],
    stated: str,
    classifiers: list[str],
    text: str | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One line on each surface, of the licence stated twice or of the
    classifiers that name another; the command line's is in _CLI_CASES."""
    table = f'license = "{stated}"\nclassifiers = [{", ".join(classifiers)}]'
    root = _project(tmp_path / "p", table)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        surface(root)
    said = [text for code, text in coded(caplog) if code == "license-conflict"]
    assert [one.partition(": ")[2] for one in said] == ([text] if text else [])
    assert all(one.partition(": ")[0].endswith("pyproject.toml") for one in said)


def test_the_hook_says_several_classifiers_are_ambiguous(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p", f"classifiers = [{_MIT}, {_BSD}]")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _build(root)
    assert [code for code, _ in coded(caplog)].count("license-ambiguous") == 1


def test_a_missing_then_unusable_database_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing stated: the missing database's ``WARNING:`` and an unusable
    one's share one key, so the second is ``DEBUG``."""
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"")
    with caplog.at_level(logging.DEBUG, logger=_license_text_match.__name__):
        for path in (tmp_path / "none.db", broken):
            real = functools.partial(LicenseDetector, db_path=str(path))
            monkeypatch.setattr(_license_text_match, "LicenseDetector", real)
            assert detect_license_from_text(_TEXT) is None
    said = [r for r in caplog.records if "licenseid database" in r.getMessage()]
    assert [r.levelno for r in said] == [logging.WARNING, logging.DEBUG]
    assert coded(caplog)[0][0] == "license-db-missing"


@pytest.mark.parametrize("stated", ["MIT", None], ids=["stated", "none"])
def test_no_home_directory_is_unusable_stated_licence_or_not(
    stated: str | None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """LicenseID finds no home directory (``HOME``, ``USERPROFILE`` on
    Windows, set to nothing): a setup problem, never ``INFO:``."""
    monkeypatch.setenv("HOME", "")
    monkeypatch.setenv("USERPROFILE", "")
    with caplog.at_level(logging.INFO, logger=_license_text_match.__name__):
        assert detect_license_from_text(_TEXT, stated=stated) is None
    ((code, message),) = coded(caplog)
    assert code == "license-db-unusable"
    assert message.startswith("licenseid database cannot be used: ")
    assert "no home directory" in message


#: The Apache 2.0 notice behind a copyright line: a fragment of that
#: licence's text, ranked first alone.
_APACHE_NOTICE = (
    "Copyright (c) 2020 Example Author\n\n"
    'Licensed under the Apache License, Version 2.0 (the "License");\n'
    "you may not use this file except in compliance with the License.\n"
    "You may obtain a copy of the License at\n\n"
    "    http://www.apache.org/licenses/LICENSE-2.0\n\n"
    "Unless required by applicable law or agreed to in writing, software\n"
    'distributed under the License is distributed on an "AS IS" BASIS,\n'
    "WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.\n"
    "See the License for the specific language governing permissions and\n"
    "limitations under the License.\n"
)
#: The notice with prose of the project's own after it: a part of the file
#: only, so it declares nothing (a notice that is the whole file does).
_PARTIAL_NOTICE = _APACHE_NOTICE + (
    "\nThe bundled fonts are the work of others and keep their own terms,\n"
    "which are written beside each of them.\n"
)
_NOTICE_LINE = (
    "INFO: FILE=LICENSE: only a notice or fragment of Apache-2.0; not concluded "
    "without a stated licence that agrees [license-ambiguous/notice]"
)
#: The same beside a licence stated, which it leaves unconcluded.
_NOTICE_BESIDE_MIT = (
    "INFO: FILE=LICENSE: only a notice or fragment of Apache-2.0; not concluded, "
    "and none concluded beside MIT [license-ambiguous/notice]"
)
_NOTICE_CODE = "license-ambiguous/notice"


@pytest.mark.parametrize(
    ("table", "said"),
    [
        ("", [_NOTICE_LINE]),
        ('license = "MIT"', [_NOTICE_BESIDE_MIT]),
        ('license = "Apache-2.0"', []),
    ],
    ids=["unstated", "stated-other", "stated-agrees"],
)
def test_loom_project_says_a_notice_once_when_nothing_stated_agrees(
    table: str,
    said: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Nothing stated, or another licence: no licence from the notice, one
    ``INFO:`` however often the run reads the file. Beside another licence
    the conflict record names it, passed over."""
    root = _project(tmp_path / "p", table, _PARTIAL_NOTICE)
    out = tmp_path / "sbom.spdx3.json"
    argv = ["loom", "project", str(root), "-o", str(out), "--offline"]
    monkeypatch.setattr(
        sys, "argv", [*argv, "--creation-datetime", "2026-01-01T00:00:00Z"]
    )
    assert main() == 0
    err = capsys.readouterr().err.splitlines()
    assert [ln for ln in err if _NOTICE_CODE in ln] == said
    assert not [ln for ln in err if "conflict" in ln]
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    recorded = [e for e in graph if '"conflict"' in e.get("statement", "")]
    assert len(recorded) == int("MIT" in table)
    assert all('"partial-notice"' in e["statement"] for e in recorded)
    others = json.dumps([e for e in graph if e not in recorded])
    assert ("Apache-2.0" in others) is (not said)


def test_the_library_says_a_notice_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p", 'license = "MIT"', _PARTIAL_NOTICE)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for _ in range(2):  # a second call in one process: said at DEBUG
            generate_project_sbom(
                root,
                output_path=tmp_path / "sbom.spdx3.json",
                creation_metadata=CreationMetadata(),
                offline=True,
            )
    said = [message for code, message in coded(caplog) if code == _NOTICE_CODE]
    assert said == [_NOTICE_BESIDE_MIT.removeprefix("INFO: ").rpartition(" [")[0]]


@pytest.mark.parametrize("surface", ["cli", "library", "hook", "dependency"])
@pytest.mark.parametrize(
    ("table", "said"),
    [
        (f"classifiers = [{_MIT}]", 0),
        ('license = {text = "MIT License"}', 1),
        (f'license = {{text = "MIT License"}}\nclassifiers = [{_MIT}]', 1),
    ],
    ids=["classifier", "field", "both"],
)
def test_the_licence_a_classifier_means_is_not_said(
    surface: str,
    table: str,
    said: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``MIT License`` is what the trove classifier says; in a licence field
    it is no SPDX license expression."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        if surface == "dependency":
            fields = {"License": "MIT License"} if "text" in table else {}
            trove: list[str] = [_MIT.strip('"')] if "classifiers" in table else []
            dependency_graph(fields, classifiers=trove, offline=True)
        elif surface == "hook":
            hook = make_hook(str(_project(tmp_path / "p", table)), {})
            data: dict[str, Any] = {}
            hook.initialize("standard", data)
            hook.finalize("standard", data, "")
        elif surface == "library":
            _generate(_project(tmp_path / "p", table))
        else:
            root = _project(tmp_path / "p", table)
            out = str(tmp_path / "o.json")
            argv = ["loom", "project", str(root), "--offline", "-o", out]
            monkeypatch.setattr(sys, "argv", argv)
            assert main() == 0
    codes = [code for code, _ in coded(caplog)]
    assert codes.count("license-expression-invalid/resolved") == said


def test_the_hook_says_a_notice_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p", "", _PARTIAL_NOTICE)
    build_data: dict[str, Any] = {}
    hook = make_hook(str(root), {})
    with caplog.at_level(logging.INFO, logger="pitloom"):
        hook.initialize("standard", build_data)
        hook.finalize("standard", build_data, "")
    assert [code for code, _ in coded(caplog)].count(_NOTICE_CODE) == 1


@pytest.mark.parametrize(
    ("file", "shown"),
    [
        ("p-1.0.tar.gz:LICENSE", "p-1.0.tar.gz:LICENSE"),
        ("LICENSE\n[x]", "'LICENSE\\n[x]'"),  # escaped, on one line
    ],
    ids=["archive-member", "newline"],
)
def test_a_notice_is_said_once_per_file_and_text(
    file: str, shown: str, caplog: pytest.LogCaptureFixture
) -> None:
    """Each file once, its name escaped; the next file is still read."""
    mit = (_CORPUS / "RapidFuzz-3.14.5-LICENSE").read_text(encoding="utf-8")
    candidates = [
        LicenseCandidate(_APACHE_NOTICE, file_origin("LICENSE"), file),
        LicenseCandidate(_APACHE_NOTICE, file_origin("COPYING"), "COPYING"),
        LicenseCandidate(mit, file_origin("LICENSE.txt"), "LICENSE.txt"),
    ]
    with caplog.at_level(logging.DEBUG, logger=_license_text_match.__name__):
        for _ in range(2):
            found = license_from_candidates(candidates)
            assert found is not None
            assert found[0] == "MIT"
    infos = [r.getMessage() for r in caplog.records if r.levelno == logging.INFO]
    assert infos == [
        f"FILE={shown}: only a notice or fragment of Apache-2.0; not concluded "
        "without a stated licence that agrees",
        "FILE=COPYING: only a notice or fragment of Apache-2.0; not concluded "
        "without a stated licence that agrees",
    ]


def test_a_hub_licence_file_that_is_only_a_notice_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Nothing is stated on the Hub: the notice gives no licence, one coded
    ``INFO:`` names it in its repository, and the next file is read."""
    notice, mit = tmp_path / "LICENSE", tmp_path / "COPYING"
    notice.write_bytes(_APACHE_NOTICE.encode("utf-8"))
    mit.write_bytes((_CORPUS / "RapidFuzz-3.14.5-LICENSE").read_bytes())
    hub = create_autospec(HubFiles, instance=True)
    hub.outcomes = FileOutcomes()
    hub.asks_hub = True
    hub.read.side_effect = [notice, mit]
    with caplog.at_level(logging.INFO, logger="pitloom"):
        found, _ = _detect_license_from_hf_files(
            hub, "org/model", license_files=["LICENSE", "COPYING"]
        )
    assert found == "MIT"
    assert [(c, m) for c, m in coded(caplog) if c == _NOTICE_CODE] == [
        (
            _NOTICE_CODE,
            "FILE=org/model/LICENSE: only a notice or fragment of Apache-2.0; "
            "not concluded without a stated licence that agrees",
        )
    ]
