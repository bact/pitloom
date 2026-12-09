# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-License-Identifier: CC0-1.0

# Never run: Pitloom reads the keywords as literals. Each differs from
# setup.cfg's value and is the one setuptools keeps (see ../README.md).

from setuptools import setup

setup(
    name="sampleproject-setuptools-conflict",
    version="2.0.0",
    license="Apache-2.0",
)
