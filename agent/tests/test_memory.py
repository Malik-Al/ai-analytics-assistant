import pytest

from olist_agent.config import Settings
from olist_agent.memory import memory_conninfo


def test_conninfo_uses_owner_role_and_memory_schema():
    settings = Settings(postgres_db="dwh", postgres_user="analytics", postgres_password="secret")

    conninfo = memory_conninfo(settings)

    assert "dbname=dwh" in conninfo
    assert "user=analytics" in conninfo
    assert "search_path=agent" in conninfo


def test_conninfo_fails_fast_without_credentials(monkeypatch):
    for name in ["POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]:
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(ValueError, match="POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD"):
        memory_conninfo(Settings())
