from census.auth import credentials_match
from census.settings import settings


def test_login_accepts_the_configured_pair(monkeypatch):
    monkeypatch.setattr(settings, "app_username", "demo")
    monkeypatch.setattr(settings, "app_password", "census")
    assert credentials_match("demo", "census")
    assert not credentials_match("demo", "wrong")
    assert not credentials_match("other", "census")


def test_login_fails_when_credentials_are_unset(monkeypatch):
    monkeypatch.setattr(settings, "app_username", "")
    monkeypatch.setattr(settings, "app_password", "")
    assert not credentials_match("demo", "census")
