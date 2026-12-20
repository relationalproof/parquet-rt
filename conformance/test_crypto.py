"""Apache public test keys only. This pipe adapter is a conformance fixture."""
from base64 import b64decode
import hmac
import json
import os
import struct
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.parquet.encryption as pe

from conformance.idl import exact, footer, spec
from conformance.test_matrix import java, run
from conformance.test_page_index import region
from conformance.test_pages import CORPUS, PQR

DATA = CORPUS / "data"
FILES = sorted(DATA.rglob("*.parquet.encrypted"))


def keys(path):
    if path.parent.name == "aes256":
        return {b"kf": b"01234567890123456789012345678901",
                **{f"kc{i}".encode(): f"1234567890123456789012345678901{i+1}".encode()
                   for i in range(1, 9)}}
    masters = {b"kf": b"0123456789012345", b"kc1": b"1234567890123450", b"kc2": b"1234567890123451"}
    if path.name != "external_key_material_java.parquet.encrypted":
        return masters
    # The pinned fixture uses the Apache InMemoryKMS double-wrapping convention.
    # Read only its known local sidecar, never a path or URL from a request.
    sidecar = DATA / ("_KEY_MATERIAL_FOR_" + path.name + ".json")
    result = {}
    for ref, value in json.loads(sidecar.read_text()).items():
        obj = json.loads(value)
        master = obj["masterKeyID"].encode()
        kek = apply(1, masters[master], master, b64decode(obj["wrappedKEK"]))
        dek = apply(1, kek, b64decode(obj["keyEncryptionKeyID"]), b64decode(obj["wrappedDEK"]))
        kid = dict(keyMaterialType="PKMT1", internalStorage=False, keyReference=ref)
        result[json.dumps(kid, separators=(",", ":")).encode()] = dek
    return result


def apply(op, key, aad, data):
    if op == 1:
        return AESGCM(key).decrypt(data[:12], data[12:], aad)
    if op == 2:
        tag = AESGCM(key).encrypt(data[:12], data[12:-16], aad)[-16:]
        if not hmac.compare_digest(tag, data[-16:]):
            raise InvalidTag
        return b""
    if op == 3:
        ctx = Cipher(algorithms.AES(key), modes.CTR(data[:12] + b"\0\0\0\1")).decryptor()
        return ctx.update(data[12:]) + ctx.finalize()
    if op in (5, 6):
        nonce = os.urandom(12)
        if op == 5:
            return nonce + AESGCM(key).encrypt(nonce, data, aad)
        ctx = Cipher(algorithms.AES(key), modes.CTR(nonce + b"\0\0\0\1")).encryptor()
        return nonce + ctx.update(data) + ctx.finalize()
    raise AssertionError(op)


