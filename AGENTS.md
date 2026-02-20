
# AGENTS.md

Руководство для агентов кодирования, работающих в этом репозитории.

## MCP
Используйте MCP Context7
Используйте MCP supabase

## Сборка, линтинг и тестирование

Используйте менеджер пакетов uv для всех операций.

```bash
# Установка зависимостей
uv sync

# Запуск приложения
uv run python main.py

# Тестирование
uv run python -m pytest               # Запустить все тесты
uv run python -m pytest tests/test_file.py      # Один файл тестов
uv run python -m pytest tests/test_file.py::test_function  # Конкретный тест
uv run python -m pytest -v            # Подробный вывод
uv run python -m pytest -k "test_name"          # Запуск тестов по шаблону

# Проверка типов
uv run mypy --explicit-package-bases .                         # Проверить все файлы
uv run mypy --explicit-package-bases path/to/file.py          # Проверить один файл
uv run mypy --strict .                # Строгая проверка типов

# Линтинг и форматирование
uv run ruff check .                   # Проверить все файлы
uv run ruff check --fix .            # Автоисправление проблем линтинга
uv run ruff format .                 # Форматировать все файлы
uv run ruff check --select I          # Проверить только порядок импортов
```

## Обзор проекта

Консольная утилита и веб-интерфейс Python для загрузки файлов в Supabase Storage с системой авторизации и управления пользователями.

### Структура проекта

```
sup/
├── main.py                    # CLI точка входа
├── gradio_app.py              # Веб-интерфейс
├── supabase_storage/
│   ├── __init__.py           # Экспорт классов
│   ├── client.py             # Клиент Supabase
│   ├── uploader.py           # Загрузка файлов
│   ├── auth.py               # Управление пользователями
│   └── exceptions.py         # Исключения
├── tests/                    # Тесты
└── README.md                 # Документация
```

### Команды

```bash
# CLI загрузка
uv run python main.py upload <файл> <бакет>

# Проверка подключения
uv run python main.py test

# Веб-интерфейс
uv run python main.py web [--port 7860]
```

## Рекомендации по стилю кода

### Импорты
- Порядок: стандартная библиотека, сторонние, локальные
- Используйте `from x import y` для конкретных импортов
- Избегайте `from x import *`
- Группируйте импорты по типу с пустыми строками между группами

```python
import json
import os
from pathlib import Path
from typing import Optional, Final

from supabase import create_client, Client

from supabase_storage.uploader import FileUploader
```

### Форматирование
- ruff formatter (соответствует PEP 8)
- Максимальная длина строки: 100 символов
- Отступ 4 пробела
- f-strings для интерполяции
- Завершающие запятые в многострочных коллекциях
- Используйте аннотации типов последовательно

### Аннотации типов
- Используйте для всех параметров и возвращаемых значений
- Используйте `Path` из `pathlib` для путей к файлам
- Используйте `Final` для констант
- Используйте `Optional` для значений, которые могут быть None

```python
from typing import Optional, Final
from pathlib import Path

DEFAULT_TIMEOUT: Final[int] = 30
MAX_FILE_SIZE: Final[int] = 50 * 1024 * 1024  # 50MB

def upload_file(
    file_path: Path,
    bucket_name: str,
    timeout: Optional[int] = None,
) -> str:
    """Загрузить файл и вернуть публичный URL."""
    pass
```

### Соглашения об именовании
- Функции/переменные: `snake_case`
- Классы: `PascalCase`
- Константы: `UPPER_SNAKE_CASE`
- Приватные методы: `_leading_underscore`
- Используйте описательные имена, объясняющие назначение

### Обработка ошибок
- Используйте конкретные типы исключений
- Включайте описательные сообщения с контекстом
- Используйте менеджеры контекста для очистки
- Логируйте ошибки при необходимости
- Генерируйте кастомные исключения для специфических ошибок приложения

```python
def validate_file(file_path: Path) -> None:
    """Проверить, что файл существует и доступен для чтения."""
    if not file_path.exists():
        raise FileNotFoundError(f"Файл не найден: {file_path}")
    
    if not file_path.is_file():
        raise ValueError(f"Путь не является файлом: {file_path}")
    
    if file_path.stat().st_size == 0:
        raise ValueError(f"Файл пуст: {file_path}")

def safe_upload(file_path: Path, client: Client) -> str:
    """Безопасная загрузка файла с правильной обработкой ошибок."""
    try:
        validate_file(file_path)
        return upload_to_supabase(file_path, client)
    except FileNotFoundError as e:
        logger.error(f"Валидация файла не удалась: {e}")
        raise
    except Exception as e:
        logger.error(f"Загрузка не удалась для {file_path}: {e}")
        raise UploadError(f"Не удалось загрузить {file_path.name}") from e
```

### Документация
- Стиль docstrings Google для всех публичных функций/классов
- Включайте типы параметров и возвращаемых значений
- Документируйте исключения, которые могут быть сгенерированы
- Поддерживайте docstrings актуальными с изменениями кода
- Используйте `"""` для многострочных docstrings

```python
def upload_to_supabase(
    file_path: Path,
    bucket_name: str,
    storage_path: Optional[str] = None,
) -> str:
    """Загрузить файл в Supabase Storage и вернуть публичный URL.
    
    Args:
        file_path: Локальный путь к файлу для загрузки.
        bucket_name: Имя бакета Supabase storage.
        storage_path: Опциональный путь внутри бакета. Использует имя файла, если None.
    
    Returns:
        Публичный URL загруженного файла.
    
    Raises:
        FileNotFoundError: Если локальный файл не существует.
        ValueError: Если bucket_name пуст или файл слишком большой.
        SupabaseError: Если загрузка не удалась из-за проблем с Supabase.
    """
```

### Конфигурация окружения
- Храните секреты в файле `.env`
- Используйте `python-dotenv` для загрузки переменных окружения
- Никогда не коммитьте чувствительные данные в систему контроля версий
- Проверяйте необходимые переменные окружения при запуске

```python
from dotenv import load_dotenv
import os

load_dotenv()

def get_supabase_client() -> Client:
    """Создать и вернуть клиент Supabase из переменных окружения."""
    url = os.getenv("API_URL")
    key = os.getenv("SERVICE_ROLE_KEY")
    
    if not url or not key:
        raise ValueError("API_URL и SERVICE_ROLE_KEY должны быть установлены")
    
    return create_client(url, key)
```

## Практики разработки

- Пишите тесты до или вместе с кодом (подход TDD)
- Держите функции небольшими и сфокусированными на одной ответственности
- Используйте логирование вместо print для отладки
- Проверяйте входные данные заранее и быстро завершайте при ошибках
- Используйте объекты `Path` для файловых операций
- Правильно обрабатывайте очистку с помощью try/finally или менеджеров контекста

## Примечания
- Требуется Python 3.13+
- Используйте `pathlib.Path` для кроссплатформенных путей к файлам
- Требуется библиотека Supabase Python client
- Настройте переменные окружения перед запуском
