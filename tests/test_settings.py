from monitor.settings import Settings


def test_settings_work_without_gee_credentials():
    s = Settings(_env_file=None)
    assert s.gee_service_account == ""
    assert s.gee_key_path == ""
    assert "http://localhost:3000" in s.cors_origins


def test_cors_origins_parses_comma_separated_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000,https://demo.example.com")
    s = Settings(_env_file=None)
    assert s.cors_origins == ["http://localhost:3000", "https://demo.example.com"]
