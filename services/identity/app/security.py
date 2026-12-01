import os
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import jwt

from app.config import Settings


def _candidate_key_paths(filename: str) -> list[Path]:
    paths = [Path("/run/secrets") / filename]
    here = Path(__file__).resolve()
    for parent in here.parents:
        paths.append(parent / "infra" / "secrets" / filename)
        paths.append(parent / "secrets" / filename)
    paths.append(Path.cwd() / "infra" / "secrets" / filename)
    return paths


def _load_key(settings: Settings, kind: str) -> str:
    if kind == "private":
        inline = settings.jwt_private_key or os.environ.get("QUANTIK_JWT_PRIVATE_KEY", "")
        explicit = settings.jwt_private_key_path
        filename = "jwt-private.pem"
    else:
        inline = settings.jwt_public_key or os.environ.get("QUANTIK_JWT_PUBLIC_KEY", "")
        explicit = settings.jwt_public_key_path
        filename = "jwt-public.pem"
    if inline:
        return inline
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.extend(_candidate_key_paths(filename))
    for path in candidates:
        if path.is_file():
            return path.read_text()
    raise RuntimeError(f"JWT {kind} key not found (looked in: {[str(p) for p in candidates]})")


@lru_cache(maxsize=4)
def _private_key(private_key_path: str, inline: str) -> str:
    settings = Settings(jwt_private_key_path=private_key_path, jwt_private_key=inline)
    return _load_key(settings, "private")


@lru_cache(maxsize=4)
def _public_key(public_key_path: str, inline: str) -> str:
    settings = Settings(jwt_public_key_path=public_key_path, jwt_public_key=inline)
    return _load_key(settings, "public")


def issue_access_token(settings: Settings, account_id: str, email: str | None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": account_id,
        "email": email,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(seconds=settings.access_token_ttl_seconds),
    }
    key = _private_key(settings.jwt_private_key_path, settings.jwt_private_key)
    return jwt.encode(payload, key, algorithm="RS256")


def verify_access_token(settings: Settings, token: str) -> dict:
    key = _public_key(settings.jwt_public_key_path, settings.jwt_public_key)
    return jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
    )
