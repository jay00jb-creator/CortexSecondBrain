import uuid

import jwt
import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong password", hashed)


def test_token_roundtrip():
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id)
    assert expires_in > 0
    assert decode_access_token(token) == user_id


def test_tampered_token_rejected():
    token, _ = create_access_token(uuid.uuid4())
    tampered = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(tampered)


def test_wrong_secret_rejected():
    forged = jwt.encode({"sub": str(uuid.uuid4()), "iss": "cortex"}, "other-secret", algorithm="HS256")
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(forged)
