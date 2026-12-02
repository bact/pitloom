# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""A Hugging Face Space, dataset or kernel page names its Git repository,
``<area>/<owner>/<name>``, and a branch and folder as any Git page does.

See also: :mod:`tests.extract.remote.test_git_url` (every other platform).
"""

from __future__ import annotations

import pytest

from pitloom.extract.remote.git_url import parse_git_page


@pytest.mark.parametrize(
    ("url", "repo", "rest"),
    [
        (
            "https://huggingface.co/spaces/o/app/tree/main/src",
            "https://huggingface.co/spaces/o/app",
            ("main", "src"),
        ),
        (
            "https://huggingface.co/datasets/o/data/blob/main/f.csv",
            "https://huggingface.co/datasets/o/data",
            ("main", "f.csv"),
        ),
        (
            "https://huggingface.co/kernels/o/k/tree/main/build",
            "https://huggingface.co/kernels/o/k",
            ("main", "build"),
        ),
        (
            "https://huggingface.co/spaces/o/app",
            "https://huggingface.co/spaces/o/app",
            (),
        ),
    ],
    ids=["space-folder", "dataset-file", "kernel-folder", "space"],
)
def test_a_hugging_face_space_dataset_or_kernel_page_is_read_like_a_git_page(
    url: str, repo: str, rest: tuple[str, ...]
) -> None:
    """The repository is ``<area>/<owner>/<name>``, three segments."""
    page = parse_git_page(url)
    assert (page.repo_url, page.rest) == (repo, rest)
