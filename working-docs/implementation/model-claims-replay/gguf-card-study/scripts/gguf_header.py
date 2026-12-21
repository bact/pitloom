# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Streaming GGUF header reader over HTTP Range requests.

Reads the KV section only (never tensor data). Fetches a growing prefix
(256 KiB, doubling) capped at CAP bytes. String arrays (tokenizer) are walked
by length; their contents are not kept.
"""

import struct
import urllib.error
import urllib.parse
import urllib.request

UA = "gguf-metadata-study/0.1"
CAP = 8 * 1024 * 1024
START = 256 * 1024

SCALAR = {
    0: "<B",
    1: "<b",
    2: "<H",
    3: "<h",
    4: "<I",
    5: "<i",
    6: "<f",
    7: "<?",
    10: "<Q",
    11: "<q",
    12: "<d",
}


class NeedMore(Exception):
    pass


class Prefix:
    def __init__(self, url):
        self.url = url
        self.buf = b""
        self.eof = False
        self.requests = 0

    def grow(self, upto):
        upto = min(upto, CAP)
        if upto <= len(self.buf) or self.eof:
            return False
        req = urllib.request.Request(
            self.url,
            headers={"User-Agent": UA, "Range": f"bytes={len(self.buf)}-{upto - 1}"},
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            if r.status != 206:
                # never read a full body
                raise RuntimeError(f"server ignored Range (status {r.status})")
            chunk = r.read(upto - len(self.buf) + 1)
        self.requests += 1
        if len(chunk) < upto - len(self.buf):
            self.eof = True
        self.buf += chunk
        return True


class Reader:
    def __init__(self, buf):
        self.b = buf
        self.o = 0

    def take(self, n):
        if self.o + n > len(self.b):
            raise NeedMore()
        v = self.b[self.o : self.o + n]
        self.o += n
        return v

    def u(self, fmt):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def s(self, keep=True):
        n = self.u("<Q")
        raw = self.take(n)
        return raw.decode("utf-8", "replace") if keep else None

    def value(self, t, keep=True):
        if t in SCALAR:
            return self.u(SCALAR[t])
        if t == 8:
            return self.s(keep)
        if t == 9:
            et = self.u("<I")
            n = self.u("<Q")
            if et in SCALAR and not keep:
                self.take(struct.calcsize(SCALAR[et]) * n)
                return {"array_of": et, "len": n}
            out = []
            small = keep and n <= 64
            for _ in range(n):
                v = self.value(et, keep=small)
                if small:
                    out.append(v)
            return out if small else {"array_of": et, "len": n}
        raise ValueError(f"unknown GGUF type {t}")


def parse(buf):
    r = Reader(buf)
    if r.take(4) != b"GGUF":
        raise ValueError("bad magic")
    ver = r.u("<I")
    if ver < 2:
        raise ValueError(f"unsupported GGUF version {ver}")
    n_t = r.u("<Q")
    n_kv = r.u("<Q")
    kv = {}
    for _ in range(n_kv):
        k = r.s()
        t = r.u("<I")
        keep = k.startswith("general.") or k.startswith("split.")
        kv[k] = r.value(t, keep=keep)
    return {
        "version": ver,
        "tensor_count": n_t,
        "kv_count": n_kv,
        "kv": kv,
        "kv_bytes": r.o,
    }


def parse_partial(buf):
    """Best-effort: the general.* keys read before the prefix ran out."""
    r = Reader(buf)
    kv = {}
    try:
        r.take(4)
        r.u("<I")
        r.u("<Q")
        n_kv = r.u("<Q")
        for _ in range(n_kv):
            k = r.s()
            t = r.u("<I")
            keep = k.startswith("general.")
            kv[k] = r.value(t, keep=keep)
    except NeedMore:
        pass
    return kv


def read_header(repo, filename, rev="main"):
    url = (
        "https://huggingface.co/"
        + repo
        + "/resolve/"
        + rev
        + "/"
        + urllib.parse.quote(filename)
    )
    p = Prefix(url)
    size = START
    p.grow(size)
    while True:
        try:
            res = parse(p.buf)
            res.update(
                complete=True, bytes_fetched=len(p.buf), range_requests=p.requests
            )
            return res
        except NeedMore:
            if len(p.buf) >= CAP or p.eof:
                kv = parse_partial(p.buf)
                return {
                    "complete": False,
                    "kv": kv,
                    "bytes_fetched": len(p.buf),
                    "range_requests": p.requests,
                }
            size *= 2
            p.grow(size)
