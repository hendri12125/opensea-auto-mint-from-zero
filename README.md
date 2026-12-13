# Hen Auto Mint — OpenSea SeaDrop

Repo auto mint OpenSea yang ditulis dari nol untuk Hen. Fokusnya SeaDrop public mint: preview dulu, simulasi transaksi, batas harga keras, batas gas, multi-wallet burner, dan mode watch terjadwal.

> Default selalu **dry-run**. Transaksi asli hanya jalan kalau kamu menambahkan `--execute --i-understand-real-funds` secara eksplisit.

## Website

Website proyek ada di folder `docs/` dan diterbitkan lewat GitHub Pages:
https://hendri12125.github.io/opensea-auto-mint-from-zero/

## Fitur

- Preview public drop langsung dari kontrak SeaDrop: harga, waktu mulai/selesai, batas per wallet.
- Simulasi `eth_call` sebelum kirim transaksi.
- Cap total harga dan cap gas price; lewat cap = batal.
- Multi-wallet dari file lokal mode `600`; private key tidak pernah dicetak ke log.
- Mode `watch` menunggu waktu fase, lalu mint sesuai konfigurasi yang sudah di-arm.
- Log JSONL tanpa secret.
- Tidak ada approval token, tidak ada transfer otomatis, tidak ada mint diam-diam.

## Struktur

```text
src/hen_mint/
  cli.py       perintah doctor / preview / mint / watch
  config.py    validasi konfigurasi
  rpc.py       JSON-RPC client kecil
  seadrop.py   ABI SeaDrop dan encoding mintPublic
  wallets.py   baca wallet burner dari file lokal
  engine.py    preview, simulasi, eksekusi
tests/
  test_core.py
config.example.json
.env.example
```

## Cara pakai

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
cp config.example.json config.json
```

Isi `.env`:

```bash
RPC_URL=https://...
WALLET_FILE=wallets.txt
```

Buat `wallets.txt` lokal, satu private key burner per baris, lalu kunci izinnya:

```bash
chmod 600 wallets.txt
```

Jangan pakai wallet utama. Jangan commit `.env`, `config.json`, atau `wallets.txt`.

Cek koneksi dan wallet publik:

```bash
hen-mint doctor --config config.json
```

Preview drop:

```bash
hen-mint preview --config config.json
```

Dry-run mint (simulasi saja):

```bash
hen-mint mint --config config.json
```

Mint asli, hanya setelah preview benar:

```bash
hen-mint mint --config config.json --execute --i-understand-real-funds
```

Watch sampai waktu mulai di konfigurasi:

```bash
hen-mint watch --config config.json --execute --i-understand-real-funds
```

## Konfigurasi penting

- `nft_contract`: kontrak NFT target.
- `fee_recipient`: fee recipient SeaDrop yang valid untuk drop itu.
- `quantity`: jumlah mint per wallet.
- `max_total_wei`: batas maksimum total harga per wallet. Wajib diisi.
- `max_gas_price_gwei`: batas gas price. Lewat batas = batal.
- `start_at`: waktu ISO 8601 untuk mode watch, contoh `2026-12-14T20:00:00+07:00`.
- `poll_seconds`: interval cek saat watch.

## Keamanan

- Pakai wallet burner khusus mint, isi seperlunya saja.
- Preview dan simulasi wajib lolos sebelum eksekusi.
- Harga on-chain dibaca ulang tepat sebelum transaksi dibuat.
- Kalau harga berubah melewati cap, transaksi dibatalkan.
- Repo ini tidak menyimpan private key dan tidak mengirim secret ke server mana pun; signing dilakukan lokal.

## Catatan

Versi ini menangani SeaDrop **public mint**. Allowlist/signed mint butuh proof/signature dari OpenSea dan sengaja tidak ditebak di sini; tambahkan hanya dari data resmi drop yang sedang ditargetkan.