def crypto(command, src, dst, ring, mode="gcm", prefix="", *extra):
    with subprocess.Popen([PQR, command, src, dst, mode, prefix, *extra], stdin=subprocess.PIPE,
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
                    result = os.urandom(8) if code[0] == 4 else apply(code[0], ring[kid], aad, data)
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


class MemoryKeys(pe.KmsClient):
    """Ephemeral key handles shared with the test adapter. Never serialize keys."""

    def __init__(self):
        super().__init__()
        self.handles = {}
        self.metadata = None

    def wrap_key(self, key_bytes, master_key_identifier):
        handle = os.urandom(16).hex()
        self.handles[handle] = key_bytes
        return handle

    def unwrap_key(self, wrapped_key, master_key_identifier):
        return self.handles[wrapped_key]

    def __getitem__(self, item):
        self.metadata = item
        return self.handles[json.loads(item)["wrappedDEK"]]


class Crypto(unittest.TestCase):
    def test_authenticated_footer(self):
        self.assertEqual(len(FILES), 14)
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

    def test_decrypt_columns(self):
        pairs = []
        with tempfile.TemporaryDirectory() as folder:
            for i, src in enumerate(FILES):
                dst = Path(folder) / f"{i}.parquet"
                with self.subTest(file=src.relative_to(DATA)):
                    crypto("decrypt", src, dst, keys(src), *settings(src))
                    pairs.extend([src, dst])
            if pairs:
                java("crypto", *pairs)

    def test_reject_corrupt_modules(self):
        with tempfile.TemporaryDirectory() as folder:
            dst = Path(folder) / "out"
            bad = Path(folder) / "damaged"
            src = DATA / "uniform_encryption.parquet.encrypted"
            original = src.read_bytes()
            first_body = 8 + int.from_bytes(original[4:8], "little")
            for offset in (8, first_body + 4):
                data = bytearray(original)
                data[offset] ^= 1
                bad.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "rejected module"):
                    crypto("decrypt", bad, dst, keys(src))
            for end in (0, 11, len(original) - 1):
                bad.write_bytes(original[:end])
                with self.assertRaises(ValueError):
                    crypto("decrypt", bad, dst, keys(src))
            src = DATA / "encrypt_columns_plaintext_footer.parquet.encrypted"
            with self.assertRaisesRegex(ValueError, "rejected module"):
                crypto("decrypt", src, dst, {b"kf": keys(src)[b"kf"]})

    def test_encrypt_columns(self):
        pairs = []
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "aes256").mkdir()
            src = root / "plain.parquet"
            raw = root / "input.raw"
            raw.write_bytes(struct.pack("<514q", *range(-257, 257)))
            run(PQR, "write", raw, src, "1", "2", "100", "19")
            nested = root / "nested.parquet"
            table = pa.table({"c0": [[1, 2], [], [3], None] * 200,
                              "c1": [b"\xff\x00", None, b"", b"a"] * 200})
            pq.write_table(table, nested, row_group_size=311, compression="snappy",
                           data_page_version="1.0", write_page_checksum=True,
                           write_batch_size=50, data_page_size=100)
            for plain in (src, nested):
                for mode in ("gcm", "ctr"):
                    for split in (False, True):
                        with self.subTest(plain=plain.name, mode=mode, split=split):
                            parent = root / "aes256" if split else root
                            dst = parent / f"{plain.stem}_{mode}_aad.parquet"
                            back = root / "back.parquet"
                            cmd = "encrypt-split" if split else "encrypt"
                            crypto(cmd, plain, dst, keys(dst), mode, "tester")
                            sealed = dst.read_bytes()
                            self.assertEqual(sealed[:4], b"PARE")
                            self.assertEqual(sealed[-4:], b"PARE")
                            self.assertEqual(b"tester" in sealed, not split)
                            crypto("decrypt", dst, back, keys(dst), mode, "tester")
                            self.assertTrue(pq.read_table(plain).equals(pq.read_table(back)))
                            pairs.extend([dst, plain])
            if pairs:
                java("crypto", *pairs)

    def test_encrypted_v2(self):
        table = pa.table({"a": [[1, 2], [], [3], None] * 100,
                          "b": [b"a", None, b"", b"xyz"] * 100})
        options = dict(data_page_version="2.0", compression="snappy", row_group_size=103,
                       write_page_checksum=True, write_batch_size=24, data_page_size=64,
                       write_page_index=True)
        with tempfile.TemporaryDirectory() as folder:
            plain, arrow, rattle, back = (Path(folder) / f"{name}.parquet"
                                          for name in ("plain", "arrow", "rattle", "back"))
            pq.write_table(table, plain, **options)
            for mode in ("gcm", "ctr"):
                with self.subTest(mode=mode):
                    client = MemoryKeys()
                    factory = pe.CryptoFactory(lambda config: client)
                    conf = pe.KmsConnectionConfig()
                    config = pe.EncryptionConfiguration(
                        "test", uniform_encryption=True, double_wrapping=False,
                        encryption_algorithm="AES_GCM_V1" if mode == "gcm" else "AES_GCM_CTR_V1")
                    props = factory.file_encryption_properties(conf, config)
                    pq.write_table(table, arrow, encryption_properties=props, **options)
                    crypto("decrypt", arrow, back, client, mode)
                    self.assertTrue(table.equals(pq.read_table(back)))
                    crypto("decrypt-file", arrow, back, client, mode)
                    restored = pq.ParquetFile(back, page_checksum_verification=True)
                    self.assertTrue(table.equals(restored.read()))
                    for group in range(restored.num_row_groups):
                        for leaf in range(2):
                            col = restored.metadata.row_group(group).column(leaf)
                            self.assertTrue(col.has_column_index and col.has_offset_index)
                    restored.close()
                    before, after = plain.read_bytes(), back.read_bytes()
                    for a, b in zip(footer(before).row_groups, footer(after).row_groups, strict=True):
                        for x, y in zip(a.columns, b.columns, strict=True):
                            self.assertEqual(region(before, x, "column_index"), region(after, y, "column_index"))
                            orig = exact(spec.OffsetIndex, region(before, x, "offset_index"))
                            moved = exact(spec.OffsetIndex, region(after, y, "offset_index"))
                            self.assertEqual(orig.unencoded_byte_array_data_bytes,
                                             moved.unencoded_byte_array_data_bytes)
                            self.assertEqual(moved.page_locations[0].offset, y.meta_data.data_page_offset)
                            self.assertEqual([p.first_row_index for p in orig.page_locations],
                                             [p.first_row_index for p in moved.page_locations])
                    crypto("encrypt", plain, rattle, client, mode, "", client.metadata.decode())
                    dec = factory.file_decryption_properties(conf)
                    reader = pq.ParquetFile(rattle, decryption_properties=dec,
                                            page_checksum_verification=True)
                    self.assertTrue(table.equals(reader.read()))

    def test_signed_mixed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plain = root / "plain.parquet"
            table = pa.table({"public": [1, 2, 3, 4], "private": [None, b"secret", b"x", b"y"]})
            pq.write_table(table, plain, row_group_size=2, compression=None, write_page_checksum=True)
            pairs = []
            for mode in ("gcm", "ctr"):
                dst = root / f"{mode}.parquet"
                back = root / "back.parquet"
                crypto("encrypt-signed", plain, dst, keys(dst), mode)
                sealed = dst.read_bytes()
                self.assertEqual((sealed[:4], sealed[-4:]), (b"PAR1", b"PAR1"))
                self.assertNotIn(b"secret", sealed)
                self.assertTrue(table.select(["public"]).equals(pq.read_table(dst, columns=["public"])))
                crypto("decrypt", dst, back, keys(dst), mode)
                self.assertTrue(table.equals(pq.read_table(back)))
                pairs.extend([dst, plain])
            java("crypto", *pairs)

    def test_crypto_metadata(self):
        from conformance.idl import exact, parse, spec
        with tempfile.TemporaryDirectory() as d:
            src, dst, plain, back = (Path(d) / name for name in ("in", "encrypted", "footer", "out"))
            table = pa.table({"a": [1, 2], "b": [3, 4]})
            pq.write_table(table, src)
            for mode in ("gcm", "ctr"):
                for cmd in ("encrypt", "encrypt-split", "encrypt-signed"):
                    with self.subTest(mode=mode, command=cmd):
                        ring = keys(dst)
                        crypto(cmd, src, dst, ring, mode, "tester")
                        crypto("crypto-footer", dst, plain, ring, mode, "tester")
                        meta = exact(spec.FileMetaData, plain.read_bytes())
                        data = dst.read_bytes()
                        a, b = meta.row_groups[0].columns
                        if cmd == "encrypt-signed":
                            self.assertEqual(data[-4:], b"PAR1")
                            self.assertIsNone(a.crypto_metadata)
                            self.assertEqual(meta.footer_signing_key_metadata, b"kf")
                            algorithm = meta.encryption_algorithm
                        else:
                            self.assertEqual(data[-4:], b"PARE")
                            size = int.from_bytes(data[-8:-4], "little")
                            fc, _ = parse(spec.FileCryptoMetaData, data[-8-size:-8])
                            self.assertEqual(fc.key_metadata, b"kf")
                            algorithm = fc.encryption_algorithm
                            self.assertIsNotNone(a.crypto_metadata.ENCRYPTION_WITH_FOOTER_KEY)
                        params = algorithm.AES_GCM_V1 if mode == "gcm" else algorithm.AES_GCM_CTR_V1
                        self.assertEqual(len(params.aad_file_unique), 8)
                        external = cmd == "encrypt-split"
                        self.assertEqual(params.aad_prefix, None if external else b"tester")
                        self.assertEqual(params.supply_aad_prefix, external)
                        if cmd != "encrypt":
                            key = b.crypto_metadata.ENCRYPTION_WITH_COLUMN_KEY
                            self.assertEqual(key.path_in_schema, ["b"])
                            self.assertEqual(key.key_metadata, b"kc1")
                            self.assertGreater(len(b.encrypted_column_metadata), 32)
                        crypto("decrypt", dst, back, ring, mode, "tester")
                        self.assertTrue(pq.read_table(back).equals(table))
