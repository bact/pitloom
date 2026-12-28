# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.assemble.spdx3._dep_name`: a requirement that
names no package (a bare URL, which may hold a credential) becomes nothing
in an SBOM or an ID registry, by the CLI, the library or the wheel's own
SBOM; of one that names a package, no version or marker holding a credential
is used.

See also: tests/assemble/test_dep_scope.py (a named one that is no PEP 508).
"""

from __future__ import annotations

import json
import logging
import sys
import zipfile
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3._dep_groups import group_dependencies
from pitloom.assemble.spdx3._dep_name import dependency_name, named_dependencies
from pitloom.assemble.spdx3._dep_version_conflict import (
    resolve_dependency_with_conflict,
)
from pitloom.core.internal_error import InternalError
from tests._author_routes import write_wheel

_SECRET = "FAKEpw12345"
_META = "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\nRequires-Dist: six\n"
_NAMELESS = {
    "password": f"https://u:{_SECRET}@ex.org/x.whl",
    "git": f"git+https://u:{_SECRET}@ex.org/o/r.git",
    "ssh": f"git+ssh://u:{_SECRET}@ex.org/o/r.git",
    "encoded": "https://u:%46AKEpw12345@ex.org/x.whl",
    "separators": f"https:%2F%2Fu:{_SECRET}%40ex.org%2Fx.whl",
    "token": f"https://{_SECRET}@ex.org/x.whl",
    "empty-user": f"https://:{_SECRET}@ex.org/x.whl",
    "query": f"https://ex.org/x.whl?token={_SECRET}",
    "upper": f"HTTPS://u:{_SECRET}@ex.org/x.whl",
    "editable": f"-e git+https://u:{_SECRET}@ex.org/o/r.git",
    "scp": f"u:{_SECRET}@ex.org:o/r.git",
    "prose": f"no simple name https://u:{_SECRET}@ex.org",
}


def _is_clean(text: str) -> bool:
    """Whether *text* holds the made-up password in no spelling."""
    small = text.lower()
    return "akepw12345" not in small


@pytest.mark.parametrize(
    ("dep", "name"),
    [
        ("six", "six"),
        ("foo>=1.0", "foo"),
        ("foo (>=1.0", "foo"),
        (" foo ; no_such_marker", "foo"),
        ("foo @ https://h.example/x @ y", "foo"),
        ("no simple name", "no simple name"),
        ("caf\ufffd>=1", "caf\ufffd>=1"),
        ("| Evidence: not_measured", None),
        ("", None),
        *((text, None) for text in _NAMELESS.values()),
    ],
)
def test_the_name_a_text_starts_with(dep: str, name: str | None) -> None:
    assert dependency_name(dep) == name
    assert named_dependencies([dep]) == ([] if name is None else [dep])


@pytest.mark.platform
@pytest.mark.parametrize("form", sorted(_NAMELESS))
def test_nothing_of_a_nameless_requirement_is_written(
    form: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom wheel``, its ID registry and ``loom embed-wheel``: one line,
    and as nothing is written, no refusal."""
    wheel = write_wheel(tmp_path, f"{_META}Requires-Dist: {_NAMELESS[form]}\n")
    registry, sbom = tmp_path / "ids.json", tmp_path / "s.json"
    empty = {"elements": {}, "id_counters": {}, "namespace": "https://ex.org/n"}
    held = {**empty, "project_root": "a", "version": 4}
    registry.write_text(json.dumps(held), encoding="utf-8")
    for argv in (
        ["wheel", str(wheel), "-o", str(sbom)],
        ["embed-wheel", str(wheel)],
    ):
        flags = ["--offline", "--refuse-url-credentials"]
        if argv[0] == "wheel":
            flags += ["--id-registry", str(registry)]
        monkeypatch.setattr(sys, "argv", ["loom", *argv, *flags])
        assert __main__.main() == 0, capsys.readouterr().err
        said = capsys.readouterr()
        assert said.err.count("[requirement-invalid]") == 1
        assert "names no package; not in the SBOM" in said.err
        assert "credentials-unsafe" not in said.err
        assert _is_clean(said.out + said.err)
    text = sbom.read_text(encoding="utf-8")
    assert _is_clean(text) and _is_clean(registry.read_text(encoding="utf-8"))
    names = {e.get("name") for e in json.loads(text)["@graph"]}
    assert "six" in names  # the other requirement stays
    with zipfile.ZipFile(wheel) as archive:
        members = [n for n in archive.namelist() if n.endswith(".json")]
        assert members
        assert all(_is_clean(archive.read(n).decode()) for n in members)


