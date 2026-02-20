import logging
from pathlib import Path
from typing import Optional

from .client import SupabaseClient
from .exceptions import (
    UploadError,
    FileNotFoundError,
    InvalidFileError,
    BucketNotFoundError,
)

logger = logging.getLogger(__name__)


class FileUploader:
    """Обрабатывает загрузку файлов в Supabase Storage."""

    def __init__(self, supabase_client: Optional[SupabaseClient] = None) -> None:
        """Инициализировать загрузчик файлов.

        Args:
            supabase_client: Экземпляр клиента Supabase. Если None, создаёт клиент по умолчанию.
        """
        self.client = supabase_client or SupabaseClient()

    def validate_file(self, file_path: Path) -> None:
        """Проверить, что файл существует и доступен для чтения.

        Args:
            file_path: Путь к файлу для валидации.

        Raises:
            FileNotFoundError: Если файл не существует.
            InvalidFileError: Если файл не является обычным файлом или пуст.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise InvalidFileError(f"Path is not a file: {file_path}")

        if file_path.stat().st_size == 0:
            raise InvalidFileError(f"File is empty: {file_path}")

        logger.debug(f"File validation successful: {file_path}")

    def validate_bucket(self, bucket_name: str) -> None:
        """Проверить, что бакет существует.

        Args:
            bucket_name: Имя бакета для проверки.

        Raises:
            BucketNotFoundError: Если бакет не существует.
        """
        try:
            buckets_response = self.client.client.storage.list_buckets()
            # buckets_response can be a list or other structure, let's handle it safely
            bucket_names = []
            if isinstance(buckets_response, list):
                for bucket in buckets_response:
                    if isinstance(bucket, dict) and "name" in bucket:
                        bucket_names.append(bucket["name"])
                    elif hasattr(bucket, "name") and not isinstance(bucket, dict):
                        bucket_names.append(bucket.name)

            if bucket_name not in bucket_names:
                raise BucketNotFoundError(f"Bucket not found: {bucket_name}")

            logger.debug(f"Bucket validation successful: {bucket_name}")
        except Exception as e:
            if isinstance(e, BucketNotFoundError):
                raise
            logger.error(f"Error validating bucket {bucket_name}: {e}")
            raise BucketNotFoundError(
                f"Failed to validate bucket: {bucket_name}"
            ) from e

    def upload_file(
        self,
        file_path: Path,
        bucket_name: str,
        storage_path: Optional[str] = None,
        upsert: bool = False,
    ) -> str:
        """Загрузить файл в Supabase Storage.

        Args:
            file_path: Локальный путь к файлу для загрузки.
            bucket_name: Имя бакета Supabase storage.
            storage_path: Путь внутри бакета. Использует имя файла, если None.
            upsert: Перезаписывать существующие файлы.

        Returns:
            Публичный URL загруженного файла.

        Raises:
            FileNotFoundError: Если локальный файл не существует.
            InvalidFileError: Если файл недействителен.
            BucketNotFoundError: Если бакет не существует.
            UploadError: Если загрузка не удалась.
        """
        # Проверка входных данных
        self.validate_file(file_path)
        self.validate_bucket(bucket_name)

        # Определение пути хранения
        if storage_path is None:
            storage_path = file_path.name

        try:
            logger.info(
                f"Загрузка {file_path} в бакет {bucket_name} по пути {storage_path}"
            )

            # Чтение содержимого файла
            with file_path.open("rb") as f:
                file_content = f.read()

            # Загрузка в Supabase
            response = self.client.client.storage.from_(bucket_name).upload(
                path=storage_path,
                file=file_content,
                file_options={"content-type": self._get_content_type(file_path)},
            )

            if not response:
                raise UploadError("Загрузка вернула пустой ответ")

            # Получение публичного URL
            public_url = self.client.client.storage.from_(bucket_name).get_public_url(
                storage_path
            )

            logger.info(f"Загрузка успешна: {public_url}")
            return public_url

        except Exception as e:
            if isinstance(
                e,
                (FileNotFoundError, InvalidFileError, BucketNotFoundError, UploadError),
            ):
                raise

            logger.error(f"Загрузка не удалась для {file_path}: {e}")
            raise UploadError(f"Не удалось загрузить {file_path.name}") from e

    def _get_content_type(self, file_path: Path) -> str:
        """Получить MIME-тип файла на основе расширения.

        Args:
            file_path: Путь к файлу.

        Returns:
            MIME content type строка.
        """
        extension = file_path.suffix.lower()

        content_types = {
            ".txt": "text/plain",
            ".csv": "text/csv",
            ".json": "application/json",
            ".xml": "application/xml",
            ".pdf": "application/pdf",
            ".doc": "application/msword",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
            ".svg": "image/svg+xml",
            ".mp4": "video/mp4",
            ".mov": "video/quicktime",
            ".avi": "video/x-msvideo",
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
            ".zip": "application/zip",
            ".tar": "application/x-tar",
            ".gz": "application/gzip",
        }

        return content_types.get(extension, "application/octet-stream")

    def list_files(
        self, bucket_name: str, path: str = "", limit: int = 100, offset: int = 0
    ) -> list[dict]:
        """Получить список файлов из бакета Supabase Storage.

        Args:
            bucket_name: Имя бакета.
            path: Путь внутри бакета для поиска.
            limit: Максимальное количество файлов.
            offset: Смещение для пагинации.

        Returns:
            Список словарей с информацией о файлах.

        Raises:
            BucketNotFoundError: Если бакет не существует.
        """
        try:
            self.validate_bucket(bucket_name)

            response = self.client.client.storage.from_(bucket_name).list(
                path=path, options={"limit": limit, "offset": offset}
            )

            files = []
            if isinstance(response, list):
                for item in response:
                    if isinstance(item, dict):
                        if item.get("id"):  # Это файл, не папка
                            files.append(
                                {
                                    "name": item.get("name", ""),
                                    "id": item.get("id", ""),
                                    "updated_at": item.get("updated_at", ""),
                                    "created_at": item.get("created_at", ""),
                                    "last_accessed_at": item.get(
                                        "last_accessed_at", ""
                                    ),
                                    "metadata": item.get("metadata", {}),
                                }
                            )

            return files

        except Exception as e:
            if isinstance(e, BucketNotFoundError):
                raise
            logger.error(f"Ошибка получения списка файлов из {bucket_name}: {e}")
            raise
