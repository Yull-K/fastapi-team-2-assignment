import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from wapang.app.users.models import User
from wapang.database import connection


def test_user_ids_are_distinct_uuid7(db_session):
    users = [User(email=f"user{i}@example.com", hashed_password="test-hash") for i in range(2)]
    db_session.add_all(users)
    db_session.flush()
    assert users[0].id != users[1].id
    assert all(UUID(user.id).version == 7 for user in users)


@pytest.mark.parametrize("body", [
    {"email": "invalid", "password": "password123"},
    {"email": "user@example.com", "password": 123},
    {"email": None, "password": "password123"},
])
def test_invalid_input_uses_assignment_error(client, body):
    response = client.post("/api/users", json=body)
    assert response.status_code == 400
    assert response.json() == {"error_code": "ERR_003", "error_msg": "INVALID FIELD FORMAT"}


def test_invalid_json_uses_assignment_error(client):
    response = client.post("/api/users", content="{", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.json() == {"error_code": "ERR_003", "error_msg": "INVALID FIELD FORMAT"}


def test_db_requests_reuse_factory_and_manage_transactions(monkeypatch):
    successful, failed = AsyncMock(), AsyncMock()
    factory = Mock(side_effect=[successful, failed])
    monkeypatch.setattr(connection.database_manager, "session_factory", factory)
    create_engine = Mock(side_effect=AssertionError("Request must reuse the existing engine"))
    monkeypatch.setattr(connection, "create_async_engine", create_engine)

    async def scenario():
        # 정상 요청: commit 후 close
        first = connection.get_db_session()
        assert await anext(first) is successful
        with pytest.raises(StopAsyncIteration):
            await anext(first)
        successful.commit.assert_awaited_once()
        successful.rollback.assert_not_awaited()
        successful.close.assert_awaited_once()

        # 실패 요청: rollback 후 close
        second = connection.get_db_session()
        assert await anext(second) is failed
        with pytest.raises(ValueError):
            await second.athrow(ValueError("request failed"))
        failed.rollback.assert_awaited_once()
        failed.commit.assert_not_awaited()
        failed.close.assert_awaited_once()

    asyncio.run(scenario())
    assert factory.call_count == 2
    create_engine.assert_not_called()
