r"""Unit tests for vault creation, key-file handling and recovery keys (no cryptomator-cli needed).
Run:  python tests\test_vaultformat.py"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
from vaultmount import recovery  # noqa: E402
from vaultmount import vaultformat as vf

failures = 0


def check(cond, what):
    global failures
    print(("PASS " if cond else "FAIL ") + what)
    failures += 0 if cond else 1


def expect_error(fn, what):
    try:
        fn()
        check(False, what)
    except ValueError:
        check(True, what)


# ---- word encoder: Cryptomator's bit packing and known properties
check(len(recovery.words()) == 4096 and recovery.words()[:3] == ["ad", "ah", "as"], "word list loaded (4096 words)")
check(recovery.encode(bytes([0x12, 0x34, 0x56])) == f"{recovery.words()[0x123]} {recovery.words()[0x456]}",
      "encode packs 0x123456 into words #0x123 and #0x456 (big-endian)")
check(recovery.decode(recovery.encode(bytes(range(66)))) == bytes(range(66)), "encode/decode round trip")
zero_key = recovery.create_recovery_key(bytes(64))
check(len(zero_key.split()) == 44, "recovery key of 64 bytes is 44 words (official test property)")
check(recovery.decode_recovery_key(zero_key) == bytes(64), "recovery key decodes back to the raw key")
expect_error(lambda: recovery.decode_recovery_key("pathway"), "odd word count rejected")
expect_error(lambda: recovery.decode_recovery_key("pathway lift"), "too short rejected")
expect_error(lambda: recovery.decode_recovery_key("Backpfeifengesicht Schweinehund"), "unknown words rejected")
w = zero_key.split(); w[3] = recovery.words()[(recovery.words().index(w[3]) + 1) % 4096]
expect_error(lambda: recovery.decode_recovery_key(" ".join(w)), "single wrong word fails the checksum")
check(recovery.decode_recovery_key(zero_key.upper().replace(" ", "  \n")) == bytes(64), "decoding tolerates case and whitespace")

# ---- vault lifecycle
tmp = tempfile.mkdtemp(prefix="vaultmount-unit-")
try:
    v = os.path.join(tmp, "V")
    vf.create_vault(v, "password-one")
    check(vf.inspect_vault(v) == ("ok", ""), "new vault inspects as ok")
    ek, mk = vf.unlock_masterkey(v, "password-one")
    check(vf.keys_match_vault(v, ek, mk), "vault.cryptomator signature matches the master key")
    check(not vf.keys_match_vault(v, mk, ek), "swapped keys do not match")
    rk = vf.recovery_key(v, "password-one")
    check(len(rk.split()) == 44 and recovery.decode_recovery_key(rk) == ek + mk, "recovery key encodes encKey||macKey")

    vf.change_password(v, "password-one", "password-two")
    check(vf.unlock_masterkey(v, "password-two") == (ek, mk), "change_password keeps the same master key")
    expect_error(lambda: vf.unlock_masterkey(v, "password-one"), "old password no longer works")
    bk = [f for f in os.listdir(v) if f.startswith("masterkey.cryptomator.") and f.endswith(".bkup")]
    check(len(bk) == 1 and len(bk[0]) == len("masterkey.cryptomator.XXXXXXXX.bkup"), f"old key file kept as backup {bk}")

    vf.reset_password(v, rk, "password-three")
    check(vf.unlock_masterkey(v, "password-three") == (ek, mk), "reset_password from recovery key restores the same master key")
    other = os.path.join(tmp, "Other"); vf.create_vault(other, "password-xyz")
    expect_error(lambda: vf.reset_password(v, vf.recovery_key(other, "password-xyz"), "password-four"),
                 "recovery key of another vault is rejected")
    expect_error(lambda: vf.create_vault(v, "password-five"), "non-empty folder rejected")
    expect_error(lambda: vf.create_vault(os.path.join(tmp, "Short"), "short"), "short password rejected")

    # ---- inspection of unsupported vaults
    hub = os.path.join(tmp, "Hub"); os.makedirs(hub)
    import base64
    import json
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    open(os.path.join(hub, "vault.cryptomator"), "w").write(b({"kid": "hub+https://hub.example/x", "alg": "HS256"}) + "." + b({"format": 8}) + ".sig")
    check(vf.inspect_vault(hub)[0] == "hub", "Hub vault detected")
    old = os.path.join(tmp, "Old"); os.makedirs(old)
    json.dump({"version": 7}, open(os.path.join(old, "masterkey.cryptomator"), "w"))
    check(vf.inspect_vault(old) == ("old_format", "7"), "format-7 vault detected")
    newer = os.path.join(tmp, "Newer"); os.makedirs(newer)
    open(os.path.join(newer, "vault.cryptomator"), "w").write(b({"kid": "masterkeyfile:masterkey.cryptomator"}) + "." + b({"format": 9}) + ".sig")
    check(vf.inspect_vault(newer) == ("new_format", "9"), "future format detected")
    nomk = os.path.join(tmp, "NoKey"); os.makedirs(nomk)
    open(os.path.join(nomk, "vault.cryptomator"), "w").write(b({"kid": "masterkeyfile:masterkey.cryptomator"}) + "." + b({"format": 8}) + ".sig")
    check(vf.inspect_vault(nomk)[0] == "missing_masterkey", "missing masterkey.cryptomator detected")
    check(vf.inspect_vault(tmp)[0] == "not_vault", "plain folder is not a vault")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n%d failure(s)" % failures)
sys.exit(1 if failures else 0)
