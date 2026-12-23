"""Cryptomator-compatible recovery keys.

Same scheme as org.cryptomator.ui.recoverykey.RecoveryKeyFactory / WordEncoder: the 64 raw master
key bytes (encKey || macKey) + the low 2 bytes of CRC32 = 66 bytes, encoded 12 bits per word with
Cryptomator's 4096-word English list -> 44 words. A key made here can be used in the official app
and vice versa.
"""
import os
import zlib

WORDS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "4096words_en.txt")
WORD_COUNT = 4096
_words = None
_index = None


def words():
    global _words, _index
    if _words is None:
        with open(WORDS_FILE, encoding="ascii") as f:
            lst = [line.strip() for line in f.read().splitlines()][:WORD_COUNT]
        if len(lst) != WORD_COUNT:
            raise RuntimeError("recovery word list is incomplete")
        _words, _index = lst, {w: i for i, w in enumerate(lst)}
    return _words


def encode(data):
    """3 bytes -> 2 words, big-endian bit packing (same as Cryptomator's WordEncoder)."""
    if len(data) % 3:
        raise ValueError("length must be a multiple of 3")
    w = words()
    out = []
    for i in range(0, len(data), 3):
        b1, b2, b3 = data[i], data[i + 1], data[i + 2]
        out.append(w[(b1 << 4) | (b2 >> 4)])
        out.append(w[((b2 & 0x0F) << 8) | b3])
    return " ".join(out)


def decode(text):
    words()
    tokens = [t.lower() for t in text.replace("\u00a0", " ").split()]
    if len(tokens) % 2:
        raise ValueError("A recovery key has an even number of words.")
    out = bytearray()
    for i in range(0, len(tokens), 2):
        try:
            a, b = _index[tokens[i]], _index[tokens[i + 1]]
        except KeyError as e:
            raise ValueError(f"'{e.args[0]}' is not a recovery-key word.") from None
        out.append(a >> 4)
        out.append(((a & 0x0F) << 4) | (b >> 8))
        out.append(b & 0xFF)
    return bytes(out)


def create_recovery_key(raw_key):
    """raw_key = encKey || macKey (64 bytes) -> 44 words."""
    if len(raw_key) != 64:
        raise ValueError("raw key must be 64 bytes")
    crc = zlib.crc32(raw_key) & 0xFFFFFFFF
    return encode(raw_key + bytes([crc & 0xFF, (crc >> 8) & 0xFF]))


def decode_recovery_key(text):
    """44 words -> 64 raw key bytes. Raises ValueError if a word is wrong or the checksum fails."""
    data = decode(text)
    if len(data) != 66:
        raise ValueError(f"A recovery key has 44 words, got {len(text.split())}.")
    raw, crc16 = data[:64], data[64:]
    crc = zlib.crc32(raw) & 0xFFFFFFFF
    if crc16 != bytes([crc & 0xFF, (crc >> 8) & 0xFF]):
        raise ValueError("The recovery key has a typo (checksum mismatch).")
    return raw
