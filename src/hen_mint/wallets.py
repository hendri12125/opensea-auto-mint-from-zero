from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from eth_account import Account


@dataclass(frozen=True)
class BurnerWallet:
    address: str
    private_key: str  # never log this value


def load_wallets(path: Path, *, require_locked: bool = True) -> list[BurnerWallet]:
    if not path.exists():
        raise FileNotFoundError(f"wallet file tidak ditemukan: {path}")
    mode = stat.S_IMODE(path.stat().st_mode)
    if require_locked and mode & 0o077:
        raise PermissionError(
            f"{path} terlalu terbuka (mode {oct(mode)}); jalankan chmod 600 {path}"
        )
    wallets: list[BurnerWallet] = []
    seen: set[str] = set()
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key = line if line.startswith("0x") else "0x" + line
        try:
            account = Account.from_key(key)
        except Exception as exc:
            raise ValueError(f"private key tidak valid di baris {number}") from exc
        if account.address in seen:
            continue
        seen.add(account.address)
        wallets.append(BurnerWallet(address=account.address, private_key=key))
    if not wallets:
        raise ValueError("wallet file kosong")
    return wallets
