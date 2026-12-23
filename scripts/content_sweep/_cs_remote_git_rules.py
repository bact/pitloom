# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``--remote``) for what an
address resolved to: the commit of a Git case, on the element the SBOM
describes (:data:`READS`), and the run record's ``asked`` of a Git address
and of a Hub URL naming a revision.

Each value is checked whole against what the case's repository and typed
address give; the commit id, known only once the repositories are made,
must be the same in the download location and in the ``swhid``.

See also: ``_cs_remote_rules.py`` (the other classes),
``_cs_remote_classify.py`` (the compare).
"""

from __future__ import annotations

import json
import re
from typing import Any, NamedTuple

from _cs_project_rules import UNEXPLAINED
from _cs_remote_corpus import HUB_TARGETS
from _cs_remote_env import GIT_PORT_WORD, LOOPBACK
from _cs_remote_git import (
    HOME_URL,
    MODEL_PATH,
    MOVED,
    REPOS,
    SOURCE_URL,
    SUBFOLDER,
    TAG,
)

__all__ = ["GIT_RULINGS", "READS", "ruled"]

GIT_COMMIT = "git-commit"
GIT_LOCATION = "git-download-location"
GIT_URL_CLAIM = "git-url-claim-replaced"
ASKED = "address-asked"
#: Each class -> the ruling or the plan row it rests on.
GIT_RULINGS = {
    GIT_COMMIT: "step 6 Q8, plan row 6.3 (git-state.md): the commit read is "
    "an `externalIdentifier` of type `swhid`, with its claim at `full`",
    GIT_LOCATION: "step 6 Q8, plan row 6.3: the download location is the "
    "repository, the commit and the folder read (in place of the project's "
    "own URL), with its claim at `full`",
    GIT_URL_CLAIM: "follows from the class above (git-state.md): the claim of "
    "the project's `Source` URL goes with the value it was of",
    ASKED: "step 6 Q9, plan row 6.3: `asked` holds the address of a moved "
    "Git repository, and a Hub URL's repository and revision",
}
_SERVER = f"http://{LOOPBACK}:{GIT_PORT_WORD}/"
_PACKAGE = "software_Package sweep-git-demo"


class GitRead(NamedTuple):
    """What one Git case reads: the element the SBOM describes, the
    repository's path on the server, the branch or tag asked for (``None``:
    the default branch), the folder; the project's own URL the download
    location was, under *label*; and the path typed where the server moved
    it."""

    element: str
    repository: str
    ref: str | None = None
    folder: str = ""
    label: str = ""
    url: str | None = None
    moved_from: str = ""


#: Each Git case of the corpus.
READS = {
    "git-model-file": GitRead(
        "ai_AIPackage tiny",
        REPOS[1],
        "refs/heads/main",
        MODEL_PATH.rsplit("/", 1)[0],
    ),
    "git-moved": GitRead(
        _PACKAGE, REPOS[0], label="Source", url=SOURCE_URL, moved_from=MOVED
    ),
    "git-project": GitRead(_PACKAGE, REPOS[0], label="Source", url=SOURCE_URL),
    "git-tag-folder": GitRead(
        "software_Package sweep-git-sub",
        REPOS[0],
        f"refs/tags/{TAG}",
        SUBFOLDER,
        "Homepage",
        HOME_URL,
    ),
}
_LOCATION = "software_downloadLocation"
_IDENTIFIER = "externalIdentifier"
_CLAIM_PART = "statement.field"
_ASKED_PART = "run.asked"
#: The claim of each value, by its key -> the class.
_CLAIMS = {"download_location": GIT_LOCATION, "swhid": GIT_COMMIT}
_HUB_REVISION = re.compile(
    r"(https://huggingface\.co/[^/?#]+/[^/?#]+)/(?:tree|blob|resolve)/([^/?#]+)"
)

Key = tuple[str, str, str]


def _loaded(text: str | None) -> Any:
    try:
        return json.loads(text or "")
    except ValueError:
        return None


def _commit(head: dict[Key, str], read: GitRead) -> str | None:
    """The commit *head* states for *read*: the download location and the
    ``swhid``, each whole, of one commit; else ``None``."""
    repository = f"{_SERVER}{read.repository}.git"
    folder = f"#subdirectory={read.folder}" if read.folder else ""
    found = re.fullmatch(
        re.escape(f"git+{repository}@") + "([0-9a-f]{40})" + re.escape(folder),
        head.get((read.element, "prop", _LOCATION), ""),
    )
    if found is None:
        return None
    swhid = {
        "externalIdentifierType": "swhid",
        "identifier": f"swh:1:rev:{found.group(1)};origin={repository}",
        "type": "ExternalIdentifier",
    }
    said = _loaded(head.get((read.element, "prop", _IDENTIFIER)))
    return found.group(1) if said == [swhid] else None


def _claim(read: GitRead) -> dict[str, str]:
    """The claim of a value read from the repository of *read*."""
    claim = {
        "asserter": "originator",
        "basis": "declared",
        "kind": "repository",
        "source": f"{_SERVER}{read.repository}.git",
    }
    if read.ref is None:
        claim["rule"] = "default-branch"
    else:
        claim["location"] = read.ref
    return claim


def _property_class(read: GitRead, base: dict[Key, str], key: Key) -> str:
    """The class of the property at *key*, whose head value
    :func:`_commit` has checked; ``""`` if none explains it."""
    if key[2] == _LOCATION and base.get(key) == read.url:
        return GIT_LOCATION
    return GIT_COMMIT if key[2] == _IDENTIFIER and key not in base else ""


def _claim_class(
    read: GitRead, base: dict[Key, str], head: dict[Key, str], key: Key
) -> str:
    """The class of the claim at *key*; ``""`` if none explains it."""
    if key[2] in _CLAIMS:
        new = key not in base and _loaded(head.get(key)) == _claim(read)
        return _CLAIMS[key[2]] if new else ""
    # The `Source` URL's claim goes with its value; a home page is still
    # written, so its claim stays.
    gone = {
        "asserter": "originator",
        "basis": "declared",
        "kind": "manifest",
        "location": "project.urls.Source",
        "source": "pyproject.toml",
    }
    lost = key[2] == "project_url.Source" and key not in head
    if read.label == "Source" and lost and _loaded(base.get(key)) == gone:
        return GIT_URL_CLAIM
    return ""


def _git_class(run: str, sides: tuple[Any, Any], key: Key) -> str:
    """The class of the difference at *key* of the Git run *run* on the
    element its case describes; ``""`` if none explains it."""
    case, config = run.split("/", 1)
    read, (base, head) = READS.get(case), sides
    if read is None or key[0] != read.element or _commit(head, read) is None:
        return ""
    if key[1] == "prop":
        return _property_class(read, base, key)
    # A plain claim: written where the run keeps transparent ones.
    if key[1] != _CLAIM_PART or config != "annotation-full":
        return ""
    return _claim_class(read, base, head, key)


def _asked(case: str) -> dict[str, str] | None:
    """The whole ``asked`` the case's typed address gives; ``None``: a case
    this module says nothing of (its ``asked`` is classed elsewhere)."""
    if case.startswith("git-"):
        read = READS.get(case)
        moved = read.moved_from if read else ""
        return {"target": _SERVER + moved} if moved else {}
    found = _HUB_REVISION.match(HUB_TARGETS.get(case, ""))
    if found is None:
        return None
    return {"target": found.group(1), "revision": found.group(2)}


def ruled(compare: Any, key: Key) -> bool:
    """Class the difference at *key* of *compare* (a run's base and head
    records) where it is one of this module's; ``False`` otherwise."""
    if key[1] == _ASKED_PART:
        expected = _asked(compare.run.split("/", 1)[0])
        if expected is None:
            return False
        said = {
            name: text
            for (_, part, name), text in compare.head.items()
            if part == _ASKED_PART
        }
        right = said == expected and key not in compare.base and key in compare.head
        compare.add(ASKED if right else UNEXPLAINED, key, "address asked for")
        return True
    cls = _git_class(compare.run, (compare.base, compare.head), key)
    if cls:
        compare.add(cls, key, "what the Git address resolved to")
    return bool(cls)
