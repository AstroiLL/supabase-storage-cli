#!/usr/bin/env python3
import logging
import os
import sys
from pathlib import Path

from supabase_storage import FileUploader, SupabaseClient, ConfigurationError


def setup_logging(verbose: bool = False) -> None:
    """Настроить конфигурацию логирования."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def print_usage() -> None:
    """Вывести информацию об использовании."""
    print("Supabase Storage CLI - Загрузка файлов в Supabase Storage")
    print()
    print("Использование:")
    print("  python main.py upload <путь_к_файлу> <имя_бакета> [опции]")
    print("  python main.py test [опции]")
    print("  python main.py web [опции]")
    print()
    print("Команды:")
    print("  upload <файл> <бакет>  Загрузить файл в Supabase Storage")
    print("  test                   Проверить подключение к Supabase")
    print("  web                    Запустить веб-интерфейс Gradio")
    print()
    print("Опции:")
    print(
        "  --storage-path <путь>     Путь внутри бакета (использует имя файла если не указан)"
    )
    print("  --supabase-url <url>      URL проекта Supabase (или переменная API_URL)")
    print(
        "  --supabase-key <ключ>      Ключ службы Supabase (или переменная SERVICE_ROLE_KEY)"
    )
    print("  --test-connection          Проверить подключение перед загрузкой")
    print("  --verbose                  Включить подробное логирование")
    print("  --port <порт>              Порт для веб-интерфейса (по умолчанию: 7860)")
    print()
    print("Переменные окружения:")
    print("  API_URL                   URL вашего проекта Supabase")
    print("  SERVICE_ROLE_KEY           Ключ службы Supabase")
    print()
    print("Примеры:")
    print("  python main.py upload document.pdf my-bucket")
    print("  python main.py upload image.jpg photos --storage-path profile.jpg")
    print("  python main.py test --verbose")
    print("  python main.py web --port 8080")


def upload_file(args: list[str]) -> None:
    """Обработать команду загрузки."""
    if len(args) < 2:
        print("❌ Ошибка: команда upload требует путь_к_файлу и имя_бакета")
        print(
            "Использование: python main.py upload <путь_к_файлу> <имя_бакета> [опции]"
        )
        sys.exit(1)

    file_path = Path(args[0])
    bucket_name = args[1]

    # Разбор опций
    storage_path = None
    supabase_url = os.getenv("API_URL")
    supabase_key = os.getenv("SERVICE_ROLE_KEY")
    test_connection = False
    verbose = False

    i = 2
    while i < len(args):
        arg = args[i]
        if arg == "--storage-path" and i + 1 < len(args):
            storage_path = args[i + 1]
            i += 2
        elif arg == "--supabase-url" and i + 1 < len(args):
            supabase_url = args[i + 1]
            i += 2
        elif arg == "--supabase-key" and i + 1 < len(args):
            supabase_key = args[i + 1]
            i += 2
        elif arg == "--test-connection":
            test_connection = True
            i += 1
        elif arg == "--verbose":
            verbose = True
            i += 1
        else:
            print(f"❌ Ошибка: Неизвестная опция {arg}")
            sys.exit(1)

    setup_logging(verbose)

    try:
        # Инициализировать клиент Supabase
        client = SupabaseClient(url=supabase_url, key=supabase_key)

        # Проверить подключение если запрошено
        if test_connection:
            print("Проверка подключения к Supabase...")
            if not client.test_connection():
                print("❌ Тест подключения не удался. Проверьте ваши учётные данные.")
                sys.exit(1)
            print("✅ Тест подключения пройден!")

        # Инициализировать загрузчик
        uploader = FileUploader(client)

        # Загрузить файл
        print(f"Загрузка {file_path.name} в бакет '{bucket_name}'...")
        public_url = uploader.upload_file(
            file_path=file_path, bucket_name=bucket_name, storage_path=storage_path
        )

        # Показать сообщение об успехе и URL
        print()
        print("✅ Загрузка успешна!")
        print(f"🔗 Публичный URL: {public_url}")

    except ConfigurationError as e:
        print(f"❌ Ошибка конфигурации: {e}")
        print("Проверьте ваши учётные данные Supabase и переменные окружения.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Загрузка не удалась: {e}")
        sys.exit(1)


def test_connection(args: list[str]) -> None:
    """Обработать команду теста."""
    # Разбор опций
    supabase_url = os.getenv("API_URL")
    supabase_key = os.getenv("SERVICE_ROLE_KEY")
    verbose = False

    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--supabase-url" and i + 1 < len(args):
            supabase_url = args[i + 1]
            i += 2
        elif arg == "--supabase-key" and i + 1 < len(args):
            supabase_key = args[i + 1]
            i += 2
        elif arg == "--verbose":
            verbose = True
            i += 1
        else:
            print(f"❌ Ошибка: Неизвестная опция {arg}")
            sys.exit(1)

    setup_logging(verbose)

    try:
        print("Проверка подключения к Supabase...")
        client = SupabaseClient(url=supabase_url, key=supabase_key)

        if client.test_connection():
            print("✅ Подключение успешно!")

            # Список доступных бакетов
            try:
                buckets_response = client.client.storage.list_buckets()
                if buckets_response:
                    print("\n📦 Доступные бакеты:")
                    for bucket in buckets_response:
                        if isinstance(bucket, dict) and "name" in bucket:
                            print(f"  - {bucket['name']}")
                        elif hasattr(bucket, "name") and not isinstance(bucket, dict):
                            print(f"  - {bucket.name}")
                        else:
                            print(f"  - {bucket}")
                else:
                    print("\n📦 Бакеты не найдены.")
            except Exception as e:
                print(f"\n⚠️  Не удалось получить список бакетов: {e}")
        else:
            print("❌ Подключение не удалось!")
            sys.exit(1)

    except ConfigurationError as e:
        print(f"❌ Ошибка конфигурации: {e}")
        sys.exit(1)


def run_web_ui(args: list[str]) -> None:
    """Запустить веб-интерфейс Gradio."""
    port = 7860
    verbose = False

    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--port" and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                print(f"❌ Ошибка: некорректный порт {args[i + 1]}")
                sys.exit(1)
            i += 2
        elif arg == "--verbose":
            verbose = True
            i += 1
        else:
            print(f"❌ Ошибка: Неизвестная опция {arg}")
            sys.exit(1)

    setup_logging(verbose)

    try:
        from gradio_app import create_app

        print(f"🚀 Запуск веб-интерфейса Gradio на http://localhost:{port}")
        print("Нажмите Ctrl+C для остановки")
        print()

        app = create_app()
        app.launch(
            server_name="0.0.0.0",
            server_port=port,
            show_error=True,
        )
    except ImportError as e:
        print(f"❌ Ошибка: не удалось импортировать gradio_app: {e}")
        print("Убедитесь, что gradio установлен: uv sync")
        sys.exit(1)
    except ConfigurationError as e:
        print(f"❌ Ошибка конфигурации: {e}")
        sys.exit(1)


def main() -> None:
    """Основная точка входа CLI."""
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    command = sys.argv[1]
    args = sys.argv[2:]

    if command == "upload":
        upload_file(args)
    elif command == "test":
        test_connection(args)
    elif command == "web":
        run_web_ui(args)
    elif command in ["help", "-h", "--help"]:
        print_usage()
    else:
        print(f"❌ Ошибка: Неизвестная команда '{command}'")
        print_usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
