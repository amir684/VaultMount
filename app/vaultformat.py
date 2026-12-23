"""Create a new Cryptomator vault (vault format 8, SIV_GCM), compatible with the official apps.

Only the empty vault skeleton is produced here: masterkey.cryptomator (scrypt-wrapped keys),
vault.cryptomator (HS256 JWT signed with the master key) and the encrypted root directory.
All later reading and writing is done by cryptomator-cli, never by this code.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import uuid

from cryptography.hazmat.primitives import cmac
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.keywrap import aes_key_unwrap, aes_key_wrap

VAULT_VERSION = 999          # masterkey file "version" used since vault format 8
VAULT_FORMAT = 8
SCRYPT_N, SCRYPT_R = 32768, 8
MIN_PASSWORD_LEN = 8


def _b64(b):
    return base64.b64encode(b).decode()


def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _scrypt(password, salt):
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=1,
                          maxmem=256 * 1024 * 1024, dklen=32)


# ---- AES-SIV (RFC 5297) for directory ids. Written out because the cryptography package's
# ---- AESSIV refuses zero-length input, and the root directory id is the empty string.
def _dbl(block):
    n = int.from_bytes(block, "big") << 1
    if block[0] & 0x80:
        n ^= 0x87
    return (n & ((1 << 128) - 1)).to_bytes(16, "big")


def _cmac(key, data):
    c = cmac.CMAC(algorithms.AES(key))
    c.update(data)
    return c.finalize()


def _s2v(mac_key, plaintext, associated=()):
    d = _cmac(mac_key, bytes(16))
    for s in associated:
        d = bytes(a ^ b for a, b in zip(_dbl(d), _cmac(mac_key, s)))
    if len(plaintext) >= 16:
        t = plaintext[:-16] + bytes(a ^ b for a, b in zip(plaintext[-16:], d))
    else:
        padded = plaintext + b"\x80" + bytes(15 - len(plaintext))
        t = bytes(a ^ b for a, b in zip(_dbl(d), padded))
    return _cmac(mac_key, t)


def siv_encrypt(enc_key, mac_key, plaintext, associated=()):
    """Returns IV||ciphertext, like org.cryptomator.siv.SivMode."""
    iv = _s2v(mac_key, plaintext, associated)
    ctr_iv = bytes(iv[:8]) + bytes([iv[8] & 0x7F, iv[9], iv[10], iv[11], iv[12] & 0x7F, iv[13], iv[14], iv[15]])
    enc = Cipher(algorithms.AES(enc_key), modes.CTR(ctr_iv)).encryptor()
    return iv + enc.update(plaintext) + enc.finalize()


def hash_directory_id(enc_key, mac_key, dir_id=""):
    """Base32(SHA1(SIV(dirId))) -> the folder name under d/ (first 2 chars / remaining 30)."""
    digest = hashlib.sha1(siv_encrypt(enc_key, mac_key, dir_id.encode("utf-8"))).digest()
    return base64.b32encode(digest).decode()


# ---- vault creation
def create_vault(vault_dir, password):
    """Create an empty vault in vault_dir (created if missing, must be empty). Returns the path."""
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f"The password must be at least {MIN_PASSWORD_LEN} characters long.")
    os.makedirs(vault_dir, exist_ok=True)
    if os.listdir(vault_dir):
        raise ValueError("The vault folder must be empty.")

    enc_key, mac_key, salt = secrets.token_bytes(32), secrets.token_bytes(32), secrets.token_bytes(8)
    kek = _scrypt(password, salt)
    masterkey = {
        "version": VAULT_VERSION,
        "scryptSalt": _b64(salt),
        "scryptCostParam": SCRYPT_N,
        "scryptBlockSize": SCRYPT_R,
        "primaryMasterKey": _b64(aes_key_wrap(kek, enc_key)),
        "hmacMasterKey": _b64(aes_key_wrap(kek, mac_key)),
        "versionMac": _b64(hmac.new(mac_key, VAULT_VERSION.to_bytes(4, "big"), hashlib.sha256).digest()),
    }
    header = {"kid": "masterkeyfile:masterkey.cryptomator", "typ": "JWT", "alg": "HS256"}
    payload = {"jti": str(uuid.uuid4()), "format": VAULT_FORMAT, "cipherCombo": "SIV_GCM",
               "shorteningThreshold": 220}
    signing_input = (_b64url(json.dumps(header, separators=(",", ":")).encode()) + "." +
                     _b64url(json.dumps(payload, separators=(",", ":")).encode()))
    signature = hmac.new(enc_key + mac_key, signing_input.encode(), hashlib.sha256).digest()

    with open(os.path.join(vault_dir, "masterkey.cryptomator"), "w", encoding="utf-8") as f:
        json.dump(masterkey, f, indent=2)
    with open(os.path.join(vault_dir, "vault.cryptomator"), "w", encoding="utf-8") as f:
        f.write(signing_input + "." + _b64url(signature))

    # encrypted root directory + its dirid.c9r backup (an empty encrypted file: header only)
    h = hash_directory_id(enc_key, mac_key, "")
    root = os.path.join(vault_dir, "d", h[:2], h[2:])
    os.makedirs(root)
    nonce, content_key = secrets.token_bytes(12), secrets.token_bytes(32)
    header_ct = AESGCM(enc_key).encrypt(nonce, b"\xff" * 8 + content_key, None)
    with open(os.path.join(root, "dirid.c9r"), "wb") as f:
        f.write(nonce + header_ct)
    return vault_dir


def unlock_masterkey(vault_dir, password):
    """Unwrap (enc_key, mac_key) from masterkey.cryptomator. Raises ValueError on a wrong password."""
    with open(os.path.join(vault_dir, "masterkey.cryptomator"), encoding="utf-8") as f:
        m = json.load(f)
    kek = hashlib.scrypt(password.encode("utf-8"), salt=base64.b64decode(m["scryptSalt"]),
                         n=m["scryptCostParam"], r=m["scryptBlockSize"], p=1,
                         maxmem=256 * 1024 * 1024, dklen=32)
    try:
        enc_key = aes_key_unwrap(kek, base64.b64decode(m["primaryMasterKey"]))
        mac_key = aes_key_unwrap(kek, base64.b64decode(m["hmacMasterKey"]))
    except Exception as e:
        raise ValueError("Wrong password.") from e
    expected = hmac.new(mac_key, int(m["version"]).to_bytes(4, "big"), hashlib.sha256).digest()
    if not hmac.compare_digest(base64.b64decode(m["versionMac"]), expected):
        raise ValueError("Wrong password.")
    return enc_key, mac_key
