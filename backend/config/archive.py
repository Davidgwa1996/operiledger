"""Authenticated, streaming encryption for PostgreSQL custom-format archives."""
import os
import struct
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b"OPERILEDGER-BACKUP\x01"
BLOCK = 1024 * 1024


def encrypt(source, destination, key):
    nonce = os.urandom(12)
    header = MAGIC + nonce
    worker = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    worker.authenticate_additional_data(header)
    destination.write(header)
    while block := source.read(BLOCK):
        encoded = worker.update(block)
        destination.write(struct.pack(">I", len(encoded)))
        destination.write(encoded)
    destination.write(worker.finalize())
    destination.write(struct.pack(">I", 0))
    destination.write(worker.tag)


def read_exact(source, length):
    result = source.read(length)
    if len(result) != length:
        raise ValueError("Incomplete archive")
    return result


def decrypt(source, destination, key):
    header = read_exact(source, len(MAGIC) + 12)
    if not header.startswith(MAGIC):
        raise ValueError("Unrecognised archive")
    worker = Cipher(algorithms.AES(key), modes.GCM(header[-12:])).decryptor()
    worker.authenticate_additional_data(header)
    # Never send unverified plaintext to pg_restore. TemporaryFile is private.
    with tempfile.TemporaryFile() as private:
        while size := struct.unpack(">I", read_exact(source, 4))[0]:
            if size > BLOCK:
                raise ValueError("Invalid archive chunk")
            private.write(worker.update(read_exact(source, size)))
        private.write(worker.finalize_with_tag(read_exact(source, 16)))
        if source.read(1):
            raise ValueError("Unexpected trailing data")
        private.seek(0)
        while block := private.read(BLOCK):
            destination.write(block)


if __name__ == "__main__":
    mode, key_path = sys.argv[1:]
    key = Path(key_path).read_bytes()
    if len(key) != 32 or mode not in ("encrypt", "decrypt"):
        raise SystemExit("Supply encrypt/decrypt and a 32-byte backup key file")
    {"encrypt": encrypt, "decrypt": decrypt}[mode](sys.stdin.buffer, sys.stdout.buffer, key)
