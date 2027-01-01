# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The "Generate SBOM" step of ``action.yml`` escapes "%" in an annotation,
which the runner would else decode.

See also: :mod:`tests.scripts.action.test_generate_step`.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.scripts.action._generate_step_shared import _generate_script, _Result

# pylint: disable-next=unused-import,useless-import-alias
from tests.scripts.action._generate_step_shared import (  # noqa: F401
    generate_fixture as generate_fixture,
)


@pytest.mark.parametrize(
    ("stderr", "annotations"),
    [
        (
            "WARNING: 100%%25 x%%0Ay\\r::stop\\n",
            "::warning::100%2525 x%250Ay\n::warning::::stop\n",
        ),
        # Every "%" of a long last line with no newline.
        ("INFO: " + "%%" * 20_000, "::notice::" + "%25" * 20_000 + "\n"),
    ],
    ids=["short", "long-unterminated"],
)
def test_percent_in_annotation_text_is_escaped(
    generate: Callable[..., _Result], stderr: str, annotations: str
) -> None:
    result = generate(LOOM_STDERR=stderr)
    assert annotations in result.output


def test_no_substitution_over_a_whole_line(scripts_dir: Path) -> None:
    """Bash's own takes far longer than one pass of ``sed``."""
    action = scripts_dir.parent / "action.yml"
    assert "line//" not in _generate_script(action)
