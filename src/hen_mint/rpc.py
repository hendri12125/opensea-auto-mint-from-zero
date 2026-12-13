from __future__ import annotations

import itertools
from typing import Any

import httpx


class RpcError(RuntimeError):
    pass


class RpcClient:
    """Tiny JSON-RPC client; enough for reads, simulation, and raw tx broadcast."""

    def __init__(self, url: str, timeout: float = 20.0) -> None:
        self.url = url
        self._ids = itertools.count(1)
        self._client = httpx.Client(timeout=timeout)

    def call(self, method: str, params: list[Any] | None = None) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "id": next(self._ids),
            "method": method,
            "params": params or [],
        }
        response = self._client.post(self.url, json=payload)
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise RpcError(f"{method} gagal: {body['error']}")
        return body.get("result")

    @staticmethod
    def _int(value: str) -> int:
        return int(value, 16)

    def chain_id(self) -> int:
        return self._int(self.call("eth_chainId"))

    def block_number(self) -> int:
        return self._int(self.call("eth_blockNumber"))

    def balance(self, address: str) -> int:
        return self._int(self.call("eth_getBalance", [address, "latest"]))

    def nonce(self, address: str) -> int:
        return self._int(self.call("eth_getTransactionCount", [address, "pending"]))

    def gas_price(self) -> int:
        return self._int(self.call("eth_gasPrice"))

    def eth_call(self, tx: dict[str, Any]) -> str:
        return self.call("eth_call", [tx, "latest"])

    def estimate_gas(self, tx: dict[str, Any]) -> int:
        return self._int(self.call("eth_estimateGas", [tx]))

    def send_raw(self, raw_hex: str) -> str:
        return self.call("eth_sendRawTransaction", [raw_hex])

    def receipt(self, tx_hash: str) -> dict[str, Any] | None:
        return self.call("eth_getTransactionReceipt", [tx_hash])
