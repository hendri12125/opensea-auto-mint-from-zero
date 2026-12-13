from hen_mint.config import ConfigError, checked_address
from hen_mint.seadrop import (
    PublicDrop,
    encode_mint_public,
    enforce_price_cap,
    selector,
    total_price,
)


def test_checked_address_rejects_zero():
    try:
        checked_address("0x0000000000000000000000000000000000000000", "nft_contract")
    except ConfigError:
        return
    raise AssertionError("alamat nol harus ditolak")


def test_price_cap():
    drop = PublicDrop(100, 0, 9999999999, 2, 500, True)
    assert total_price(drop, 2) == 200
    enforce_price_cap(200, 200)
    try:
        enforce_price_cap(201, 200)
    except ValueError:
        return
    raise AssertionError("harga di atas cap harus batal")


def test_mint_public_encoding_shape():
    data = encode_mint_public(
        "0x0000000000000000000000000000000000000001",
        "0x0000000000000000000000000000000000000002",
        "0x0000000000000000000000000000000000000003",
        1,
    )
    expected = "0x" + selector("mintPublic(address,address,address,uint256)").hex()
    assert data.startswith(expected)
    assert len(data) == 2 + (4 + 32 * 4) * 2
