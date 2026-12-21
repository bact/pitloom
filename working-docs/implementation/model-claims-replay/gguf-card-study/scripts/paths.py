# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where the study's data lives.

GGUF_STUDY_DATA: the public data folder (default: ../data beside this folder).
GGUF_STUDY_PRIVATE: the private corpus's records (default: DATA/private). They
are never part of the repository; without them every step runs on the public
samples only.
"""

import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("GGUF_STUDY_DATA", os.path.join(HERE, "..", "data"))
PRIVATE = os.environ.get("GGUF_STUDY_PRIVATE", os.path.join(DATA, "private"))
