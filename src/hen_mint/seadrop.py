from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from eth_abi import decode, encode
from eth_utils import keccak

# SeaDrop public-drop tuple:
# (uint80 mintPrice, uint48 startTime, uint48 endTime,
#  uint16 maxTotalMintableByWallet, uint16 feeBps, bool restrictFeeRecipients)
PUBLIC_DROP_TYPES = ["(uint80,uint48,uint48,uint16,uint16,bool)"]


def selector(signature: str) -> bytes:
    return keccak(text=signature)[:4]


@dataclass(frozen=True)
class PublicDrop:
    mint_price_wei: int
    start_time: int
    end_time: int
    max_total_mintable_by_wallet: int
    fee_bps: int
    restrict_fee_recipients: bool

    @property
    def starts_at(self) -> datetime:
        return datetime.fromtimestamp(self.start_time, tz=timezone.utc)

    @property
    def ends_at(self) -> datetime:
        return datetime.fromtimestamp(self.end_time, tz=timezone.utc)

    def is_open(self, now: int) -> bool:
        return self.start_time <= now <= self.end_time


def encode_get_public_drop(nft_contract: str) -> str:
    data = selector("getPublicDrop(address)") + encode(["address"], [nft_contract])
    return "0x" + data.hex()


def decode_public_drop(raw_hex: str) -> PublicDrop:
    raw = bytes.fromhex(raw_hex.removeprefix("0x"))
    (values,) = decode(PUBLIC_DROP_TYPES, raw)
    return PublicDrop(
        mint_price_wei=int(values[0]),
        start_time=int(values[1]),
        end_time=int(values[2]),
        max_total_mintable_by_wallet=int(values[3]),
        fee_bps=int(values[4]),
        restrict_fee_recipients=bool(values[5]),
    )


def encode_mint_public(
    nft_contract: str,
    fee_recipient: str,
    minter_if_not_payer: str,
    quantity: int,
) -> str:
    signature = "mintPublic(address,address,address,uint256)"
    data = selector(signature) + encode(
        ["address", "address", "address", "uint256"],
        [nft_contract, fee_recipient, minter_if_not_payer, quantity],
    )
    return "0x" + data.hex()


def total_price(drop: PublicDrop, quantity: int) -> int:
    if quantity <= 0:
        raise ValueError("quantity harus lebih dari 0")
    return drop.mint_price_wei * quantity


def enforce_price_cap(total_wei: int, max_total_wei: int) -> None:
    if total_wei > max_total_wei:
        raise ValueError(
            f"total harga {total_wei} wei melewati cap {max_total_wei} wei; batal"
        )
