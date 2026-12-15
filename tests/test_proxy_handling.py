from modules.data_collection import configured_proxy, yahoo_http_session


def test_proxy_diagnostic_identifies_endpoint_without_exposing_credentials(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://user:secret@example.invalid:4567")

    diagnostic = configured_proxy()

    assert diagnostic["configured"] is True
    assert diagnostic["endpoint"] == "example.invalid:4567"
    assert "secret" not in repr(diagnostic)


def test_refused_local_proxy_uses_scoped_direct_retry(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")

    session, diagnostic = yahoo_http_session()

    assert diagnostic["endpoint"] == "127.0.0.1:9"
    assert diagnostic["status"] in {"refused", "reachable", "timeout", "unreachable"}
    if diagnostic["status"] == "refused":
        assert session.trust_env is False
