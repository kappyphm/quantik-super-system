import os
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


def _load_public_key(settings: Settings) -> str:
    inline = settings.jwt_public_key or os.environ.get("QUANTIK_JWT_PUBLIC_KEY", "")
    if inline:
        return inline
    candidates = []
    if settings.jwt_public_key_path:
        candidates.append(Path(settings.jwt_public_key_path))
    candidates.extend(_candidate_key_paths("jwt-public.pem"))
    for path in candidates:
        if path.is_file():
            return path.read_text()
    raise RuntimeError(f"JWT public key not found (looked in: {[str(p) for p in candidates]})")


@lru_cache(maxsize=4)
def _public_key(public_key_path: str, inline: str) -> str:
    settings = Settings(jwt_public_key_path=public_key_path, jwt_public_key=inline)
    return _load_public_key(settings)


def verify_access_token(settings: Settings, token: str) -> dict:
    key = _public_key(settings.jwt_public_key_path, settings.jwt_public_key)
    return jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
    )


ANONYMOUS = "anonymous"


def account_from_authorization(settings: Settings, authorization: str) -> str:
    """Account id from a verified access token; ANONYMOUS without a token.

    The account is never taken from a client-supplied header: callers that send a
    bearer token must present a valid one, and its `sub` claim is the account.
    """
    if not authorization:
        return ANONYMOUS
    if not authorization.startswith("Bearer "):
        raise jwt.InvalidTokenError("unsupported authorization scheme")
    claims = verify_access_token(settings, authorization.removeprefix("Bearer ").strip())
    account_id = claims.get("sub")
    if not account_id:
        raise jwt.InvalidTokenError("token has no subject")
    return str(account_id)