@pytest.mark.platform
@pytest.mark.parametrize(
    ("dep", "kept"),
    [
        (f"foo==={_NAMELESS['password']}", "foo"),
        (f"foo==={_NAMELESS['token']}", "foo"),
        (f"foo==={_NAMELESS['scp']}", "foo"),
        (f"foo === {_NAMELESS['scp']} ; extra == 'x'", 'foo ; extra == "x"'),
        (f"foo===//u:{_SECRET}@ex.org/x", "foo"),
        (f"foo; extra == '{_NAMELESS['scp']}'", "foo"),
        (f"foo; extra == 'https://u:a {_SECRET}@h/x?token=T'", "foo"),
        (f"foo; extra == '{_NAMELESS['password']}'", "foo"),
        (f"foo=={_NAMELESS['password']}; no_such_marker", "foo"),
        (
            f"foo @ https://ex.org/x ; extra == '{_NAMELESS['password']}'",
            "foo @ https://ex.org/x",
        ),
    ],
    ids=["version", "token", "scp", "scp-spaced", "no-scheme", "scp-marker"]
    + ["space-in-password", "marker", "not-pep-508", "reference-marker"],
)
def test_a_version_or_marker_with_a_credential_is_not_used(
    dep: str,
    kept: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """It would be the package's version and PURL, or an extra in the
    comment of its relationship: the name alone is used, and said, with
    no text of the rest (a password that holds a space is not masked)."""
    assert named_dependencies([dep]) == [kept]
    capsys.readouterr()
    extra = f"Provides-Extra: {_NAMELESS['password']}\n"
    wheel = write_wheel(tmp_path, f"{_META}{extra}Requires-Dist: {dep}\n")
    sbom = tmp_path / "s.json"
    argv = ["loom", "wheel", str(wheel), "--offline", "-o", str(sbom)]
    monkeypatch.setattr(sys, "argv", [*argv, "--refuse-url-credentials"])
    assert __main__.main() == 0
    said, text = capsys.readouterr().err, sbom.read_text(encoding="utf-8")
    assert said.count("its version or marker holds a URL with a credential") == 1
    assert _is_clean(said) and _is_clean(text)
    names = {e.get("name") for e in json.loads(text)["@graph"]}
    assert "foo" in names


@pytest.mark.parametrize(
    "dep",
    [
        f"foo @ {_NAMELESS['password']}",
        f"foo @ {_NAMELESS['password']} @ y",
        f"foo @ {_NAMELESS['scp']}",
        "foo @ git@github.com:o/r",
        "foo @ git@github.com:o/r ; extra == 'x'",
        "foo===1.0; extra == 'a@b'",
        "foo>=1,<2",
    ],
)
def test_any_other_requirement_is_kept_as_it_is(dep: str) -> None:
    """The URL of a direct reference is in no element."""
    assert named_dependencies([dep]) == [dep]


_CRED = f'platform_version == "{_NAMELESS["password"]}"'


@pytest.mark.parametrize(
    ("dep", "kept"),
    [
        (f'foo; extra == "e" and {_CRED}', 'foo ; extra == "e"'),
        (f'foo[x]>=1; {_CRED} and extra == "E_1"', 'foo[x] ; extra == "e-1"'),
        (
            f'foo; {_CRED} and (extra == "b" or extra == "a")',
            'foo ; extra == "a" or extra == "b"',
        ),
        (
            f'foo; extra == "a" and extra == "b" and {_CRED}',
            'foo ; extra == "a" and extra == "b"',
        ),
        (
            f'foo @ https://ex.org/x ; extra == "e" and {_CRED}',
            'foo @ https://ex.org/x ; extra == "e"',
        ),
        (f"foo[x]; {_CRED}", "foo[x]"),
        # The extra cannot be told: required, as such a marker always is.
        (f'foo; extra == "e" or {_CRED}', "foo"),
        # An extra that holds the credential itself is none.
        (f'foo; extra == "{_NAMELESS["password"]}"', "foo"),
    ],
    ids=["gate", "extras", "or", "and", "reference", "requested", "unusable", "own"],
)
def test_the_extras_of_a_marker_with_a_credential_stay(
    dep: str, kept: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert named_dependencies([dep]) == [kept]
    (line,) = caplog.messages
    recorded = "by its name and the marker's extras" if ";" in kept else "as required"
    assert f"; recorded {recorded}" in line and _is_clean(line)
    assert named_dependencies([kept]) == [kept]


def test_one_name_has_each_line_once(caplog: pytest.LogCaptureFixture) -> None:
    """The line shows the name alone, not what the two differ in."""
    gated = f'foo; extra == "e" and {_CRED}'
    named_dependencies([f"foo; {_CRED}", f"foo>=1; {_CRED}", gated, gated])
    assert len(caplog.messages) == 2 == len(set(caplog.messages))


def _optional(sbom: str) -> tuple[list[str], list[str]]:
    """The names an optional edge of *sbom* leads to, and a required one."""
    graph = json.loads(sbom)["@graph"]
    names = {e["spdxId"]: e["name"] for e in graph if e["type"] == "software_Package"}
    found: dict[str, list[str]] = {"hasOptionalDependency": [], "dependsOn": []}
    for edge in graph:
        if edge.get("relationshipType") in found:
            found[edge["relationshipType"]] += [names[to] for to in edge["to"]]
    return found["hasOptionalDependency"], found["dependsOn"]


def test_an_optional_dependency_stays_optional_in_a_wheel(tmp_path: Path) -> None:
    """Its marker's credential takes no extra away, nor from the
    self-reference that includes another extra."""
    wheel = write_wheel(
        tmp_path,
        f"{_META}Provides-Extra: e\nProvides-Extra: all\n"
        f'Requires-Dist: foo; extra == "e" and {_CRED}\n'
        f'Requires-Dist: demo[e]; extra == "all" and {_CRED}\n'
        f"Requires-Dist: bar; {_CRED}\n",
    )
    sbom = str(generate_wheel_sbom(wheel, offline=True))
    assert _optional(sbom) == (["foo"], ["six", "bar"])
    assert "extras: all, e" in sbom and _is_clean(sbom)


def test_an_optional_dependency_stays_optional_in_a_project(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n'
        "[project.optional-dependencies]\n"
        f"e = ['foo; {_CRED}']\n",
        encoding="utf-8",
    )
    sbom = str(generate_project_sbom(tmp_path, offline=True))
    assert _optional(sbom) == (["foo"], [])
    assert _is_clean(sbom)


def test_the_library_leaves_it_out_and_says_it_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    url = _NAMELESS["password"]
    wheel = write_wheel(tmp_path, _META + f"Requires-Dist: {url}\n" * 2)
    with caplog.at_level(logging.WARNING):
        sbom = generate_wheel_sbom(wheel, offline=True)
    assert _is_clean(str(sbom)) and _is_clean(caplog.text)
    assert caplog.text.count("names no package; not in the SBOM") == 1
    said = {url}
    assert named_dependencies([url, "six"], said=said) == ["six"]
    groups = group_dependencies([url, "six"], "demo").groups
    assert [group.name for group in groups] == ["six"]


def test_a_nameless_dependency_past_the_filter_is_a_defect() -> None:
    with pytest.raises(InternalError):
        resolve_dependency_with_conflict(_NAMELESS["password"], {})
