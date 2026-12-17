# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Model Provenance Kit's version, read from the installation behind its
executable without running anything: a virtual environment's ``bin/`` or
``Scripts/``, a script naming its interpreter (pip's ``/bin/sh`` trampoline
too), and ``None`` for none, several that disagree or one no version; and
the check of that version against the range Pitloom was tested with.

See also: :mod:`tests.enrich.provenance_kit.test_runner`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.enrich.provenance_kit._kit_version import (
    SUPPORTED_KIT_VERSIONS,
    kit_version,
    warn_if_unsupported,
)
from tests._fifo import CAN_FIFO, call_beside_fifo

pytestmark = pytest.mark.platform  # paths of an installation

_SITE = ("lib", "python3.12", "site-packages")


def _dist(prefix: Path, version: str, *, name: str = "cisco-ai-provenance-kit") -> None:
    dist = prefix.joinpath(*_SITE, f"cisco_ai_provenance_kit-{version}.dist-info")
    dist.mkdir(parents=True)
    (dist / "METADATA").write_bytes(
        f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n\nBody\n".encode()
    )


def _script(path: Path, head: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(head.encode())
    return path


def test_a_virtual_environment_s_console_script(tmp_path: Path) -> None:
    _dist(tmp_path / "venv", "1.2.0")
    kit = _script(tmp_path / "venv" / "bin" / "provenancekit", "#!/x/python\n")
    assert kit_version(str(kit)) == "1.2.0"


@pytest.mark.parametrize(
    "head",
    [
        "#!{python}\nimport sys\n",
        "#!/bin/sh\n'''exec' \"{python}\" \"$0\" \"$@\"\n' '''\n",
    ],
    ids=["shebang", "sh-trampoline"],
)
def test_the_interpreter_a_script_names(tmp_path: Path, head: str) -> None:
    _dist(tmp_path / "venv", "1.3.0rc1")
    python = tmp_path / "venv" / "bin" / "python"
    kit = _script(tmp_path / "elsewhere" / "kit", head.format(python=python))
    assert kit_version(str(kit)) == "1.3.0rc1"


@pytest.mark.parametrize(
    ("versions", "name"),
    [
        ((), "cisco-ai-provenance-kit"),
        (("1.2.0", "1.3.0"), "cisco-ai-provenance-kit"),
        (("1 2",), "cisco-ai-provenance-kit"),
        (("1.2.0",), "other-kit"),
    ],
    ids=["none", "two-disagree", "no-version", "other-name"],
)
def test_no_version_when_it_cannot_be_told(
    tmp_path: Path, versions: tuple[str, ...], name: str
) -> None:
    for index, version in enumerate(versions):
        prefix = tmp_path / "venv"
        site = prefix.joinpath(*_SITE[:1], f"python3.1{index}", "site-packages")
        dist = site / f"cisco_ai_provenance_kit-{index}.dist-info"
        dist.mkdir(parents=True)
        (dist / "METADATA").write_bytes(f"Name: {name}\nVersion: {version}\n".encode())
    kit = _script(
        tmp_path / "venv" / "bin" / "provenancekit", "#!/usr/bin/env python\n"
    )
    assert kit_version(str(kit)) is None


def test_a_binary_launcher_or_a_missing_file(tmp_path: Path) -> None:
    _dist(tmp_path / "venv", "1.2.0")
    launcher = _script(tmp_path / "venv" / "Scripts" / "provenancekit.exe", "MZ\x00")
    assert kit_version(str(launcher)) == "1.2.0"  # the prefix of Scripts/
    assert kit_version(str(tmp_path / "absent" / "bin" / "kit")) is None


def test_a_metadata_that_cannot_be_read_is_no_version(tmp_path: Path) -> None:
    """A ``METADATA`` that is a directory (open fails on every OS): it states
    nothing, the readable one beside it is the version."""
    prefix = tmp_path / "venv"
    _dist(prefix, "1.2.0")
    bad = prefix.joinpath(*_SITE, "cisco_ai_provenance_kit-9.dist-info", "METADATA")
    bad.mkdir(parents=True)
    kit = _script(prefix / "bin" / "provenancekit", "#!/x/python\n")
    assert kit_version(str(kit)) == "1.2.0"
    # alone, it is no version either
    assert kit_version(str(_alone(tmp_path / "other"))) is None


@pytest.mark.skipif(not CAN_FIFO, reason="FIFOs are POSIX")
@pytest.mark.parametrize("which", ["metadata", "script"])
def test_a_fifo_in_the_installation_is_never_waited_on(
    tmp_path: Path, which: str
) -> None:
    """A ``METADATA``, or the kit's script, that is a FIFO with no writer:
    nothing is read of it, at once, before any time limit applies."""
    prefix = tmp_path / "venv"
    kit = prefix / "bin" / "provenancekit"
    if which == "metadata":
        _script(kit, "#!/x/python\n")
        dist = prefix.joinpath(*_SITE, "cisco_ai_provenance_kit-1.2.0.dist-info")
        dist.mkdir(parents=True)
        fifo = dist / "METADATA"
    else:
        _dist(prefix, "1.2.0")
        kit.parent.mkdir(parents=True)
        fifo = kit
    waited, found = call_beside_fifo(fifo, lambda: kit_version(str(kit)))
    assert not waited, "a read waited for a writer"
    assert found == [None if which == "metadata" else "1.2.0"]


def _alone(prefix: Path) -> Path:
    bad = prefix.joinpath(*_SITE, "cisco_ai_provenance_kit-9.dist-info", "METADATA")
    bad.mkdir(parents=True)
    return _script(prefix / "bin" / "provenancekit", "#!/x/python\n")


_UNCONFIRMED = (
    "provenancekit version could not be read; tested with ==1.2.*; support unconfirmed"
)


def _uncomparable(version: str) -> str:
    return (
        f"provenancekit {version} is not a version Pitloom can compare; "
        "tested with ==1.2.*; support unconfirmed"
    )


@pytest.mark.parametrize(
    ("version", "said"),
    [
        ("1.2.0", None),
        ("1.2.3", None),
        ("1.2.0rc1", None),
        ("1.2.post1", None),
        (
            "1.3.0",
            "provenancekit 1.3.0 is not a version Pitloom was tested with "
            "(==1.2.*); its report is read as that shape",
        ),
        (
            "2.0",
            "provenancekit 2.0 is not a version Pitloom was tested with "
            "(==1.2.*); its report is read as that shape",
        ),
        (
            "1.1.9",
            "provenancekit 1.1.9 is not a version Pitloom was tested with "
            "(==1.2.*); its report is read as that shape",
        ),
        (None, _UNCONFIRMED),
        ("1.2.0-not_pep440!", _uncomparable("1.2.0-not_pep440!")),
        ("1." + "9" * 700, _uncomparable("1." + "9" * 700)),
    ],
    ids=[
        "tested",
        "patch",
        "pre-release",
        "post-release",
        "minor-above",
        "major-above",
        "below",
        "not-read",
        "not-pep-440",
        "overlong",
    ],
)
def test_a_version_outside_the_tested_range_is_one_warning(
    caplog: pytest.LogCaptureFixture, version: str | None, said: str | None
) -> None:
    warn_if_unsupported(version)
    records = [r for r in caplog.records if r.levelno >= logging.INFO]
    if said is None:
        assert records == []
        return
    (record,) = records
    assert (record.levelname, record.getMessage()) == ("WARNING", said)
    assert getattr(record, "pitloom_code", None) == "provenance-kit-unsupported"


def test_the_tested_range_is_the_one_measured_minor() -> None:
    assert str(SUPPORTED_KIT_VERSIONS) == "==1.2.*"


@pytest.mark.parametrize(
    ("stated", "said"),
    [
        ("v1.2.0", _UNCONFIRMED),
        ("1." + "9" * 70, _UNCONFIRMED),
        ("1.2.0-not_pep440!", _uncomparable("1.2.0-not_pep440!")),
    ],
    ids=["v-prefix", "overlong", "not-pep-440"],
)
def test_a_stated_version_is_said_as_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, stated: str, said: str
) -> None:
    """Through kit_version: a stated version not in the form taken is one
    that cannot be told (recorded as none); one in it that is no PEP 440
    version is named as stated."""
    _dist(tmp_path / "venv", stated)
    kit = _script(tmp_path / "venv" / "bin" / "provenancekit", "#!/x/python\n")
    version = kit_version(str(kit))
    assert version == (None if said == _UNCONFIRMED else stated)
    warn_if_unsupported(version)
    (record,) = [r for r in caplog.records if r.levelno >= logging.INFO]
    assert record.getMessage() == said
