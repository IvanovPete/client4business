# approval-service

Сервис согласования контента (approval-service).

## Локальный запуск

```bash
# Установка зависимостей
pip install -r requirements.txt

# Запуск сервера
uvicorn app.main:app --reload --port 8000
```

Сервис будет доступен на http://localhost:8000

Swagger UI: http://localhost:8000/docs

## Docker

```bash
docker-compose up --build
```

## Тесты

```bash
pytest -v
```

## API

| Метод | Путь | Описание |
|--------|------|----------|
| GET | `/health` | Проверка здоровья |
| GET | `/ready` | Готовность |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | Создать заявку |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | Список заявок |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` | Получить заявку |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve` | Согласовать |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject` | Отклонить |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel` | Отменить |

### Пример создания заявки

```json
POST /api/v1/workspaces/ws_1/approval-requests
{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"]
}
```

### Примеры решений

```json
// Approve
POST /api/v1/workspaces/ws_1/approval-requests/{id}/approve
{ "comment": "Approved" }

// Reject
POST /api/v1/workspaces/ws_1/approval-requests/{id}/reject
{ "reason": "Brand tone is wrong" }

// Cancel
POST /api/v1/workspaces/ws_1/approval-requests/{id}/cancel
{ "reason": "Draft was removed" }
```

## Аутентификация

Для локального запуска auth отключена. При необходимости включить — установить `AUTH_ENABLED=true` в `.env`.

Формат заголовка `X-Auth-Info`:

```json
{
    "user_id": "usr_1",
    "workspace_id": "ws_1",
    "actions": ["approval:create", "approval:read", "approval:decide", "approval:cancel"]
}
```

### Действия (actions)

| Действие | Когда нужно |
|----------|------------|
| `approval:read` | чтение заявок |
| `approval:create` | создание заявки |
| `approval:decide` | approve / reject |
| `approval:cancel` | cancel |

