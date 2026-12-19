"""Apache public test keys only. This pipe adapter is a conformance fixture."""
import hmac
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from conformance.test_pages import CORPUS, PQR

DATA = CORPUS / "data"
FILES = sorted(p for p in DATA.rglob("*.parquet.encrypted") if "external_key" not in p.name)


def keys(path):
    if path.parent.name == "aes256":
        return {b"kf": b"01234567890123456789012345678901",
                **{f"kc{i}".encode(): f"1234567890123456789012345678901{i+1}".encode()
                   for i in range(1, 9)}}
    return {b"kf": b"0123456789012345", b"kc1": b"1234567890123450", b"kc2": b"1234567890123451"}


def apply(op, key, aad, data):
    if op == 1:
        return AESGCM(key).decrypt(data[:12], data[12:], aad)
    if op == 2:
        tag = AESGCM(key).encrypt(data[:12], data[12:-16], aad)[-16:]
        if not hmac.compare_digest(tag, data[-16:]):
            raise InvalidTag
        return b""
    raise AssertionError(op)


def crypto(command, src, dst, ring, mode="gcm", prefix=""):
    with subprocess.Popen([PQR, command, src, dst, mode, prefix], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        timer = threading.Timer(20, proc.kill)
        timer.start()
        try:
            def read(size):
                part = proc.stdout.read(size)
                if len(part) != size:
                    raise AssertionError("truncated provider request")
                return part

            while code := proc.stdout.read(1):
                kid, aad, data = [read(int.from_bytes(read(4), "little")) for _ in range(3)]
                try:
                    result = apply(code[0], ring[kid], aad, data)
                    proc.stdin.write(b"\x01" + result)
                except (InvalidTag, KeyError):
                    proc.stdin.write(b"\x00")
                proc.stdin.flush()
            err = proc.stderr.read()
            if proc.wait() == 1 and err and not dst.exists():
                raise ValueError(err.decode().strip())
            if proc.returncode:
                raise subprocess.CalledProcessError(proc.returncode, proc.args, stderr=err)
        finally:
            timer.cancel()


def settings(p):
    return ("ctr" if "_ctr" in p.name else "gcm", "tester" if "_aad" in p.name else "")


class Crypto(unittest.TestCase):
    def test_authenticated_footer(self):
        self.assertEqual(len(FILES), 13)
        with tempfile.TemporaryDirectory() as folder:
            dst = Path(folder) / "footer"
            for src in FILES:
                with self.subTest(file=src.relative_to(DATA)):
                    crypto("crypto-footer", src, dst, keys(src), *settings(src))
                    self.assertIn(dst.read_bytes()[:3], (b"\x15\x02\x19", b"\x15\x04\x19"))
                    dst.unlink()
                    bad = Path(folder) / "damaged"
                    data = bytearray(src.read_bytes())
                    data[-9] ^= 1
                    bad.write_bytes(data)
                    with self.assertRaisesRegex(ValueError, "rejected module"):
                        crypto("crypto-footer", bad, dst, keys(src), *settings(src))

    def test_footer_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            dst = Path(folder) / "footer"
            for src in FILES:
                with self.subTest(file=src.relative_to(DATA)):
                    mode, prefix = settings(src)
                    for ring, algorithm, aad in (({}, mode, prefix), ({b"kf": bytes(16)}, mode, prefix),
                                                 (keys(src), mode, "wrong"),
                                                 (keys(src), "ctr" if mode == "gcm" else "gcm", prefix)):
                        with self.assertRaises(ValueError):
                            crypto("crypto-footer", src, dst, ring, algorithm, aad)
