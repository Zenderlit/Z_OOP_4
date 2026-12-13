"""Интеграционные тесты HTTP-API (лабораторные работы №2–4).

Проверяют полный контур: HTTP -> use case -> агрегат -> репозиторий -> PostgreSQL.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


# ----------------------------------------------------------------------
# Лабораторная работа №2 — базовый CRUD
# ----------------------------------------------------------------------


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_get_todo_list(client: TestClient) -> None:
    created = client.post("/todo-lists", json={"name": "Домашние дела"})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Домашние дела"
    assert body["items"] == []
    assert body["progress"] == 0.0
    assert body["done_count"] == 0
    assert body["total_count"] == 0

    fetched = client.get(f"/todo-lists/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_list_todo_lists_with_pagination(client: TestClient) -> None:
    for index in range(3):
        client.post("/todo-lists", json={"name": f"Список {index}"})

    page = client.get("/todo-lists", params={"limit": 2, "offset": 0})
    assert page.status_code == 200
    payload = page.json()
    assert payload["limit"] == 2
    assert len(payload["items"]) == 2

    second_page = client.get("/todo-lists", params={"limit": 2, "offset": 2})
    assert len(second_page.json()["items"]) == 1


def test_update_todo_list_name(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Старое"}).json()["id"]

    patched = client.patch(f"/todo-lists/{list_id}", json={"name": "Новое"})
    assert patched.status_code == 200
    assert patched.json()["name"] == "Новое"

    put = client.put(f"/todo-lists/{list_id}", json={"name": "Совсем новое"})
    assert put.status_code == 200
    assert put.json()["name"] == "Совсем новое"


def test_delete_todo_list(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Временный"}).json()["id"]

    deleted = client.delete(f"/todo-lists/{list_id}")
    assert deleted.status_code == 200

    assert client.get(f"/todo-lists/{list_id}").status_code == 404


def test_item_crud(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Работа"}).json()["id"]

    created = client.post(
        f"/todo-lists/{list_id}/items",
        json={"name": "Сделать отчёт", "text": "До пятницы"},
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["is_done"] is False

    fetched = client.get(f"/todo-lists/{list_id}/items/{item['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["text"] == "До пятницы"

    updated = client.patch(
        f"/todo-lists/{list_id}/items/{item['id']}",
        json={"text": "До четверга", "is_done": True},
    )
    assert updated.status_code == 200
    assert updated.json()["is_done"] is True
    assert updated.json()["text"] == "До четверга"

    items = client.get(f"/todo-lists/{list_id}/items")
    assert [entry["id"] for entry in items.json()] == [item["id"]]

    deleted = client.delete(f"/todo-lists/{list_id}/items/{item['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/todo-lists/{list_id}/items").json() == []


def test_create_list_with_items(client: TestClient) -> None:
    created = client.post(
        "/todo-lists",
        json={
            "name": "С дачей",
            "items": [
                {"name": "Раз", "text": "первый"},
                {"name": "Два", "is_done": True},
            ],
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["total_count"] == 2
    assert body["done_count"] == 1
    assert body["progress"] == 50.0


def test_complete_and_reopen_endpoints(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Список"}).json()["id"]
    item_id = client.post(
        f"/todo-lists/{list_id}/items", json={"name": "Задача"}
    ).json()["id"]

    completed = client.post(f"/todo-lists/{list_id}/items/{item_id}/complete")
    assert completed.status_code == 200
    assert completed.json()["is_done"] is True

    reopened = client.post(f"/todo-lists/{list_id}/items/{item_id}/reopen")
    assert reopened.status_code == 200
    assert reopened.json()["is_done"] is False


# ----------------------------------------------------------------------
# Лабораторная работа №3 — progress в ответе, счётчики в БД
# ----------------------------------------------------------------------


def test_progress_visible_in_response_only(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Прогресс"}).json()["id"]
    for name in ("a", "b", "c", "d"):
        client.post(f"/todo-lists/{list_id}/items", json={"name": name})

    body = client.get(f"/todo-lists/{list_id}").json()
    assert body["progress"] == 0.0
    assert body["done_count"] == 0
    assert body["total_count"] == 4

    item_ids = [item["id"] for item in body["items"]]
    client.post(f"/todo-lists/{list_id}/items/{item_ids[0]}/complete")

    body = client.get(f"/todo-lists/{list_id}").json()
    assert body["done_count"] == 1
    assert body["progress"] == 25.0


def test_progress_after_item_deletion(client: TestClient) -> None:
    created = client.post(
        "/todo-lists",
        json={
            "name": "Удаление",
            "items": [
                {"name": "a", "is_done": True},
                {"name": "b", "is_done": True},
                {"name": "c"},
            ],
        },
    ).json()
    list_id = created["id"]
    assert created["progress"] == pytest.approx(66.67)

    last_item_id = created["items"][2]["id"]
    client.delete(f"/todo-lists/{list_id}/items/{last_item_id}")

    body = client.get(f"/todo-lists/{list_id}").json()
    assert body["total_count"] == 2
    assert body["done_count"] == 2
    assert body["progress"] == 100.0


def test_counters_persisted_in_database(client: TestClient) -> None:
    """В БД лежат два числа, а не процент (проверяем напрямую SQL)."""
    import asyncio

    import asyncpg

    from app.config import get_settings

    created = client.post(
        "/todo-lists",
        json={
            "name": "Счётчики",
            "items": [{"name": "a", "is_done": True}, {"name": "b"}],
        },
    ).json()
    list_id = created["id"]

    async def fetch_row() -> tuple[int, int]:
        settings = get_settings()
        conn = await asyncpg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            user=settings.postgres_user,
            password=settings.postgres_password,
            database=settings.postgres_db,
        )
        try:
            return await conn.fetchrow(
                "select done_count, total_count from todo_lists where id = $1", list_id
            )
        finally:
            await conn.close()

    done_count, total_count = asyncio.run(fetch_row())
    assert (done_count, total_count) == (1, 2)


# ----------------------------------------------------------------------
# Ошибки и валидация
# ----------------------------------------------------------------------


def test_not_found_returns_404(client: TestClient) -> None:
    assert client.get("/todo-lists/999999").status_code == 404
    assert client.get("/todo-lists/999999/items").status_code == 404
    assert client.delete("/todo-lists/999999").status_code == 404


def test_missing_item_returns_404(client: TestClient) -> None:
    list_id = client.post("/todo-lists", json={"name": "Список"}).json()["id"]
    response = client.delete(f"/todo-lists/{list_id}/items/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_empty_name_returns_422(client: TestClient) -> None:
    assert client.post("/todo-lists", json={"name": "   "}).status_code == 422


def test_extra_field_rejected(client: TestClient) -> None:
    response = client.post("/todo-lists", json={"name": "x", "unexpected": 1})
    assert response.status_code == 422
