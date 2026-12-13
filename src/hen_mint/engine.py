from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eth_account import Account

from .config import Config
from .rpc import RpcClient
from .seadrop import (
    PublicDrop,
    decode_public_drop,
    encode_get_public_drop,
    encode_mint_public,
    enforce_price_cap,
    total_price,
)
from .wallets import BurnerWallet, load_wallets


@dataclass
class Preview:
    chain_id: int
    block_number: int
    nft_contract: str
    fee_recipient: str
    quantity: int
    mint_price_wei: int
    total_wei: int
    max_total_wei: int
    starts_at: str
    ends_at: str
    is_open: bool
    max_total_mintable_by_wallet: int
    fee_bps: int
    restrict_fee_recipients: bool
    gas_price_wei: int
    max_gas_price_wei: int


class MintEngine:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.rpc = RpcClient(config.rpc_url)

    def _drop(self) -> PublicDrop:
        raw = self.rpc.eth_call(
            {
                "to": self.config.seadrop,
                "data": encode_get_public_drop(self.config.nft_contract),
            }
        )
        return decode_public_drop(raw)

    def preview(self) -> Preview:
        chain_id = self.rpc.chain_id()
        if chain_id != self.config.chain_id:
            raise ValueError(
                f"chain RPC {chain_id} tidak sama dengan config {self.config.chain_id}"
            )
        drop = self._drop()
        total = total_price(drop, self.config.quantity)
        enforce_price_cap(total, self.config.max_total_wei)
        now = int(time.time())
        return Preview(
            chain_id=chain_id,
            block_number=self.rpc.block_number(),
            nft_contract=self.config.nft_contract,
            fee_recipient=self.config.fee_recipient,
            quantity=self.config.quantity,
            mint_price_wei=drop.mint_price_wei,
            total_wei=total,
            max_total_wei=self.config.max_total_wei,
            starts_at=drop.starts_at.isoformat(),
            ends_at=drop.ends_at.isoformat(),
            is_open=drop.is_open(now),
            max_total_mintable_by_wallet=drop.max_total_mintable_by_wallet,
            fee_bps=drop.fee_bps,
            restrict_fee_recipients=drop.restrict_fee_recipients,
            gas_price_wei=self.rpc.gas_price(),
            max_gas_price_wei=self.config.max_gas_price_wei,
        )

    def doctor(self) -> dict[str, Any]:
        wallets = load_wallets(self.config.wallet_file)
        return {
            "chain_id": self.rpc.chain_id(),
            "expected_chain_id": self.config.chain_id,
            "block_number": self.rpc.block_number(),
            "gas_price_wei": self.rpc.gas_price(),
            "wallets": [
                {"address": w.address, "balance_wei": self.rpc.balance(w.address)}
                for w in wallets
            ],
        }

    def _build_tx(self, wallet: BurnerWallet, preview: Preview) -> dict[str, Any]:
        if preview.gas_price_wei > self.config.max_gas_price_wei:
            raise ValueError("gas price melewati cap; batal")
        data = encode_mint_public(
            self.config.nft_contract,
            self.config.fee_recipient,
            wallet.address,
            self.config.quantity,
        )
        tx: dict[str, Any] = {
            "from": wallet.address,
            "to": self.config.seadrop,
            "value": preview.total_wei,
            "data": data,
            "chainId": self.config.chain_id,
            "nonce": self.rpc.nonce(wallet.address),
            "gasPrice": preview.gas_price_wei,
        }
        # Simulation first: eth_call must succeed before any signing happens.
        self.rpc.eth_call(
            {
                "from": wallet.address,
                "to": self.config.seadrop,
                "value": hex(preview.total_wei),
                "data": data,
            }
        )
        gas = self.rpc.estimate_gas(
            {
                "from": wallet.address,
                "to": self.config.seadrop,
                "value": hex(preview.total_wei),
                "data": data,
            }
        )
        tx["gas"] = int(gas * 1.15)
        needed = preview.total_wei + tx["gas"] * preview.gas_price_wei
        balance = self.rpc.balance(wallet.address)
        if balance < needed:
            raise ValueError(
                f"saldo {wallet.address} kurang: punya {balance} wei, butuh sekitar {needed} wei"
            )
        return tx

    def mint(self, *, execute: bool) -> list[dict[str, Any]]:
        preview = self.preview()
        if not preview.is_open:
            raise ValueError(
                f"public drop belum buka atau sudah tutup ({preview.starts_at} s/d {preview.ends_at})"
            )
        wallets = load_wallets(self.config.wallet_file)
        results: list[dict[str, Any]] = []
        for wallet in wallets:
            try:
                # Re-read price for every wallet; caps are checked again in preview().
                fresh = self.preview()
                tx = self._build_tx(wallet, fresh)
                item: dict[str, Any] = {
                    "wallet": wallet.address,
                    "quantity": self.config.quantity,
                    "total_wei": fresh.total_wei,
                    "gas": tx["gas"],
                    "gas_price_wei": tx["gasPrice"],
                    "mode": "execute" if execute else "dry-run",
                    "status": "simulated",
                }
                if execute:
                    signed = Account.sign_transaction(tx, wallet.private_key)
                    raw = signed.raw_transaction.hex()
                    if not raw.startswith("0x"):
                        raw = "0x" + raw
                    tx_hash = self.rpc.send_raw(raw)
                    item["tx_hash"] = tx_hash
                    item["status"] = "broadcast"
                    item["receipt_status"] = self._wait_receipt(tx_hash)
                results.append(item)
                self._log(item)
            except Exception as exc:
                item = {
                    "wallet": wallet.address,
                    "mode": "execute" if execute else "dry-run",
                    "status": "failed",
                    "error": str(exc),
                }
                results.append(item)
                self._log(item)
                if self.config.stop_on_error:
                    break
        return results

    def _wait_receipt(self, tx_hash: str, timeout: float = 180.0) -> str:
        deadline = time.time() + timeout
        while time.time() < deadline:
            receipt = self.rpc.receipt(tx_hash)
            if receipt:
                return "success" if int(receipt.get("status", "0x0"), 16) == 1 else "reverted"
            time.sleep(3)
        return "pending"

    def watch(self, *, execute: bool) -> list[dict[str, Any]]:
        if self.config.start_at is None:
            raise ValueError("mode watch butuh start_at di config")
        while True:
            now = datetime.now(timezone.utc)
            remaining = (self.config.start_at - now).total_seconds()
            if remaining <= 0:
                break
            print(f"menunggu {remaining:.0f} detik sampai {self.config.start_at.isoformat()}")
            time.sleep(min(self.config.poll_seconds, max(1.0, remaining)))
        return self.mint(execute=execute)

    @staticmethod
    def _log(item: dict[str, Any]) -> None:
        Path("logs").mkdir(exist_ok=True)
        safe = {k: v for k, v in item.items() if "key" not in k.lower()}
        safe["at"] = datetime.now(timezone.utc).isoformat()
        with Path("logs/mint.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(safe, ensure_ascii=False) + "\n")


def preview_dict(preview: Preview) -> dict[str, Any]:
    return asdict(preview)
