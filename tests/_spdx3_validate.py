# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Offline SPDX 3 schema and SHACL validation for tests.

Runs ``spdx3_validate`` in-process against the vendored model snapshot, so
the socket block in ``tests/conftest.py`` proves no download happens.
Needs the ``spdx3-validate`` build with ``model_dir`` (see the
``conformance`` dependency group in ``pyproject.toml``).

:func:`spdx3_errors` reads the schema and the shapes, and checks the schema,
once per process: they never change, and that is nearly half of the time of
validating a small SBOM. The documents are read and judged anew each time,
each against the model as it was read (:meth:`_Model.as_read`), so no result
depends on the validations before it.

See also: tests/fixtures/spdx-model/README.md, tests/_network.py,
working-docs/design/faster-spdx3-validation.md.
"""

from __future__ import annotations

import functools
import json
import threading
from pathlib import Path
from typing import Any

import pytest
import rdflib
import spdx3_validate
from spdx3_validate.spdx_versions import SpdxVersion

SPDX_MODEL_DIR = Path(__file__).parent / "fixtures" / "spdx-model"

#: The functions of ``spdx3_validate`` itself, whatever a test puts there.
_load_model = spdx3_validate.core.load_validation_data
_schema_validator = spdx3_validate.core.schema_validator


# pylint: disable-next=too-few-public-methods
class _Model:
    """The schema, its validator and the shapes of one SPDX version."""

    def __init__(self, version: SpdxVersion) -> None:
        self.schema, self.shapes = _load_model(version, model_dir=str(SPDX_MODEL_DIR))
        self.validator = _schema_validator(self.schema)
        self._schema_read = json.dumps(self.schema)
        self._shapes_read = frozenset(self.shapes)
        self._prefixes_read = set(self.shapes.namespaces())

    def as_read(self) -> _Model:
        """This model as it was read. A validation adds to the shapes
        (pySHACL: two triples on the classes of OWL), which are put back; a
        changed schema or prefix, which none makes, fails."""
        held = frozenset(self.shapes)
        for triple in held - self._shapes_read:
            self.shapes.remove(triple)
        for triple in self._shapes_read - held:
            self.shapes.add(triple)
        assert json.dumps(self.schema) == self._schema_read, "the schema changed"
        assert set(self.shapes.namespaces()) == self._prefixes_read, "prefixes changed"
        return self


#: The model of each SPDX version validated in this process.
_model = functools.lru_cache(maxsize=None)(_Model)

#: Held for a whole validation: it replaces functions of ``spdx3_validate`` and
#: adds to the shapes that the next one uses.
_ONE_AT_A_TIME = threading.Lock()


def _read_once(patch: pytest.MonkeyPatch) -> None:
    """Make ``spdx3_validate.validate`` take the schema, its validator and the
    shapes from :data:`_model`."""
    used: list[_Model] = []

    def load(version: SpdxVersion, **_: object) -> tuple[dict[str, Any], rdflib.Graph]:
        used.append(_model(version).as_read())
        return used[-1].schema, used[-1].shapes

    patch.setattr(spdx3_validate.core, "load_validation_data", load)
    patch.setattr(
        spdx3_validate.core, "schema_validator", lambda _schema: used[-1].validator
    )


def spdx3_errors(*sbom_files: Path, read_anew: bool = False) -> list[str]:
    """Return one line per schema/SHACL violation in *sbom_files* (empty: valid).

    With *read_anew*, ``spdx3_validate`` runs as it is, and reads and checks
    its own schema and shapes. Threads take turns."""
    with _ONE_AT_A_TIME, pytest.MonkeyPatch.context() as patch:
        if not read_anew:
            _read_once(patch)
        result = spdx3_validate.validate(
            [str(p) for p in sbom_files], model_dir=str(SPDX_MODEL_DIR)
        )
    return [f"{e.source}: [{e.kind}] {e.message}" for e in result.errors]


def assert_spdx3_valid(*sbom_files: Path) -> None:
    """Assert every SBOM in *sbom_files* passes schema and SHACL validation."""
    errors = spdx3_errors(*sbom_files)
    assert not errors, "spdx3-validate failed:\n" + "\n".join(errors)


def use_offline_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make ``spdx3_validate`` read the vendored model snapshot: its
    ``validate``, and the functions ``fragment validate`` and
    ``validate-wheel`` call themselves
    (:mod:`pitloom.cli.commands._spdx3_validation`).
    """
    model = {"model_dir": str(SPDX_MODEL_DIR)}
    core = spdx3_validate.core
    for owner, name in (
        (spdx3_validate, "validate"),
        (core, "load_validation_data"),
        (core.Document, "load"),
        (core.Document, "from_text"),
    ):
        whole = getattr(owner, name)
        monkeypatch.setattr(owner, name, functools.partial(whole, **model))
