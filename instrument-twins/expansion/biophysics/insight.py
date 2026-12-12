"""Read-only Biacore Insight Get Run Data transport (Cytiva guide 29751155 AA)."""

import http.client
import json
from urllib.parse import urlsplit


def read_run_response(server_url, encoded_token, request_dto, *, timeout=30):
    """Return the server's parsed GetRunDataResponse, including in-band errors.

    server_url is the licensed site's HTTPS API base URL. encoded_token is the
    base64-encoded token for the documented Basic header. The caller builds the
    request DTO and checks the response DTO using its installed package version.
    """
    server = urlsplit(server_url)
    if (server.scheme != "https" or not server.hostname or server.username is not None
            or server.password is not None or server.query or server.fragment):
        raise ValueError("Supply an HTTPS API base URL with an optional path only")
    if not isinstance(request_dto, dict) or not request_dto:
        raise ValueError("Supply a nonempty GetRunDataRequest JSON object")
    if not isinstance(encoded_token, str) or not encoded_token or any(c.isspace() for c in encoded_token):
        raise ValueError("Supply the encoded API token for the Basic header")
    path = server.path.rstrip("/") + "/v1/Results/Run"
    payload = json.dumps(request_dto, allow_nan=False).encode("utf-8")
    connection = http.client.HTTPSConnection(server.hostname, port=server.port, timeout=timeout)
    try:
        connection.request("POST", path, body=payload, headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Basic " + encoded_token,
        })
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Biacore Insight Get Run Data returned HTTP {response.status}")
        result = json.loads(response.read())
        if not isinstance(result, dict):
            raise ValueError("Expected a GetRunDataResponse JSON object")
        return result
    finally:
        connection.close()
