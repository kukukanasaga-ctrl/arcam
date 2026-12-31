"""Verify Supabase Auth session JWTs."""

from functools import lru_cache
import logging
import os

log = logging.getLogger("recruit.auth")


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _issuer() -> str:
    url = _env("SUPABASE_URL").rstrip("/")
    return f"{url}/auth/v1" if url else ""


def is_configured() -> bool:
    return bool(_env("SUPABASE_URL"))


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str):
    import jwt

    return jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=300, timeout=10)


def verify_token(token: str) -> dict | None:
    """Return JWT claims when the token is a valid Supabase Auth access token."""
    issuer = _issuer()
    if not token or not issuer:
        return None
    try:
        import jwt

        header = jwt.get_unverified_header(token)
        alg = str(header.get("alg") or "")
        if not alg:
            return None
        if alg == "HS256":
            secret = _env("SUPABASE_JWT_SECRET")
            if not secret:
                log.info("Supabase Auth HS256 token rejected: SUPABASE_JWT_SECRET is missing")
                return None
            key = secret
        else:
            jwks_url = _env("SUPABASE_JWKS_URL") or f"{issuer}/.well-known/jwks.json"
            key = _jwks_client(jwks_url).get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=[alg],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat"]},
        )
    except Exception as exc:
        log.info("Supabase Auth token rejected: %s", exc)
        return None
    allowed = [e.strip().lower() for e in _env("ADMIN_AUTH_EMAILS").split(",") if e.strip()]
    email = str(claims.get("email", "") or "").strip().lower()
    if allowed and email not in allowed:
        log.warning("Supabase Auth user %s is not in ADMIN_AUTH_EMAILS", email or "<none>")
        return None
    return claims
