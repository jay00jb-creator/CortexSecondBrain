import pytest

from app.modules.ingestion.url_fetch import UrlFetchError, validate_public_http_url


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/file",
        "file:///etc/passwd",
        "http://localhost/admin",
        "http://127.0.0.1:8080/",
        "http://[::1]/",
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata endpoint
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
    ],
)
def test_dangerous_urls_blocked(url):
    with pytest.raises(UrlFetchError):
        validate_public_http_url(url)
