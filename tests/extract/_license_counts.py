# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The work that comparing licences takes, counted.

See also: :mod:`tests.extract.test_license_many` and
:mod:`tests.extract.test_license_apart` (its users).
"""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _conflict_written
from pitloom.extract import _license_classify, _license_relation
from pitloom.extract._license_declared import DeclaredLicences
from pitloom.extract._license_root_read import RootRead


@contextmanager
def counted() -> Iterator[Counter[str]]:
    """Every comparison of two statements, wherever it is made, every value
    that is classified, and every search of a list of statements."""
    counts: Counter[str] = Counter()

    def counting(name: str, plain: Callable[..., Any]) -> Callable[..., Any]:
        def one(*given: Any, **named: Any) -> Any:
            counts[name] += 1
            return plain(*given, **named)

        return one

    plain = _license_relation.relate
    users = [
        module
        for name, module in list(sys.modules.items())
        if name.startswith("pitloom.") and getattr(module, "relate", None) is plain
    ]
    assert len(users) > 5
    with pytest.MonkeyPatch.context() as patched:
        for module in users:
            patched.setattr(module, "relate", counting("relate", plain))
        # each call of the public ones is one of this
        # pylint: disable-next=protected-access
        classify = _license_classify._classify
        patched.setattr(_license_classify, "_classify", counting("read", classify))
        same = RootRead.__eq__
        patched.setattr(RootRead, "__eq__", counting("search", same))
        # pylint: disable-next=protected-access
        place = _conflict_written._same_source
        patched.setattr(_conflict_written, "_same_source", counting("place", place))
        made = DeclaredLicences.__init__
        patched.setattr(DeclaredLicences, "__init__", counting("made", made))
        yield counts
