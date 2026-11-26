"""Contrats de sécurité du transport HTTP sans accès réseau."""

from urllib.request import Request

import pytest

from industrial_edge_lab.common.http import NoRedirect, open_http


@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "ftp://localhost/file", "http://user:pass@localhost", "http:///missing"],
)
def test_reject_unsafe_url(url):
    with pytest.raises(ValueError):
        open_http(url, timeout=1)


def test_no_redirect():
    request = Request("http://localhost:8000")
    assert NoRedirect().redirect_request(request, None, 302, "Found", {}, "http://other") is None
