import os
from io import BytesIO

import pytest
from cryptography.exceptions import InvalidTag

from .archive import BLOCK, decrypt, encrypt


def test_authenticated_archive_roundtrip_and_tamper():
    data = os.urandom(BLOCK + 17)
    key = os.urandom(32)
    sealed = BytesIO()
    encrypt(BytesIO(data), sealed, key)
    sealed.seek(0)
    restored = BytesIO()
    decrypt(sealed, restored, key)
    assert restored.getvalue() == data
    damaged = bytearray(sealed.getvalue())
    damaged[-1] ^= 1
    target = BytesIO()
    with pytest.raises(InvalidTag):
        decrypt(BytesIO(damaged), target, key)
    assert target.getvalue() == b""
