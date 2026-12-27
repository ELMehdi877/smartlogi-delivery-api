from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_hash_password_generates_distinct_salted_argon2_hashes() -> None:
    first = hash_password("MotDePasseRobuste123!")
    second = hash_password("MotDePasseRobuste123!")

    assert first != "MotDePasseRobuste123!"
    assert first.startswith("$argon2")
    assert first != second
    assert verify_password("MotDePasseRobuste123!", first) is True
    assert verify_password("MotDePasseRobuste123!", second) is True


def test_verify_password_rejects_wrong_password_and_corrupted_hash() -> None:
    hashed = hash_password("  EspacesConservés!99  ")

    assert verify_password("  EspacesConservés!99  ", hashed) is True
    assert verify_password("EspacesConservés!99", hashed) is False
    assert verify_password("MauvaisMotDePasse", hashed) is False
    assert verify_password("MotDePasse", "not-a-valid-argon2-hash") is False


def test_create_and_decode_valid_access_token() -> None:
    token = create_access_token(subject=17, role="LIVREUR")
    payload = decode_access_token(token)

    assert payload["sub"] == "17"
    assert payload["role"] == "LIVREUR"
    assert "iat" in payload
    assert "exp" in payload
    assert payload["exp"] > payload["iat"]


def test_decode_expired_access_token_raises_401() -> None:
    expired_token = create_access_token(
        subject=5,
        role="CLIENT_EXPEDITEUR",
        expires_delta=timedelta(seconds=-15),
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(expired_token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "UNAUTHORIZED"
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}
    assert "expiré" in exc_info.value.message.lower()


def test_decode_tampered_signature_or_wrong_secret_raises_401() -> None:
    valid_token = create_access_token(subject=1, role="GESTIONNAIRE")
    header_b64, payload_b64, sig_b64 = valid_token.split(".")
    flipped = "A" if sig_b64[-1] != "A" else "B"
    tampered_token = f"{header_b64}.{payload_b64}.{sig_b64[:-1]}{flipped}"

    with pytest.raises(UnauthorizedError) as exc_tampered:
        decode_access_token(tampered_token)
    assert exc_tampered.value.status_code == 401

    wrong_key_token = jwt.encode(
        {
            "sub": "1",
            "role": "GESTIONNAIRE",
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        },
        "another_secret_key_with_at_least_32_characters_len",
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(UnauthorizedError) as exc_wrong_key:
        decode_access_token(wrong_key_token)
    assert exc_wrong_key.value.status_code == 401


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"role": "GESTIONNAIRE"},
        {"sub": "12"},
        {"sub": "not-an-int", "role": "GESTIONNAIRE"},
        {"sub": "12", "role": ""},
    ],
)
def test_decode_token_with_missing_or_invalid_claims_raises_401(
    bad_payload: dict[str, object],
) -> None:
    payload = {
        **bad_payload,
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    forged = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(forged)
    assert exc_info.value.status_code == 401
