# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract.binary phantom-dependency detection."""

import pytest

from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.project import ProjectFile
from pitloom.extract.binary import find_phantom_dependencies


@pytest.mark.parametrize(
    "path, name",
    [
        # auditwheel, delvewheel and delocate
        ("mypkg.libs/libfoo-abc123.so", "libfoo-abc123"),
        ("mypkg.libs/libgfortran-0.so.5.0.0", "libgfortran-0.so.5.0.0"),
        ("mypkg.libs/libz.so.1", "libz.so.1"),
        ("mypkg.libs/libicudata.so.74", "libicudata.so.74"),
        ("mypkg.libs/libcrypto-1a2b.so.1.0.2k", "libcrypto-1a2b.so.1.0.2k"),
        ("mypkg.libs/libstdc++.so.6", "libstdc++.so.6"),
        ("mypkg.libs/msvcp140-1a2b.dll", "msvcp140-1a2b"),
        ("mypkg/.dylibs/libbar.5.dylib", "libbar.5"),
        # elsewhere: by the suffix alone
        ("mypkg/libssl.so", "libssl"),
        ("mypkg/libcpython-x.so", "libcpython-x"),
        ("mypkg/abi3.so", "abi3"),
        ("mypkg/foo.abi3.x.so", "foo.abi3.x"),
        ("mypkg/_c.so", "_c"),
        ("mypkg/x.abi4.so", "x.abi4"),
        ("mypkg/x.pypyfoo.so", "x.pypyfoo"),
        ("mypkg/x.cpythonfoo.so", "x.cpythonfoo"),
        ("mypkg/MSVCP140.DLL", "MSVCP140"),
        ("mypkg/libpyside6.abi3.so.6.8", "libpyside6.abi3.so.6.8"),
        ("mypkg/libpyside6.abi3.6.8.dylib", "libpyside6.abi3.6.8"),
        ("mypkg/pyside6.abi3.dll", "pyside6.abi3"),
        # extension modules
        ("mypkg/_native.cpython-310-x86_64-linux-gnu.so", None),
        ("mypkg/_native.cpython-313t-darwin.so", None),
        ("mypkg/_rust.abi3.so", None),
        ("mypkg/_rust.abi3t.so", None),
        ("mypkg/_n.pypy311-pp73-x86_64-linux-gnu.so", None),
        ("mypkg/_n.graalpy250-312-native-x86_64-linux.so", None),
        ("mypkg/_native.pyd", None),
        # no shared library
        ("mypkg/__init__.py", None),
        ("mypkg/.so", None),
        ("mypkg/libz.so.txt", None),
        ("mypkg/libz.so.1.debug", None),
        ("mypkg/libz.so.", None),
        ("mypkg/libz.sox", None),
        ("mypkg/libz.so.1ab", None),
        ("mypkg/foo_so", None),
        ("mypkg/foo_dylib", None),
        ("mypkg/foo.dll.1", None),
        ("mypkg/LIBFOO.SO", None),
        ("mypkg.so.1/data.txt", None),
    ],
)
def test_a_file_is_a_library_by_its_name(path: str, name: str | None) -> None:
    file = ProjectFile(physical_path=path, distribution_path=path)
    found = [(one.name, one.version) for one in find_phantom_dependencies([file])]
    assert found == ([] if name is None else [(name, None)])


def test_find_phantom_dependencies_from_project_files() -> None:
    """find_phantom_dependencies() picks out only the bundled binary among a
    mix of ProjectFile entries."""
    files = [
        ProjectFile(
            physical_path="pkg/__init__.py",
            distribution_path="pkg/__init__.py",
            digest_sha256="a" * 64,
        ),
        ProjectFile(
            physical_path="pkg.libs/libfoo-abc123.so",
            distribution_path="pkg.libs/libfoo-abc123.so",
            digest_sha256="b" * 64,
        ),
    ]

    phantom_deps = find_phantom_dependencies(files)

    assert len(phantom_deps) == 1
    assert phantom_deps[0].name == "libfoo-abc123"
    assert phantom_deps[0].file_path == "pkg.libs/libfoo-abc123.so"
    assert phantom_deps[0].digest_sha256 == "b" * 64


@pytest.mark.parametrize(
    ("sha512", "stated"), [(None, True), ("c" * 128, False)], ids=["oid", "text"]
)
def test_digest_a_pointer_states_is_told_from_a_measured_one(
    sha512: str | None, stated: bool
) -> None:
    """A pointer's ``oid`` in place of a digest is stated; the digests of
    the pointer text an archive ships are measured."""
    file = ProjectFile(
        physical_path="pkg/libfoo.so",
        distribution_path="pkg/libfoo.so",
        digest_sha256="b" * 64,
        digest_sha512=sha512,
        lfs_pointer=LfsPointer(oid="b" * 64, size=5),
    )

    found = find_phantom_dependencies([file])

    assert [dep.digest_stated for dep in found] == [stated]
