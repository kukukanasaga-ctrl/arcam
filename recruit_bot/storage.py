"""Supabase Storage helpers for archived exports."""

from datetime import datetime
import logging
import os

import httpx

from recruit_bot.config import TZ

log = logging.getLogger("recruit.storage")

DEFAULT_BUCKET = "uploads"
EXPORT_PREFIX = "exports/"

STATUS_NAMES = {
    400: "Bad request",
    401: "Unauthorized. Check SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SECRET_KEY).",
    403: "Forbidden. Check the storage bucket policies and service key.",
    404: "Not found",
    413: "Too large",
    500: "Storage server error",
}


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _base_url() -> str:
    return _env("SUPABASE_URL").rstrip("/")


def _service_key() -> str:
    return _env("SUPABASE_SERVICE_ROLE_KEY") or _env("SUPABASE_SECRET_KEY")


def _headers() -> dict:
    key = _service_key()
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def is_configured() -> bool:
    """True when the Supabase URL and service role key are present."""
    return bool(_base_url() and _service_key())


def bucket_name() -> str:
    return _env("SUPABASE_STORAGE_BUCKET") or DEFAULT_BUCKET


def _error_detail(resp: httpx.Response) -> str:
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            msg = payload.get("message") or payload.get("error") or payload.get("statusCode")
            if msg:
                return str(msg)[:200]
    except Exception:
        pass
    return STATUS_NAMES.get(resp.status_code, f"HTTP {resp.status_code}")


def _quote_path(path: str) -> str:
    from urllib.parse import quote

    return "/".join(quote(part, safe="") for part in path.strip("/").split("/"))


def _is_missing_bucket(resp: httpx.Response) -> bool:
    """True when Storage reports the bucket does not exist.

    Storage can return HTTP 400 with an inner statusCode 404 and code NoSuchBucket.
    """
    if resp.status_code == 404:
        return True
    text = resp.text.lower()
    return "nosuchbucket" in text or "bucket not found" in text


def _ensure_bucket(client: httpx.Client) -> None:
    """Create the private bucket when it does not exist yet."""
    bucket = bucket_name()
    resp = client.get(f"{_base_url()}/storage/v1/bucket/{bucket}", headers=_headers())
    if resp.status_code == 200:
        return
    resp = client.post(
        f"{_base_url()}/storage/v1/bucket",
        headers={**_headers(), "Content-Type": "application/json"},
        json={"id": bucket, "name": bucket, "public": False, "file_size_limit": None, "allowed_mime_types": None},
    )
    if resp.status_code not in (200, 201) and "already exists" not in resp.text.lower():
        raise RuntimeError(f"Cannot create bucket {bucket}: {_error_detail(resp)}")
    log.info("created Supabase Storage bucket %s", bucket)


def archive_export_csv(data: bytes, filename: str | None = None) -> str | None:
    """Upload an applications CSV copy to the bucket. Returns the object key."""
    if not is_configured():
        return None
    stamp = datetime.now(TZ).strftime("%Y%m%d-%H%M%S-%f")
    name = filename or f"applications-{stamp}.csv"
    key = f"{EXPORT_PREFIX}{name}"
    bucket = bucket_name()
    url = f"{_base_url()}/storage/v1/object/{bucket}/{_quote_path(key)}"
    headers = {**_headers(), "Content-Type": "text/csv; charset=utf-8"}
    with httpx.Client(timeout=30) as client:
        resp = client.post(url, headers=headers, content=data)
        if _is_missing_bucket(resp):
            _ensure_bucket(client)
            resp = client.post(url, headers=headers, content=data)
    if resp.status_code >= 400:
        raise RuntimeError(f"Upload failed: {_error_detail(resp)}")
    log.info("archived export to object storage: %s", key)
    return key


def list_exports(limit: int = 20) -> list[dict]:
    """List archived export objects with short-lived signed URLs."""
    if not is_configured():
        return []
    bucket = bucket_name()
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            f"{_base_url()}/storage/v1/object/list/{bucket}",
            headers={**_headers(), "Content-Type": "application/json"},
            json={
                "prefix": EXPORT_PREFIX.rstrip("/"),
                "limit": limit,
                "offset": 0,
                "sortBy": {"column": "created_at", "order": "desc"},
            },
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"List failed: {_error_detail(resp)}")
        items = []
        for obj in resp.json() or []:
            name = obj.get("name") or ""
            if not name or name.endswith(".emptyFolderPlaceholder"):
                continue
            key = f"{EXPORT_PREFIX}{name}"
            meta = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
            signed = client.post(
                f"{_base_url()}/storage/v1/object/sign/{bucket}/{_quote_path(key)}",
                headers={**_headers(), "Content-Type": "application/json"},
                json={"expiresIn": 3600},
            )
            url = ""
            if signed.status_code < 400:
                signed_path = (signed.json() or {}).get("signedURL", "")
                if signed_path:
                    url = f"{_base_url()}/storage/v1{signed_path}"
            items.append(
                {
                    "key": key,
                    "size": meta.get("size", 0),
                    "last_modified": obj.get("updated_at") or obj.get("created_at") or "",
                    "url": url,
                }
            )
    return items


def get_bytes(key: str) -> bytes:
    """Download one object's bytes."""
    bucket = bucket_name()
    resp = httpx.get(
        f"{_base_url()}/storage/v1/object/{bucket}/{_quote_path(key)}",
        headers=_headers(),
        timeout=30,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Download failed: {_error_detail(resp)}")
    return resp.content


def status() -> dict:
    """Return a small health summary for the status endpoint."""
    if not is_configured():
        return {"configured": False, "ok": False, "detail": "Supabase Storage env vars are missing"}
    bucket = bucket_name()
    try:
        with httpx.Client(timeout=10) as client:
            resp = client.get(f"{_base_url()}/storage/v1/bucket/{bucket}", headers=_headers())
            if _is_missing_bucket(resp):
                # Try to create the bucket so the dashboard export archive works.
                _ensure_bucket(client)
                return {"configured": True, "ok": True, "bucket": bucket, "detail": "Bucket created"}
        if resp.status_code >= 400:
            return {"configured": True, "ok": False, "bucket": bucket, "detail": _error_detail(resp)}
        return {"configured": True, "ok": True, "bucket": bucket}
    except Exception as exc:  # pragma: no cover - depends on network
        log.warning("object storage check failed: %s", exc)
        return {"configured": True, "ok": False, "bucket": bucket, "detail": str(exc)[:200]}
