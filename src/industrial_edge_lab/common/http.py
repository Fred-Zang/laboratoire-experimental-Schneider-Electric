"""Transport HTTP du laboratoire : schémas explicites, sans redirection."""

from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    """Ne jamais transmettre les en-têtes ou les données vers une redirection."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Refuser les redirections afin de ne pas transférer la requête à une autre URL."""
        return None


def open_http(request: str | Request, timeout: float):
    """Refuser les protocoles locaux et les URL avec identifiants intégrés."""
    url = request if isinstance(request, str) else request.full_url
    target = urlsplit(url)
    if (
        target.scheme not in {"http", "https"}
        or not target.hostname
        or target.username is not None
        or target.password is not None
    ):
        raise ValueError("URL HTTP(S) du laboratoire invalide")
    return build_opener(NoRedirect()).open(request, timeout=timeout)
