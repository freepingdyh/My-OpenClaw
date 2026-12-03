"""Public media URLs shared by the Xiaoxia web and Discord runtimes."""
import os
import re
from urllib.parse import urlsplit

_LEGACY_BASE = "https://xiaoxia0320.zeabur.app"
_LEGACY_GALLERY = _LEGACY_BASE + "/gallery/"
_RAILWAY_MARKERS = ("RAILWAY_PROJECT_ID", "RAILWAY_ENVIRONMENT_ID", "RAILWAY_SERVICE_ID", "RAILWAY_PUBLIC_DOMAIN")
_HTML_MEDIA_ATTR = re.compile(r"(?<![\w:-])((?:src|href)\s*=\s*['\"])" + re.escape(_LEGACY_GALLERY), re.IGNORECASE)


def public_base_url():
    raw = os.environ.get("XIAOXIA_PUBLIC_BASE_URL", "").strip()
    if not raw:
        if any(os.environ.get(name) for name in _RAILWAY_MARKERS):
            raise RuntimeError("XIAOXIA_PUBLIC_BASE_URL is required on Railway")
        return _LEGACY_BASE
    try:
        parsed = urlsplit(raw)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment or any(c.isspace() for c in raw)
                or any(c in raw for c in "\\?#")):
            raise ValueError
        _ = parsed.port
    except ValueError:
        raise RuntimeError("XIAOXIA_PUBLIC_BASE_URL must be an absolute HTTPS origin without a path") from None
    return "https://" + parsed.netloc


def public_domain():
    return urlsplit(public_base_url()).netloc


def gallery_url(filename):
    return f"{public_base_url()}/gallery/{filename}"


def normalize_gallery_urls(value):
    """Translate only the old local gallery origin in JSON values and HTML media attributes."""
    if isinstance(value, str):
        if value.startswith(_LEGACY_GALLERY):
            return public_base_url() + value[len(_LEGACY_BASE):]
        if _HTML_MEDIA_ATTR.search(value):
            return _HTML_MEDIA_ATTR.sub(lambda m: m.group(1) + public_base_url() + "/gallery/", value)
        return value
    if isinstance(value, list):
        return [normalize_gallery_urls(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_gallery_urls(item) for key, item in value.items()}
    return value
