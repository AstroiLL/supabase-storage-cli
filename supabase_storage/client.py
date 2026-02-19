import os
import logging
from typing import Optional

try:
    from dotenv import load_dotenv
    from supabase import create_client, Client
except ImportError as e:
    raise ImportError("Required dependencies not installed. Run: uv sync") from e

from .exceptions import ConfigurationError


logger = logging.getLogger(__name__)


class SupabaseClient:
    """Управляет подключением и конфигурацией клиента Supabase."""

    def __init__(self, url: Optional[str] = None, key: Optional[str] = None) -> None:
        """Инициализировать клиент Supabase.

        Args:
            url: URL проекта Supabase. Если None, загружается из переменных окружения.
            key: Ключ службы Supabase. Если None, загружается из переменных окружения.

        Raises:
            ConfigurationError: Если URL или ключ не предоставлены или не найдены в окружении.
        """
        load_dotenv()

        self.url = url or os.getenv("API_URL")
        self.key = key or os.getenv("SERVICE_ROLE_KEY")

        if not self.url:
            raise ConfigurationError(
                "API_URL Supabase является обязательным. Установите переменную окружения API_URL."
            )
        if not self.key:
            raise ConfigurationError(
                "Ключ службы Supabase является обязательным. Установите переменную окружения SERVICE_ROLE_KEY."
            )

        self._client: Optional[Client] = None

    @property
    def client(self) -> Client:
        """Получить или создать экземпляр клиента Supabase."""
        if self._client is None:
            if not self.url or not self.key:
                raise ConfigurationError(
                    "URL и ключ Supabase должны быть предоставлены"
                )
            self._client = create_client(self.url, self.key)
            logger.info("Клиент Supabase инициализирован")
        return self._client

    def test_connection(self) -> bool:
        """Проверить подключение к Supabase.

        Returns:
            True если подключение успешно, False в противном случае.
        """
        try:
            # Простой тест - попытка получить список бакетов
            self.client.storage.list_buckets()
            logger.info("Тест подключения Supabase успешен")
            return True
        except Exception as e:
            logger.error(f"Тест подключения Supabase не удался: {e}")
            return False
