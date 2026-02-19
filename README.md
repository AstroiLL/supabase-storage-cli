# Supabase Storage CLI

Консольная утилита Python для загрузки файлов в Supabase Storage и получения URL.

## Установка

1. Клонируйте репозиторий
2. Установите зависимости с помощью uv:
   ```bash
   uv sync
   ```

## Конфигурация

1. Скопируйте пример файла окружения:
   ```bash
   cp .env.example .env
   ```

2. Отредактируйте `.env` с вашими учётными данными Supabase:
   ```env
   API_URL=http://10.10.10.50:54321
   SERVICE_ROLE_KEY=your-supabase-service-key
   ```

   Или вы можете предоставить учётные данные через опции командной строки.

## Использование

### Загрузить файл
```bash
# Базовая загрузка
uv run python main.py upload /path/to/file.jpg my-bucket

# Загрузка с настраиваемым путём хранения
uv run python main.py upload document.pdf my-bucket --storage-path docs/report.pdf

# Проверить подключение перед загрузкой
uv run python main.py upload image.png photos --test-connection

# Подробный вывод
uv run python main.py upload video.mp4 media --verbose
```

### Проверить подключение
```bash
# Тест с использованием переменных окружения
uv run python main.py test

# Тест с явными учётными данными
uv run python main.py test --supabase-url=http://10.10.10.50:54321 --supabase-key=your-key
```

### Опции команд

#### Команда загрузки
- `--storage-path <путь>`: Путь внутри бакета (использует имя файла если не указан)
- `--supabase-url <url>`: URL проекта Supabase (переопределяет переменную API_URL)
- `--supabase-key <ключ>`: Ключ службы Supabase (переопределяет переменную SERVICE_ROLE_KEY)
- `--test-connection`: Проверить подключение перед загрузкой
- `--verbose`: Включить подробное логирование

#### Команда теста
- `--supabase-url <url>`: URL проекта Supabase
- `--supabase-key <ключ>`: Ключ службы Supabase
- `--verbose`: Включить подробное логирование

## Разработка

### Запустить тесты
```bash
uv run python -m pytest tests/ -v
```

### Линтинг и проверка типов
```bash
uv run ruff check .
uv run mypy --explicit-package-bases .
```

### Форматирование кода
```bash
uv run ruff format .
```

## Возможности

- 🚀 Простой интерфейс CLI для загрузки файлов
- 🔐 Безопасная аутентификация с ключами службы
- 📁 Автоматическое определение типа контента
- ✅ Валидация файлов перед загрузкой
- 📊 Тестирование подключения и список бакетов
- 🪵 Поддержка подробного логирования
- 🧪 Комплексное покрытие тестами