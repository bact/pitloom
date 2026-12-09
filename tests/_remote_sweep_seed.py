# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Seeded records for the tests of the remote-route sweep's classes
(``scripts/content_sweep --remote``): the elements, a base entry of
today's form, a claim, and the classes of one compare.

See also: ``tests/scripts/test_content_sweep_remote_classify.py``,
``tests/scripts/test_content_sweep_remote_classify_rest.py``.
"""

import json
from types import ModuleType
from typing import Any

MODEL = "ai_AIPackage sweep/full"
DATA = "dataset_DatasetPackage org/data-one"
WHEEL = "software_Package demo-wheel"
HUB = "Hugging Face Hub"
API = {"asserter": "other-party", "basis": "declared", "kind": "registry"}
URL = "http://127.0.0.1:<port>/files/demo_wheel-1.0.0-py3-none-any.whl"
REFUSED = (
    "ERROR: loom wheel: URL='https://pypi.org/project/a\\u200bb/': holds an "
    "invisible or control character; type the address without it [pypi-url-invalid]"
)
OUTCOME = (
    "Source: Hugging Face Hub API | Kind: registry | Outcome: failed | "
    "Reason: access-denied"
)
INVOKED = {
    "source": "command line",
    "kind": "config",
    "location": "target",
    "asserter": "sbom-author",
    "basis": "declared",
}
Records = dict[tuple[str, str, str], str]


def legacy_json(location: str = "", **more: str) -> str:
    entry = {"source": HUB, **more}
    if location:
        entry["location"] = location
    return json.dumps(entry, sort_keys=True)


def claim_json(source: str, kind: str, location: str = "", **more: str) -> str:
    claim = {
        "asserter": "originator",
        "basis": "declared",
        "kind": kind,
        "source": source,
        **more,
    }
    if location:
        claim["location"] = location
    return json.dumps(claim, sort_keys=True)


def api_json(location: str) -> str:
    return json.dumps(
        {**API, "source": "Hugging Face Hub API", "location": location}, sort_keys=True
    )


def claim_text(claim: str) -> str:
    """The claim *claim* (JSON) as a comment's claim string."""
    labels = ("source", "kind", "location", "asserter", "method", "basis")
    loaded = json.loads(claim)
    return " | ".join(
        f"{name.capitalize()}: {loaded[name]}" for name in labels if name in loaded
    )


def classes(
    remote_sweep: dict[str, ModuleType],
    base: Records,
    head: Records,
    run: str = "case/annotation-full",
    reference: Any = None,
) -> list[tuple[str, str]]:
    found = remote_sweep["_cs_remote_classify"].classify_run(
        run, (base, head), reference
    )
    return [(f.cls, f.field) for f in found]
