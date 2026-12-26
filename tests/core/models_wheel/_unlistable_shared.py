# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project whose directories discovery cannot list, for
test_models_wheel_unlistable.py and test_models_wheel_hatchling_refused.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.models import get_wheel_files
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.logging_config import CODE_ATTR

HIDDEN = "pkg/sub/a.py"
KEPT = "pkg/ok/b.py"


def project_of(tmp_path: Path, build_backend: str) -> Path:
    root = tmp_path / "proj"
    for name in ("pkg/__init__.py", "pkg/sub/__init__.py", HIDDEN):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text('"""Doc."""\n', encoding="utf-8")
    (root / "pkg/ok").mkdir()
    (root / "pkg/ok/__init__.py").write_text("", encoding="utf-8")
    (root / KEPT).write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        f'[build-system]\nrequires = ["x"]\nbuild-backend = "{build_backend}"\n\n'
        '[project]\nname = "pkg"\nversion = "1.0.0"\ndescription = "Doc."\n',
        encoding="utf-8",
    )
    return root


def dir_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "dir-unlistable"
        and r.getMessage().startswith("DIR=")
    ]


def discovered(root: Path, unseen: UnseenPayload | None = None) -> set[str]:
    _, files, cleanup = get_wheel_files(root, skip_merkle_root=True, unseen=unseen)
    cleanup()
    return {f.physical_path for f in files}
