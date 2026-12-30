# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A declared dependency whose pin gives way: a lock or installed version that
disagrees with the declaration (``dependency-pin-conflict``), a pin to the
placeholder ``UNKNOWN`` read as no pin (``dependency-pin-conflict/placeholder``)
and an exact pin whose environment marker is false here
(``dependency-pin-conflict/marker``).

See also: :mod:`pitloom.messages._dependency` (the other entries of a
dependency), :mod:`pitloom.messages._pin_say` (the helpers that say these).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

_SINCE: Final = "0.25.0"

#: The lock pins a version other than the declared exact pin.
EXACT_PIN_KEPT_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: lock and declared exact pin disagree; kept "
    "the declared %(kept)s, dropped the locked %(dropped)s",
)
#: The locked version does not satisfy the declared constraint.
LOCKED_KEPT_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: locked version does not satisfy the "
    "declared constraint; kept the locked %(kept)s, dropped the declared "
    "%(dropped)s",
)

#: The lock's version does not meet the clauses left of the declared
#: constraint once its placeholder pin (``===UNKNOWN``) gave way; *dropped*
#: is those clauses, as compared.
LOCKED_OVER_PLACEHOLDER_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: locked version does not satisfy the "
    "declared constraint after its placeholder pin gave way; kept the locked "
    "%(kept)s, dropped the declared %(dropped)s",
    since="0.26.0",
)

#: The installed version, used where neither a pin nor a lock gives one, does
#: not satisfy the declared constraint.
INSTALLED_KEPT_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: installed version does not satisfy the "
    "declared constraint; kept the installed %(kept)s, dropped the declared "
    "%(dropped)s",
    since="0.26.0",
)

DEPENDENCY_PIN_CONFLICT: Final = Message(
    code="dependency-pin-conflict",
    condition="conflict",
    lines=(
        EXACT_PIN_KEPT_LINE,
        LOCKED_KEPT_LINE,
        LOCKED_OVER_PLACEHOLDER_LINE,
        INSTALLED_KEPT_LINE,
    ),
    summary="A project's lock file and its declared dependency disagree: the "
    "lock pins a version other than an exact declared pin (==), or one the "
    "declared constraint does not allow. A pin to the placeholder UNKNOWN "
    "(===UNKNOWN) is no version and gives way to the lock; the third line "
    "names the clauses left. An exact pin whose environment marker is false "
    "where Pitloom runs also gives way to the lock "
    "(dependency-pin-conflict/marker), and a range whose marker is false there "
    "is not compared. A lock file not regenerated after "
    "the declaration changed is the usual cause. Or, with no pin and no "
    "one locked version (the last line), the copy of the package installed "
    "where Pitloom runs is of a version the declared constraint does not allow.",
    did="Recorded the version the line keeps: an exact declared pin over the "
    "lock, else the locked version, else the installed one. The SBOM is "
    "written.",
    effect="weaker",
    actor="user",
    advice="Tell the user which dependency disagrees, what was kept and what "
    "dropped, as the line says. They regenerate the lock file (or fix the "
    "declaration) and generate again. For an installed version, they install "
    "one the declaration allows where Pitloom runs (a build hook's is the "
    "build environment, so without build isolation), or add a lock file (a "
    "build hook reads none). Do not run "
    "the lock tool, install a package or edit the "
    f"project for them; {ASK_FIRST}",
    subject_key="PACKAGE",
    since=_SINCE,
)

#: A declared placeholder pin (``===UNKNOWN``) was dropped from the
#: requirement: the lock's version stands (*kept*), the requirement's own
#: exact pin does (*kept*), or the rest of the requirement is read as
#: declared. *dropped* is the placeholder clause as written.
_DECLARED_PLACEHOLDER: Final = (
    "PACKAGE=%(package)s: declared placeholder pin states no version; "
)
DECLARED_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template=f"{_DECLARED_PLACEHOLDER}kept the locked %(kept)s, dropped the "
    "declared %(dropped)s",
)
DECLARED_PIN_OVER_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template=f"{_DECLARED_PLACEHOLDER}kept the declared %(kept)s, dropped the "
    "declared %(dropped)s",
)
PLACEHOLDER_DROPPED_LINE: Final = Line(
    level="INFO",
    template=f"{_DECLARED_PLACEHOLDER}dropped the declared %(dropped)s",
)
#: A lock file's placeholder pin (``===UNKNOWN``) was read as no pin.
LOCKED_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s PACKAGE=%(package)s: locked pin states no "
    "version; dropped the locked %(dropped)s",
)

