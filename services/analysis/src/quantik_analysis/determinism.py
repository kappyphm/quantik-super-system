"""Seed xác định từ mã bằng blake2b."""

from __future__ import annotations

import hashlib

import numpy as np


def seed_from_symbol(symbol: str, salt: str = "") -> int:
    digest = hashlib.blake2b(f"{symbol.upper()}|{salt}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") % (2**32)


def rng_from_symbol(symbol: str, salt: str = "") -> np.random.Generator:
    return np.random.default_rng(seed_from_symbol(symbol, salt))
