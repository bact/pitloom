# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in the URL of a dataset that stands over another reference's:
written masked, as of each value of a conflict record.

See also: tests/assemble/test_dataset_conflict_records.py (the records).
"""

from __future__ import annotations

import json
import re
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.credential_policy import CredentialPolicy, fingerprint
from tests._assembling import build_model
from tests._author_routes import CREATED
from tests._dataset_records import reference, statements

_URL = "https://bob:FAKEpw12345@x.org/a"
_OTHER = "https://x.org/b"
_PURL = "pkg:generic/d?download_url=https://bob:FAKEpw12345%40x.org/a"


def _sbom(policy: CredentialPolicy, *urls: str) -> str:
    info = AiModelFormatInfo(model_format=AiModelFormat.GGUF)
    found = [reference(f"{at}.md", download_url=url) for at, url in enumerate(urls)]
    model = AiModelMetadata(name="m", format_info=info, datasets=found)
    return build_model(model, CREATED).to_json(credentials=policy)


def _dataset(sbom: str) -> dict[str, Any]:
    graph = json.loads(sbom)["@graph"]
    (package,) = [e for e in graph if e["type"] == "dataset_DatasetPackage"]
    return dict(package)


def _policy(*values: str) -> CredentialPolicy:
    return CredentialPolicy(refuse=True, accepted=frozenset(map(fingerprint, values)))


@pytest.mark.parametrize("policy", [CredentialPolicy(), _policy(_URL, _PURL)])
def test_the_value_that_stands_is_written_masked(
    policy: CredentialPolicy, caplog: pytest.LogCaptureFixture
) -> None:
    """In the URL, the PURL and the record; none is said to be as written."""
    sbom = _sbom(policy, _URL, _OTHER)
    package = _dataset(sbom)
    assert package["software_downloadLocation"] == "https://***:***@x.org/a"
    assert package["software_packageUrl"] == _PURL.replace("bob:FAKEpw12345", "***:***")
    (record,), _ = statements(sbom)
    values = [one["value"] for one in record["candidate"]]
    assert values == ["https://***:***@x.org/a", _OTHER]
    err = caplog.text
    assert "FAKEpw12345" not in sbom + err
    assert "as written" not in err and "the SBOM states it masked" in err


@pytest.mark.parametrize("accepted", [(), (_URL,), (_PURL,)])
def test_each_value_is_refused_until_accepted(accepted: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="credential"):
        _sbom(_policy(*accepted), _URL, _OTHER)


@pytest.mark.parametrize("urls", [(_URL,), (_URL, _OTHER)], ids=["alone", "conflict"])
def test_the_fingerprints_to_accept_are_the_same(
    urls: tuple[str, ...], caplog: pytest.LogCaptureFixture
) -> None:
    """With a conflict and without."""
    with pytest.raises(ValueError, match="credential"):
        _sbom(_policy(), *urls)
    said = set(re.findall(r'accepted=\["(sha256:\w+)', caplog.text))
    assert said == {fingerprint(_URL), fingerprint(_PURL)}