DEPENDENCY_PIN_PLACEHOLDER: Final = Message(
    code="dependency-pin-conflict/placeholder",
    condition="conflict",
    lines=(
        DECLARED_PLACEHOLDER_LINE,
        DECLARED_PIN_OVER_PLACEHOLDER_LINE,
        PLACEHOLDER_DROPPED_LINE,
        LOCKED_PLACEHOLDER_LINE,
    ),
    summary="A dependency is pinned to the placeholder UNKNOWN (===UNKNOWN, "
    "any letter case), which names no release: in a declared requirement "
    "that has another clause, a lock's real version or a sibling string "
    "pinning a real version beside it (the first three lines), or in "
    "requirements.txt or Pipfile.lock (the last). A placeholder never "
    "conflicts with a real value.",
    did="Read the placeholder pin as no pin. A declared one is dropped "
    "from its requirement, whatever its place in it: the lock's version "
    "stands (the first line), else the requirement's own exact pin or that "
    "of another string of the package, which it joins (the second), else "
    "the rest of the requirement is read as declared (the "
    "third). A locked one is no locked version, so the declaration or "
    "another pin in the lock stands. No conflict is recorded. Said once per "
    "package; a declared one is not said when the dependency-pin-conflict "
    "line that says the placeholder pin gave way is said instead. A lone "
    "===UNKNOWN with no lock and no such sibling is held as declared, with "
    "no line. The SBOM "
    "is written.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM records the version that is stated. A "
    "real pin set in the project or the lock is used in the next SBOM.",
    subject_key="PACKAGE",
    since="0.26.0",
)

#: The lock's version stands over an exact pin whose marker is false here.
PIN_NOT_HERE_LINE: Final = Line(
    level="INFO",
    template="PACKAGE=%(package)s: the environment marker of its declared exact "
    "pin is false here; kept the locked %(kept)s, dropped the declared "
    "%(dropped)s",
)

DEPENDENCY_PIN_NOT_HERE: Final = Message(
    code="dependency-pin-conflict/marker",
    condition="conflict",
    lines=(PIN_NOT_HERE_LINE,),
    summary="A dependency is pinned to an exact version for another "
    'environment (six==1.10; python_version < "3"): its marker is false in '
    "the Python interpreter Pitloom runs in, and the project's lock file "
    "pins another version. The pin does not apply here, so it does not "
    "conflict with the lock.",
    did="Recorded the locked version. No conflict is recorded, and any "
    "other clause of that requirement (<2 of six==1.10,<2) is not compared "
    "with the lock, nor is a range whose marker is false. A pin whose "
    "marker cannot be decided (it names an extra, or orders a text such as "
    "platform_release), and one of a package the lock does not pin, stands "
    "as declared, with no line. Not said when another exact pin of the package applies "
    "here and stands over the lock: that pin's version is recorded, and its "
    "own line says so. Said once per package. The SBOM is written.",
    effect="none",
    actor="none",
    advice="Nothing to do: the SBOM records the version locked for this "
    "environment. Run on another Python version or platform, Pitloom can "
    "record the declared pin instead.",
    subject_key="PACKAGE",
    since="0.26.0",
)

#: The lock holds the package at several versions, and the installed one is none.
INSTALLED_NOT_LOCKED_LINE: Final = Line(
    level="WARNING",
    template="PACKAGE=%(package)s: installed version is none of the several the "
    "lock holds, %(locked_versions)s; not used, dropped the installed %(dropped)s",
)

DEPENDENCY_PIN_NOT_LOCKED: Final = Message(
    code="dependency-pin-conflict/not-locked",
    condition="conflict",
    lines=(INSTALLED_NOT_LOCKED_LINE,),
    summary="A project's lock file holds a dependency at several versions, one "
    "per environment marker or extra, so it gives no one version "
    "(lock-entry-conflict), and the copy installed where Pitloom runs is of "
    "another. Versions are compared by PEP 440: 1.0 is 1.0.0, and 1.0+cpu is "
    "not 1.0.",
    did="Recorded the package with no version, and nothing else read from the "
    "installed copy (licence, author, URLs), as it is of another release. An "
    "exact pin that applies here gives its own version, and a requirement that "
    "allows it joins it, with no line. With no version, PyPI's record of the "
    "name, asked when online, is that of the latest release. An "
    "installed version that the lock does hold is recorded, whatever the "
    "marker it is locked for. The SBOM has a conflict record of the versions. "
    "Said once per package. The SBOM is written.",
    effect="thinner",
    actor="user",
    advice="Tell the user which dependency has no version in the SBOM, the "
    "versions locked and the one installed. For an SBOM of one environment, they "
    "install the project from its lock and generate with Pitloom in that "
    "environment. Do not install a package or edit the lock for them; "
    f"{ASK_FIRST}",
    subject_key="PACKAGE",
    since="0.26.1",
)
