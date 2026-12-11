# SPDX-License-Identifier: GPL-3.0-only
# Key handling and signing for Arweave. GPL-3.0-only (LICENSE-GPL-3.0 in this repository): sAGI licenses
# public-facing code that makes, holds or uses a key under the GPL, so no closed modification of it can ship.
# Adapted from mindX tools/arweave_turbo.py (BANKON, Apache-2.0, mindX commit aea338796); Apache-2.0 code may be
# included in GPLv3 work. The ANS-104 deepHash, Avro tags and RSA-PSS DataItem signing are kept as written there.
"""Arweave wallet (JWK) and ANS-104 DataItem signing. Opt-in: imported only by thirdparty/storage/arweave.py,
which is imported only when SAGI_STORAGE names arweave. The kernel never imports it.
Needs the `cryptography` package (requirements-storage.txt)."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple


def b64u_enc(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def b64u_dec(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


@dataclass(frozen=True)
class ArweaveWallet:
    jwk: dict
    address: str


def wallet_from_jwk(jwk: dict) -> ArweaveWallet:
    return ArweaveWallet(jwk=jwk, address=b64u_enc(hashlib.sha256(b64u_dec(jwk["n"])).digest()))


def resolve_wallet() -> Optional[ArweaveWallet]:
    raw = os.environ.get("ARWEAVE_JWK")
    if raw:
        return wallet_from_jwk(json.loads(raw))
    path = os.environ.get("ARWEAVE_JWK_PATH")
    if path and Path(path).is_file():
        return wallet_from_jwk(json.loads(Path(path).read_text()))
    return None


def new_wallet(path: Path) -> ArweaveWallet:
    """Generate an RSA-4096 Arweave JWK at `path` (refuses to overwrite)."""
    from cryptography.hazmat.primitives.asymmetric import rsa
    if path.exists():
        raise FileExistsError(path)
    priv = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    n, pub = priv.private_numbers(), priv.private_numbers().public_numbers
    enc = lambda i, size=None: b64u_enc(i.to_bytes(size or (i.bit_length() + 7) // 8, "big"))  # noqa: E731
    jwk = {"kty": "RSA", "n": enc(pub.n), "e": enc(pub.e), "d": enc(n.d, 512), "p": enc(n.p, 256),
           "q": enc(n.q, 256), "dp": enc(n.dmp1, 256), "dq": enc(n.dmq1, 256), "qi": enc(n.iqmp, 256)}
    path.touch(mode=0o600)
    path.write_text(json.dumps(jwk))
    return wallet_from_jwk(jwk)


def _rsa_priv_from_jwk(jwk: dict):
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateNumbers, RSAPublicNumbers
    g = lambda k: int.from_bytes(b64u_dec(jwk[k]), "big")  # noqa: E731
    return RSAPrivateNumbers(g("p"), g("q"), g("d"), g("dp"), g("dq"), g("qi"),
                             RSAPublicNumbers(g("e"), g("n"))).private_key()


def _deep_hash(parts: object) -> bytes:
    """ANS-104 deepHash: SHA-384 over 'list'/'blob' tagged structures."""
    if isinstance(parts, (bytes, bytearray)):
        tag = b"blob" + str(len(parts)).encode()
        return hashlib.sha384(hashlib.sha384(tag).digest() + hashlib.sha384(bytes(parts)).digest()).digest()
    acc = hashlib.sha384(b"list" + str(len(parts)).encode()).digest()
    for p in parts:
        acc = hashlib.sha384(acc + _deep_hash(p)).digest()
    return acc


def _avro_long(n: int) -> bytes:
    z, out = (n << 1) ^ (n >> 63), bytearray()
    while z & ~0x7F:
        out.append((z & 0x7F) | 0x80)
        z >>= 7
    out.append(z & 0x7F)
    return bytes(out)


def _avro_tags(tags: Sequence[Tuple[str, str]]) -> bytes:
    if not tags:
        return b"\x00"
    out = bytearray(_avro_long(len(tags)))
    for k, v in tags:
        kb, vb = k.encode(), v.encode()
        out += _avro_long(len(kb)) + kb + _avro_long(len(vb)) + vb
    return bytes(out + b"\x00")


def build_and_sign_dataitem(wallet: ArweaveWallet, data: bytes, tags: Sequence[Tuple[str, str]],
                            anchor: Optional[bytes] = None) -> Tuple[bytes, bytes, bytes]:
    """Build and sign an ANS-104 DataItem. Returns (item_bytes, item_id, deep_hash)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    sig_type = (1).to_bytes(2, "little")                       # 1 = Arweave RSA-PSS
    owner = b64u_dec(wallet.jwk["n"])
    anchor_b = anchor if anchor is not None else secrets.token_bytes(32)
    tag_bytes = _avro_tags(tags)
    deep = _deep_hash([b"dataitem", b"1", b"1", owner, b"", anchor_b, tag_bytes, data])
    sig = _rsa_priv_from_jwk(wallet.jwk).sign(
        deep, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    item = (sig_type + sig + owner + b"\x00" + b"\x01" + anchor_b + len(tags).to_bytes(8, "little")
            + len(tag_bytes).to_bytes(8, "little") + tag_bytes + data)
    return item, hashlib.sha256(sig).digest(), deep
