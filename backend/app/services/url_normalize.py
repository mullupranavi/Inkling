"""URL normalisation: the first (cheap, exact) layer of deduplication.

Two links that point at the same article should normalise to the same string:
    https://www.Example.com/post/?utm_source=x#top  ->  example.com/post
"""
from urllib.parse import parse_qsl, urlencode, urlsplit

# Query params that only track the click and never change the page.
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id",
    "ref", "ref_src", "ref_url", "fbclid", "gclid", "mc_cid", "mc_eid", "igshid",
    "source", "si", "s", "share", "cmpid", "rss",
}

# Hosts that are aliases of each other.
HOST_ALIASES = {
    "m.youtube.com": "youtube.com",
    "youtu.be": "youtube.com",
    "old.reddit.com": "reddit.com",
    "new.reddit.com": "reddit.com",
    "mobile.twitter.com": "x.com",
    "twitter.com": "x.com",
}


def normalize_url(url: str) -> str:
    """Return a canonical, scheme-less form of `url` for duplicate detection."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    for prefix in ("www.", "amp."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    host = HOST_ALIASES.get(host, host)

    path = parts.path or "/"
    for suffix in ("/amp", "/index.html", "/index.htm"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
    path = path.rstrip("/") or ""

    query_pairs = [
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    # youtu.be/<id> -> youtube.com/watch?v=<id>
    if (parts.hostname or "").lower() == "youtu.be" and path:
        query_pairs.append(("v", path.lstrip("/")))
        path = "/watch"

    query = urlencode(sorted(query_pairs))
    port = f":{parts.port}" if parts.port and parts.port not in (80, 443) else ""
    return f"{host}{port}{path}" + (f"?{query}" if query else "")
