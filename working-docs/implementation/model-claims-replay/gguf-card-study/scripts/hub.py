# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Small Hub HTTP helpers with an on-disk cache (generic UA, no token)."""

import hashlib
import json
import os
import tempfile
import time
import urllib.error
import urllib.request

UA = "gguf-metadata-study/0.1"
# Responses are cached outside the repository unless GGUF_STUDY_CACHE says.
CACHE = os.environ.get(
    "GGUF_STUDY_CACHE", os.path.join(tempfile.gettempdir(), "gguf-card-study-cache")
)
os.makedirs(CACHE, exist_ok=True)


def _cpath(key):
    return os.path.join(CACHE, hashlib.sha256(key.encode()).hexdigest()[:32])


def get(url, headers=None, cache=True, binary=False, retries=3):
    key = url + json.dumps(headers or {}, sort_keys=True)
    cp = _cpath(key)
    if cache and os.path.exists(cp):
        with open(cp, "rb") as fh:
            data = fh.read()
        return data if binary else data.decode("utf-8", "replace")
    h = {"User-Agent": UA}
    h.update(headers or {})
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if cache:
                with open(cp, "wb") as fh:
                    fh.write(data)
            return data if binary else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                raise
            last = e
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(2 * (i + 1))
    raise last


def get_json(url, **kw):
    return json.loads(get(url, **kw))
