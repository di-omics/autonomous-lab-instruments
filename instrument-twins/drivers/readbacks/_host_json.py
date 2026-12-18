"""Small JSON metadata replies from an already authenticated synchronous HTTPX session."""

import json
import re
from urllib.parse import urlencode, urlsplit

from core import ProtocolError, TransportTimeout
from .tempo_identity import _invalid, _unique

_LIMIT = 65536


def _root(client, root):
    if type(root) is not str or not root.isascii() or not root.isprintable() or len(root) > 512:
        return False
    url = urlsplit(root)
    return (root == str(client.base_url) == "https://" + url.netloc + url.path
            and url.hostname and re.fullmatch(r"[a-zA-Z0-9.-]+(?::[0-9]{1,5})?", url.netloc)
            and re.fullmatch(r"/(?:[a-zA-Z0-9_-][a-zA-Z0-9._-]*/)*", url.path))


def _body(response):
    encoding = response.headers.get("content-encoding", "identity")
    if (response.status_code != 200 or encoding.lower() != "identity"
            or response.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json"):
        raise ValueError
    size = response.headers.get("content-length")
    if size is not None and (not re.fullmatch(r"[0-9]{1,5}", size) or int(size) > _LIMIT):
        raise ValueError
    data = bytearray()
    for chunk in response.iter_bytes(chunk_size=8192):
        if len(data) + len(chunk) > _LIMIT:
            raise ValueError
        data.extend(chunk)
    if size is not None and int(size) != len(data):
        raise ValueError
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)


def _read(client, root, endpoint, params, *, pins, reply_type):
    """The binding owns the relative endpoint, query keys and required header names."""
    try:
        valid = _root(client, root) and all(client.headers.get(k) == v for k, v in pins.items())
    except Exception:
        valid = False
    if not valid:
        raise ValueError("confirm the client HTTPS base URL and pinned API headers")

    target = root + endpoint + ("?" + urlencode(params) if params else "")

    def matches(req):
        return (req.method == "GET" and str(req.url) == target and req.content == b""
                and all(req.headers.get(k) == v for k, v in pins.items())
                and req.headers.get("accept-encoding") == "identity")

    try:
        request = client.build_request("GET", endpoint, params=params, timeout=5.0,
                                       headers={"accept": "application/json", "accept-encoding": "identity"})
        if not matches(request):
            raise ValueError
        # Only pre-authenticated headers. Disable per-request login and redirect flows.
        response = client.send(request, auth=None, stream=True, follow_redirects=False)
        try:
            if (not matches(response.request) or str(response.url) != target or response.history
                    or response.headers.get("age", "0") != "0"
                    or any(response.headers.get(k, v) != v for k, v in pins.items())):
                raise ValueError
            doc = _body(response)
        finally:
            response.close()
        if (not _root(client, root) or not matches(request) or type(doc) is not reply_type
                or any(client.headers.get(k) != v for k, v in pins.items())):
            raise ValueError
        return doc
    except Exception as exc:
        if isinstance(exc, (TransportTimeout, TimeoutError)) or any(
                c.__module__ == "httpx" and c.__name__ == "TimeoutException" for c in type(exc).__mro__):
            raise TransportTimeout("metadata query timed out") from None
        raise ProtocolError("invalid or unavailable host metadata") from None


def read_object(client, root, endpoint, params, *, pins):
    return _read(client, root, endpoint, params, pins=pins, reply_type=dict)


def read_status_word(client, root, endpoint):
    """A JSON string, never a status-like property extracted from an error object."""
    return _read(client, root, endpoint, {}, pins={}, reply_type=str)


def read_array(client, root, endpoint):
    """One bounded JSON list. Reject other envelope shapes, including an error object."""
    return _read(client, root, endpoint, {}, pins={}, reply_type=list)
