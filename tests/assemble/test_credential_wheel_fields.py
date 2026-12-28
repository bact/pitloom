# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests that no header of a wheel that its reader splits, cuts or records as
text writes a URL's credential unsaid, or past ``--refuse-url-credentials``.

See also: tests/assemble/test_dep_name.py (a requirement) and
tests/export/test_spdx3_credentials_every_string.py (the check itself).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.extract._license_resolve import refusal
from pitloom.extract.authors import read_author_fields
from tests._author_routes import write_wheel

pytestmark = pytest.mark.platform

_SECRET = "FAKEpw12345"
_HOST = "h.example/x"


@pytest.mark.parametrize(
    "header",
    [
        f"Author-email: https://u:a,{_SECRET}@{_HOST}",
        f"Author-email: https://u:a;{_SECRET}@{_HOST}, b@h.example",
        f"Author: https://u:a;{_SECRET}@{_HOST}",
        f"Author: //u:{_SECRET}@{_HOST}, Ann <a@h.example>",
        f"License: https://u:{_SECRET}{'a' * 5000}@{_HOST}",
        f"License-Expression: MIT OR https://u:{_SECRET}@{_HOST}",
        f"License-Expression: LicenseRef-https://u:{_SECRET}@{_HOST}",
        f"Home-page: //u:{_SECRET}@{_HOST}",
    ],
    ids=["comma", "semicolon", "author", "author-no-scheme"]
    + ["long-licence", "expression", "licence-ref", "home-no-scheme"],
)
def test_it_is_refused_or_not_in_the_sbom(
    header: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    meta = f"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n{header}\n"
    argv = ["loom", "wheel", str(write_wheel(tmp_path, meta)), "--offline"]
    for flags in ([], ["--refuse-url-credentials"]):
        sbom = tmp_path / f"s{len(flags)}.json"
        monkeypatch.setattr(sys, "argv", [*argv, "-o", str(sbom), *flags])
        code = __main__.main()
        said = capsys.readouterr()
        assert _SECRET not in said.out + said.err
        written = sbom.exists() and _SECRET in sbom.read_text(encoding="utf-8")
        if flags:
            assert not written
        else:
            assert code == 0
            assert not written or "[credentials-unsafe/written]" in said.err


@pytest.mark.parametrize("before", ["", "MIT AND ", "LicenseRef-"])
def test_a_licence_of_a_project_is_refused(
    before: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No claim states it: the licence's own text does."""
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1.0"\nlicense = "{before}https://u:{_SECRET}@{_HOST}"\n',
        encoding="utf-8",
    )
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").touch()
    argv = ["loom", "project", str(tmp_path), "--offline", "-o"]
    argv += [str(tmp_path / "s.json"), "--refuse-url-credentials"]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 1
    err = capsys.readouterr().err
    assert "[credentials-unsafe/refused]" in err and _SECRET not in err


def test_a_list_of_authors_is_still_cut_beside_a_plain_url() -> None:
    text = "a@x.example, Bob <b@x.example>, https://h.example:80, c@x.example"
    pairs = read_author_fields(None, text, quiet=True)
    assert [pair["email"] for pair in pairs if "email" in pair] == [
        "a@x.example",
        "b@x.example",
        "c@x.example",
    ]


@pytest.mark.parametrize("field", ["License", "License-Expression"])
@pytest.mark.parametrize(
    "value",
    [
        "MIT OR https:/\t/bob:FAKEpw12345@h.example/x",
        "https:/\t/bob:FAKEpw12345@h.example/x",
        "MIT OR https://bob:FAKEpw\t12345@h.example/x",
        f"MIT OR https://bob:FAKEpw12345{'x' * 60}@h.example/x",
    ],
    ids=["separator", "whole", "in-password", "cut"],
)
def test_a_refusal_quotes_no_licence_with_a_credential(
    value: str,
    field: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """LicenseID quotes an operand with its white space collapsed, or cut: no
    masker reads the credential in what is left."""
    text = f"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n{field}: {value}\n"
    wheel = write_wheel(tmp_path, text)
    out = str(tmp_path / "s.json")
    monkeypatch.setattr("sys.argv", ["loom", "wheel", str(wheel), "-o", out])
    assert __main__.main() == 0
    said = "".join(capsys.readouterr())
    assert "FAKEpw" not in said and "12345" not in said
    assert "FAKEpw" not in refusal(value).reason
    assert refusal(value).reason
