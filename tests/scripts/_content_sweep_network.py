# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ids of the sweep's two network cases, and SBOMs such as they write.

See also: ``test_content_sweep_network.py`` and
``test_content_sweep_network_failed.py``, which use them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pitloom.extract.remote._hub_claims import HUB_API

REPO = Path(__file__).resolve().parents[2]
PHI = "model-safetensors-phi-tiny-random.safetensors"
HUB = "network-hub-openai-community-gpt2"
PYPI = "network-pypi-six-1.16.0"
SHA = "a" * 40
WHEEL = "https://files.pythonhosted.org/packages/ab/cd/six-1.16.0-py2.py3-none-any.whl"
BLOCK = "LICENCE_SWEEP_NETGUARD"


def hub_sbom(sha: str = SHA, entry: bool = True) -> bytes:
    """A Hub model SBOM: a count whose entry is the Hub's own, as a claim."""
    pkg = "https://x/d#P-1"
    fields = {
        "parameter_count": {
            "source": HUB_API,
            "location": "#/safetensors/total",
            "basis": "detected",
        }
    }
    graph: list[dict[str, Any]] = [
        {
            "type": "ai_AIPackage",
            "spdxId": pkg,
            "software_packageUrl": f"pkg:huggingface/o/m@{sha}",
            "ai_hyperparameter": [{"key": "parameters", "value": "5"}],
        }
    ]
    if entry:
        statement = json.dumps({"kind": "fields", "fields": fields})
        graph.append({"type": "Annotation", "subject": pkg, "statement": statement})
    return json.dumps({"@graph": graph}).encode("ascii")


LOCATED = "Source: PyPI JSON API | Kind: registry | Location: #/urls/0/url"


def pypi_sbom(url: str = WHEEL, entry: bool = True) -> bytes:
    """A wheel SBOM: with *entry*, as a tree before step 6 wrote it, the
    digest the tool measured and the one PyPI declared, else as one writes
    it now. Both have an entry of the address."""
    pkg = "https://x/d#P-2"
    fields = {
        "sha256": {"evidence": "measured_read", "value": "ab", "source": "file"},
        "sha256_declared": {"evidence": "declared", "value": "ab", "source": "PyPI"},
    }
    graph: list[dict[str, Any]] = [
        {
            "type": "software_Package",
            "spdxId": pkg,
            "software_downloadLocation": url,
            "comment": f"Metadata provenance/2: download_location: {LOCATED}",
            "verifiedUsing": [
                {"type": "Hash", "algorithm": "sha256", "hashValue": "c"}
            ],
        }
    ]
    if entry:
        statement = json.dumps({"kind": "fields", "fields": fields})
        graph.append({"type": "Annotation", "subject": pkg, "statement": statement})
    return json.dumps({"@graph": graph}).encode("ascii")
