# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The built cases of the sweep: one stated licence and one licence file,
each written as a project directory and as a wheel.

No wheel is among the fixtures, and the fixture projects state few kinds
of licence, so the rows of the case table (``reconcile-0-25-2.md``, "The
project route, case by case") are built here from fixture texts. Every
byte is fixed: the same texts, the same archive member times, no clock.

See also: ``_sweep_targets.py`` (the targets these become),
``_sweep_corpus.py`` (where the texts come from).
"""

from __future__ import annotations

import base64
import hashlib
import zipfile
from dataclasses import dataclass
from pathlib import Path

from _sweep_corpus import build_text

_TEXTS = "tests/fixtures/license-texts/"
_PIPENV = (
    "tests/fixtures/real-world-projects/setuptools/pipenv-2026.8.0/"
    "pipenv-2026.8.0.tar.gz!pipenv-2026.8.0/pipenv/patched/pip/_vendor/"
)
MIT = (_TEXTS + "six-1.17.0-LICENSE",)
GPL2 = (_TEXTS + "pylint-4.1.1-LICENSE",)
LGPL3 = (_TEXTS + "fickling-0.1.13-LICENSE",)
SEVERAL = (_TEXTS + "numpy-2.5.5-LICENSE",)
NOTICE_THEN_TEXT = (_TEXTS + "python-dateutil-4.0.0-LICENSE",)
BSD3 = ("tests/fixtures/real-world-locks/uv/flask-3.1.3/LICENSE.txt",)
APACHE_NOTICE = (_PIPENV + "msgpack/COPYING",)
#: The GNU notice that states "or later", as the GPL 2 appendix words it.
_OR_LATER = (
    "literal:This program is free software; you can redistribute it and/or "
    "modify\nit under the terms of the GNU General Public License as "
    "published by\nthe Free Software Foundation; either version 2 of the "
    "License, or\n(at your option) any later version.\n\n"
)
GPL2_OR_LATER = (_OR_LATER, *GPL2)
_CLASSPATH = "GPL-2.0-only WITH Classpath-exception-2.0"
_BSD_CLASSIFIER = "License :: OSI Approved :: BSD License"


@dataclass(frozen=True)
class Case:
    """One built case. *row*: the case-table row it stands for, ``""`` for
    one the table has no row for. *form* says how *stated* is written:
    ``expression`` (``License-Expression``), ``text`` (the ``License``
    field) or ``classifier``; ``""`` with nothing stated. *text*: the
    parts of the licence file (``_sweep_corpus.build_text``), ``()`` for
    no file.
    *at_root*: the wheel keeps the file right in ``.dist-info``, not
    under ``licenses/``."""

    name: str
    row: str
    form: str
    stated: str
    text: tuple[str, ...]
    at_root: bool = False


CASES: tuple[Case, ...] = (
    Case("one-text", "1", "", "", MIT),
    Case("one-text-at-root", "1", "", "", MIT, at_root=True),
    Case("twins", "2", "", "", GPL2),
    Case("text-states-variant", "3", "", "", GPL2_OR_LATER),
    Case("id-line", "4", "", "", ("literal:Apache-2.0\n",)),
    Case("tag-line", "4", "", "", ("literal:SPDX-License-Identifier: MIT\n",)),
    Case(
        "tag-over-other-text",
        "",
        "",
        "",
        ("literal:SPDX-License-Identifier: Apache-2.0\n\n", *MIT),
    ),
    Case("notice-alone", "5", "", "", APACHE_NOTICE),
    Case("notice-other-stated", "5", "expression", "MIT", APACHE_NOTICE),
    Case("notice-agrees", "9", "expression", "Apache-2.0", APACHE_NOTICE),
    Case("several-texts", "7", "", "", SEVERAL),
    Case("notice-then-text", "7", "", "", NOTICE_THEN_TEXT),
    Case("same", "8", "expression", "MIT", MIT),
    Case("stated-twin", "9", "expression", "LGPL-3.0-or-later", LGPL3),
    Case("bare-id-twins", "10", "text", "GPLv2", GPL2),
    Case("bare-id-or-later-text", "11", "text", "GPLv2", GPL2_OR_LATER),
    Case("other-licence", "12", "expression", "Apache-2.0", MIT),
    Case("other-licence-twins", "13", "expression", "MIT", GPL2),
    Case("only-against-or-later", "14", "expression", "GPL-2.0-only", GPL2_OR_LATER),
    Case("exception-stated", "15", "expression", _CLASSPATH, GPL2),
    Case("expression-one-term", "16", "expression", "MIT OR Apache-2.0", MIT),
    Case("classifier-family", "", "classifier", _BSD_CLASSIFIER, BSD3),
    Case("stated-no-file", "", "expression", "MIT", ()),
)


def case_text(corpus_root: Path, case: Case) -> bytes | None:
    """The bytes of *case*'s licence file; ``None`` for a case with no
    file."""
    if not case.text:
        return None
    return build_text(corpus_root, case.text)


def _pyproject(case: Case) -> str:
    lines = [
        "[build-system]",
        'requires = ["hatchling"]',
        'build-backend = "hatchling.build"',
        "",
        "[project]",
        f'name = "sweep-case-{case.name}"',
        'version = "1.0"',
    ]
    if case.form == "expression":
        lines.append(f'license = "{case.stated}"')
    elif case.form == "text":
        lines.append(f'license = {{text = "{case.stated}"}}')
    elif case.form == "classifier":
        lines.append(f'classifiers = ["{case.stated}"]')
    return "\n".join(lines) + "\n"


def write_project(corpus_root: Path, case: Case, folder: Path) -> Path:
    """Write *case* as a project directory *folder*; return it."""
    package = folder / f"sweep_case_{case.name.replace('-', '_')}"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(b"")
    (folder / "pyproject.toml").write_bytes(_pyproject(case).encode("utf-8"))
    text = case_text(corpus_root, case)
    if text is not None:
        (folder / "LICENSE").write_bytes(text)
    return folder


def _metadata(case: Case) -> str:
    lines = [
        "Metadata-Version: 2.4",
        f"Name: sweep-case-{case.name}",
        "Version: 1.0",
    ]
    if case.form == "expression":
        lines.append(f"License-Expression: {case.stated}")
    elif case.form == "text":
        lines.append(f"License: {case.stated}")
    elif case.form == "classifier":
        lines.append(f"Classifier: {case.stated}")
    if case.text:
        lines.append("License-File: LICENSE")
    return "\n".join(lines) + "\n"


def _record_line(name: str, raw: bytes) -> str:
    digest = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=")
    return f"{name},sha256={digest.decode('ascii')},{len(raw)}"


def wheel_name(case: Case) -> str:
    """The file name of *case*'s wheel."""
    return f"sweep_case_{case.name.replace('-', '_')}-1.0-py3-none-any.whl"


def write_wheel(corpus_root: Path, case: Case, folder: Path) -> Path:
    """Write *case* as a wheel in *folder*, byte for byte the same on
    every run (fixed member times and order); return its path."""
    dist_info = f"sweep_case_{case.name.replace('-', '_')}-1.0.dist-info"
    members: list[tuple[str, bytes]] = [
        ("sweep_case/__init__.py", b""),
        (f"{dist_info}/METADATA", _metadata(case).encode("utf-8")),
        (
            f"{dist_info}/WHEEL",
            b"Wheel-Version: 1.0\nGenerator: licence_sweep\n"
            b"Root-Is-Purelib: true\nTag: py3-none-any\n",
        ),
    ]
    text = case_text(corpus_root, case)
    if text is not None:
        where = dist_info if case.at_root else f"{dist_info}/licenses"
        members.append((f"{where}/LICENSE", text))
    record = [_record_line(name, raw) for name, raw in members]
    record.append(f"{dist_info}/RECORD,,")
    members.append((f"{dist_info}/RECORD", ("\n".join(record) + "\n").encode()))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / wheel_name(case)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in members:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, raw)
    return path
