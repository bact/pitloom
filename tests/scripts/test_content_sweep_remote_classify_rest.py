# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``scripts/content_sweep
--remote``) that are not about one entry: a source outcome, the run
record, the download location, the output of a refused run, a statement
the base did not write; and what a finding holds.

See also: ``test_content_sweep_remote_classify.py`` (the entries).
"""

import json
from types import ModuleType

import pytest

from tests._remote_sweep_seed import (
    DATA,
    MODEL,
    OUTCOME,
    REFUSED,
    URL,
    WHEEL,
    api_json,
    classes,
    legacy_json,
)

pytestmark = pytest.mark.platform


def test_a_source_outcome_in_both_formats(remote_sweep: dict[str, ModuleType]) -> None:
    head = {
        (MODEL, "statement.source_outcome", OUTCOME): "present",
        (MODEL, "comment.line", f"Source outcome/1: {OUTCOME}"): "present",
    }
    assert classes(remote_sweep, {}, head) == [
        ("source-outcome", "comment.line"),
        ("source-outcome", "statement.source_outcome"),
    ]
    # One lost, one with no reason, another comment line: unexplained.
    assert classes(remote_sweep, head, {}) == [
        ("UNEXPLAINED", "comment.line"),
        ("UNEXPLAINED", "statement.source_outcome"),
    ]
    odd = {
        (MODEL, "statement.source_outcome", "Source: x | Kind: card"): "present",
        (MODEL, "statement.source_outcome", OUTCOME.replace("failed", "ok")): "present",
        (MODEL, "comment.line", "Another line"): "present",
    }
    assert {cls for cls, _ in classes(remote_sweep, {}, odd)} == {"UNEXPLAINED"}


_HUB_SETTINGS = {
    ("run", "run.setting", "hub_fetch_limit"): "fixed",
    ("run", "run.setting", "hub_timeout"): "30 s",
}


def test_the_hub_settings_only_on_a_hub_run(
    remote_sweep: dict[str, ModuleType],
) -> None:
    """Owner, 2026-12-09, "A: only Hub runs": both settings, the limit in
    force, on a run of a Hub case; on any other run they are unexplained,
    as is a Hub run that lost them or writes another limit."""
    hub = "hub-full/annotation-full"
    # One of the two alone, the other missing or of another value: neither
    # is explained.
    for name in ("hub_fetch_limit", "hub_timeout"):
        one = {k: v for k, v in _HUB_SETTINGS.items() if k[2] == name}
        assert classes(remote_sweep, {}, one, run=hub) == [("UNEXPLAINED", name)]
    wrong = {**_HUB_SETTINGS, ("run", "run.setting", "hub_fetch_limit"): "64 B"}
    assert {c for c, _ in classes(remote_sweep, {}, wrong, run=hub)} == {"UNEXPLAINED"}
    found = classes(remote_sweep, {}, _HUB_SETTINGS, run=hub)
    assert found == [
        ("hub-settings", "hub_fetch_limit"),
        ("hub-settings", "hub_timeout"),
    ]
    short = {**_HUB_SETTINGS, ("run", "run.setting", "hub_timeout"): "0.5 s"}
    assert {c for c, _ in classes(remote_sweep, {}, short, run="hub-timeout/x")} == {
        "hub-settings"
    }
    assert ("UNEXPLAINED", "hub_timeout") in classes(remote_sweep, {}, short, run=hub)
    # A Hub case the real command line runs: the default limit.
    refused = "hub-endpoint-refused/comment-full"
    assert {c for c, _ in classes(remote_sweep, {}, _HUB_SETTINGS, run=refused)} == {
        "hub-settings"
    }
    for other in ("pypi-project-page/annotation-full", "git-project/comment-full"):
        found = classes(remote_sweep, {}, _HUB_SETTINGS, run=other)
        assert {c for c, _ in found} == {"UNEXPLAINED"}
    lost = classes(remote_sweep, _HUB_SETTINGS, {}, run=hub)
    assert {c for c, _ in lost} == {"UNEXPLAINED"}
    reader = {("run", "run.setting", "model_reader"): "all"}
    lost_other = classes(remote_sweep, reader, {}, run="pypi-project-page/x")
    assert lost_other == [("UNEXPLAINED", "model_reader")]
    assert classes(
        remote_sweep, {}, {("run", "run.setting", "hub_access"): "on"}, run=hub
    ) == [("UNEXPLAINED", "hub_access")]


def test_the_run_records_new_keys(remote_sweep: dict[str, ModuleType]) -> None:
    head = {
        ("run", "run.asked", "target"): "https://pypi.org/project/Demo/",
        ("run", "run.asked", "version"): "1.0",
    }
    found = classes(remote_sweep, {}, head)
    assert found == sorted(("run-record", key[2]) for key in head)
    head = {**_HUB_SETTINGS, **head}
    # A key of another map, an unknown key, a key lost or changed.
    odd = {
        ("run", "run.setting", "target"): "x",
        ("run", "run.default", "hub_timeout"): "x",
        ("run", "run.setting", "hub_access"): "offline",
    }
    assert {cls for cls, _ in classes(remote_sweep, {}, odd)} == {"UNEXPLAINED"}
    changed = {("run", "run.setting", "hub_timeout"): "1 s"}
    assert classes(remote_sweep, head, {**head, **changed}) == [
        ("UNEXPLAINED", "hub_timeout")
    ]
    assert len(classes(remote_sweep, head, {})) == 4  # lost: unexplained
    assert {cls for cls, _ in classes(remote_sweep, head, {})} == {"UNEXPLAINED"}


def test_the_download_location_is_the_file_fetched(
    remote_sweep: dict[str, ModuleType],
) -> None:
    entry = json.dumps({"file": "f.whl", "source": "PyPI", "value": URL})
    base = {(WHEEL, "statement.legacy", "download_location"): entry}
    prop = (WHEEL, "prop", "software_downloadLocation")
    head = {**base, prop: URL}
    found = classes(remote_sweep, base, head)
    assert found == [("download-location", "software_downloadLocation")]
    # Another URL, another property, no base entry, an element gone.
    assert classes(remote_sweep, base, {**base, prop: URL + "x"}) == [
        ("UNEXPLAINED", "software_downloadLocation")
    ]
    other = (WHEEL, "prop", "software_homePage")
    assert classes(remote_sweep, base, {**base, other: URL}) == [
        ("UNEXPLAINED", "software_homePage")
    ]
    assert classes(remote_sweep, {}, {prop: URL}) == [
        ("UNEXPLAINED", "software_downloadLocation")
    ]
    assert classes(remote_sweep, {(WHEEL, "element", ""): "present"}, {}) == [
        ("UNEXPLAINED", "element")
    ]


def test_a_new_refusal_and_what_it_replaces(
    remote_sweep: dict[str, ModuleType],
) -> None:
    said = (
        "ERROR: loom wheel: URL=x: 'a' is not a valid project name [pypi-url-invalid]"
    )
    base = {
        ("stderr", "line", said): "present",
        ("stderr", "line", "INFO: asked"): "present",
        ("stdout", "line", "SBOM=x"): "present",
        ("exit", "status", ""): "0",
        ("sbom", "written", ""): "yes",
    }
    head = {
        ("stderr", "line", REFUSED): "present",
        ("exit", "status", ""): "1",
        ("sbom", "written", ""): "no",
    }
    found = classes(remote_sweep, base, head)
    assert sorted(found) == [
        ("UNEXPLAINED", "line"),
        ("UNEXPLAINED", "line"),
        ("refusal", "line"),
        ("refusal", "line"),
        ("refusal", "status"),
        ("refusal", "written"),
    ]
    # A base error of another code and another address is not replaced.
    other = ("stderr", "line", "ERROR: loom wheel: URL=y: gone [release-not-found]")
    found = classes(remote_sweep, {**base, other: "present"}, head)
    assert found.count(("UNEXPLAINED", "line")) == 3
    # With no refusal on the head nothing of the output is explained.
    plain = {key: value for key, value in head.items() if key[0] != "stderr"}
    assert {cls for cls, _ in classes(remote_sweep, base, plain)} == {"UNEXPLAINED"}
    # A refusal that still writes an SBOM, or still exits 0, does not
    # explain the status.
    for key, value in ((("sbom", "written", ""), "yes"), (("exit", "status", ""), "0")):
        still = classes(remote_sweep, base, {**head, key: value})
        assert ("refusal", "status") not in still
        assert ("refusal", "written") not in still


def test_a_statement_the_base_did_not_write(
    remote_sweep: dict[str, ModuleType],
) -> None:
    header = {
        (MODEL, "statement", "kind"): "fields",
        (f"Annotation of {MODEL}", "prop", "type"): "Annotation",
    }
    entry = {(MODEL, "statement.field", "version"): api_json("#/sha")}
    run = "case/annotation-minimal"
    found = classes(remote_sweep, {}, {**header, **entry}, run, entry)
    assert found == [
        ("kept-at-minimal", "version"),
        ("statement-added", "kind"),
        ("statement-added", "type"),
    ]
    # With no explained entry, of another element, or lost: unexplained.
    assert {cls for cls, _ in classes(remote_sweep, {}, header, run)} == {"UNEXPLAINED"}
    elsewhere = {(DATA, "statement.field", "version"): api_json("#/sha")}
    found = classes(remote_sweep, {}, {**header, **elsewhere}, run)
    assert ("statement-added", "kind") not in found
    assert {cls for cls, _ in classes(remote_sweep, header, {}, run)} == {"UNEXPLAINED"}


def test_a_finding_holds_both_texts_and_the_place(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {(MODEL, "statement.legacy", "name"): legacy_json("model_id")}
    head = {(MODEL, "statement.field", "name #2"): api_json("#/id")}
    (finding,) = remote_sweep["_cs_remote_classify"].classify_run(
        "hub-full/annotation-full", (base, head), None
    )
    assert finding.run == "hub-full/annotation-full"
    assert finding.detail.startswith(f"{MODEL} | statement.legacy: ")
    assert finding.base == base[(MODEL, "statement.legacy", "name")]
    assert finding.head == api_json("#/id")
    line = {("stderr", "line", "WARNING: new"): "present"}
    (finding,) = remote_sweep["_cs_remote_classify"].classify_run(
        "r/c", ({}, line), None
    )
    assert (finding.field, finding.base, finding.head) == ("line", "-", "WARNING: new")


def test_entry_count_counts_both_forms(remote_sweep: dict[str, ModuleType]) -> None:
    records = {
        (MODEL, "statement.legacy", "a"): "x",
        (MODEL, "comment.v2", "b"): "x",
        (MODEL, "prop", "name"): "x",
        ("run", "run.setting", "c"): "x",
    }
    assert remote_sweep["_cs_remote_classify"].entry_count(records) == 2


_LIMIT = "Source: README.md | Kind: card | Outcome: refused | Reason: {reason}"
Notes = dict[tuple[str, str, str], str]


def _notes(
    old: str, new: str, reason: str = "over-hub-fetch-limit"
) -> tuple[Notes, Notes]:
    """The same outcome in both formats, its note *old*, then *new*."""

    def one(note: str) -> Notes:
        text = f"{_LIMIT.format(reason=reason)} | Note: {note}"
        return {
            (MODEL, "statement.source_outcome", text): "present",
            (MODEL, "comment.line", f"Source outcome/1: {text}"): "present",
        }

    return one(old), one(new)


def test_a_limit_note_in_its_new_form(remote_sweep: dict[str, ModuleType]) -> None:
    """The same limit outcome, the same number, the note in the one form:
    one difference per format."""
    base, head = _notes("limit 5 bytes", "model card, byte limit 5")
    assert classes(remote_sweep, base, head) == [
        ("limit-note-form", "comment.line"),
        ("limit-note-form", "statement.source_outcome"),
    ]


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("limit 5 bytes", "model card, byte limit 6", "over-hub-fetch-limit"),
        ("limit 5 bytes", "model card, byte limit 5", "address-refused"),
        ("limit 5 bytes", "model card limit 5", "over-hub-fetch-limit"),
        ("cut at 5", "model card, byte limit 5", "over-hub-fetch-limit"),
        ("limit 5 bytes", "model card, dataset limit 5", "over-hub-fetch-limit"),
        ("limit 20 datasets", "Hub lookup, byte limit 20", "over-hub-fetch-limit"),
    ],
    ids=[
        "number-changed",
        "not-a-limit",
        "new-form-wrong",
        "old-form-wrong",
        "unit-changed",
        "unit-changed-back",
    ],
)
def test_a_note_change_that_is_not_the_form_is_unexplained(
    remote_sweep: dict[str, ModuleType], old: str, new: str, reason: str
) -> None:
    base, head = _notes(old, new, reason)
    found = classes(remote_sweep, base, head)
    assert ("limit-note-form", "statement.source_outcome") not in found
    assert ("UNEXPLAINED", "statement.source_outcome") in found


def test_another_segment_changed_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base, head = _notes("limit 5 bytes", "model card, byte limit 5")
    moved = {(k[0], k[1], k[2].replace("README", "OTHER")): v for k, v in head.items()}
    found = {cls for cls, _ in classes(remote_sweep, base, moved)}
    assert "UNEXPLAINED" in found
    assert "limit-note-form" not in found


def test_the_reader_settings_are_fixed(remote_sweep: dict[str, ModuleType]) -> None:
    head = {
        ("run", "run.setting", "reader_field_limit"): "fixed",
        ("run", "run.setting", "reader_model_limit"): "fixed",
    }
    assert classes(remote_sweep, {}, head) == [
        ("reader-settings", "reader_field_limit"),
        ("reader-settings", "reader_model_limit"),
    ]
    wrong = {**head, ("run", "run.setting", "reader_field_limit"): "1000 B"}
    assert {cls for cls, _ in classes(remote_sweep, {}, wrong)} == {"UNEXPLAINED"}
    assert {cls for cls, _ in classes(remote_sweep, head, {})} == {"UNEXPLAINED"}


@pytest.mark.parametrize("name", ["reader_field_limit", "reader_model_limit"])
def test_one_reader_setting_alone_is_unexplained(
    remote_sweep: dict[str, ModuleType], name: str
) -> None:
    """Both are written in every run: one new without the other is not
    the ruled change."""
    one = {("run", "run.setting", name): "fixed"}
    assert classes(remote_sweep, {}, one) == [("UNEXPLAINED", name)]
