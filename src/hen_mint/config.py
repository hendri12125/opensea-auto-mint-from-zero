from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from eth_utils import is_address, to_checksum_address

ZERO = "0x0000000000000000000000000000000000000000"
DEFAULT_SEADROP = "0x00005EA00Ac477B1030CE78506496e8C2a9F5B87"


class ConfigError(ValueError):
    pass


def checked_address(value: str, field: str, *, allow_zero: bool = False) -> str:
    if not isinstance(value, str) or not is_address(value):
        raise ConfigError(f"{field} bukan alamat EVM yang valid")
    address = to_checksum_address(value)
    if not allow_zero and address.lower() == ZERO:
        raise ConfigError(f"{field} masih alamat nol; isi alamat target yang benar")
    return address


@dataclass(frozen=True)
class Config:
    chain_id: int
    seadrop: str
    nft_contract: str
    fee_recipient: str
    quantity: int
    max_total_wei: int
    max_gas_price_gwei: float
    start_at: datetime | None
    poll_seconds: float
    stop_on_error: bool
    rpc_url: str
    wallet_file: Path

    @property
    def max_gas_price_wei(self) -> int:
        return int(self.max_gas_price_gwei * 1_000_000_000)


def load_env_file(path: Path = Path(".env")) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def load_config(path: str | Path) -> Config:
    load_env_file()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError("config harus berupa objek JSON")

    quantity = int(data.get("quantity", 1))
    if quantity <= 0 or quantity > 100:
        raise ConfigError("quantity harus antara 1 dan 100")

    max_total_wei = int(data.get("max_total_wei", 0))
    if max_total_wei < 0:
        raise ConfigError("max_total_wei tidak boleh negatif")

    max_gas = float(data.get("max_gas_price_gwei", 50))
    if max_gas <= 0:
        raise ConfigError("max_gas_price_gwei harus lebih dari 0")

    start_raw = data.get("start_at")
    start_at = None
    if start_raw:
        start_at = datetime.fromisoformat(str(start_raw).replace("Z", "+00:00"))
        if start_at.tzinfo is None:
            raise ConfigError("start_at wajib menyertakan timezone")

    rpc_url = os.environ.get("RPC_URL", "").strip()
    if not rpc_url.startswith(("https://", "http://")):
        raise ConfigError("RPC_URL belum diisi di environment atau .env")

    wallet_file = Path(os.environ.get("WALLET_FILE", "wallets.txt")).expanduser()

    return Config(
        chain_id=int(data.get("chain_id", 1)),
        seadrop=checked_address(str(data.get("seadrop", DEFAULT_SEADROP)), "seadrop"),
        nft_contract=checked_address(str(data.get("nft_contract", ZERO)), "nft_contract"),
        fee_recipient=checked_address(str(data.get("fee_recipient", ZERO)), "fee_recipient"),
        quantity=quantity,
        max_total_wei=max_total_wei,
        max_gas_price_gwei=max_gas,
        start_at=start_at,
        poll_seconds=max(1.0, float(data.get("poll_seconds", 5))),
        stop_on_error=bool(data.get("stop_on_error", True)),
        rpc_url=rpc_url,
        wallet_file=wallet_file,
    )
