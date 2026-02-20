"""Модуль аутентификации и управления пользователями.

Предоставляет функции для авторизации, управления пользователями
и проверки прав доступа.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional, cast

import bcrypt

from supabase_storage import SupabaseClient

logger = logging.getLogger(__name__)


class FilePermission(Enum):
    """Права доступа к файлам."""

    READ_ONLY = "R/O"
    READ_WRITE = "R/W"


@dataclass
class User:
    """Модель пользователя."""

    id: str
    username: str
    full_name: str
    email: str
    file_permission: FilePermission
    is_admin: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AuthError(Exception):
    """Базовое исключение для ошибок аутентификации."""

    pass


class InvalidCredentialsError(AuthError):
    """Неверные учетные данные."""

    pass


class UserNotFoundError(AuthError):
    """Пользователь не найден."""

    pass


class PermissionDeniedError(AuthError):
    """Недостаточно прав."""

    pass


class UserManager:
    """Менеджер для работы с пользователями."""

    def __init__(self, client: SupabaseClient) -> None:
        """Инициализировать менеджер пользователей.

        Args:
            client: Клиент Supabase.
        """
        self.client = client
        self._current_user: Optional[User] = None

    @property
    def current_user(self) -> Optional[User]:
        """Получить текущего авторизованного пользователя.

        Returns:
            Текущий пользователь или None.
        """
        return self._current_user

    def should_change_password(self) -> bool:
        """Проверить, нужно ли предложить сменить пароль.

        Returns:
            True если пользователю стоит сменить пароль (admin с пустым паролем в БД).
        """
        if not self._current_user:
            return False

        if not (self._current_user.is_admin and self._current_user.username == "admin"):
            return False

        # Проверяем, есть ли у admin пароль в БД
        try:
            response = (
                self.client.client.table("sup_user")
                .select("password_hash")
                .eq("id", self._current_user.id)
                .single()
                .execute()
            )

            if response.data:
                user_data = cast(dict[str, Any], response.data)
                password_hash = cast(str, user_data.get("password_hash", ""))
                return not password_hash  # True если пароль пустой
            return False
        except Exception as e:
            logger.error(f"Ошибка проверки пароля admin: {e}")
            return False

    def login(self, username: str, password: str) -> User:
        """Авторизовать пользователя.

        Args:
            username: Имя пользователя.
            password: Пароль.

        Returns:
            Объект пользователя.

        Raises:
            InvalidCredentialsError: Если учетные данные неверны.
            UserNotFoundError: Если пользователь не найден.
        """
        try:
            response = (
                self.client.client.table("sup_user")
                .select("*")
                .eq("username", username)
                .eq("is_active", True)
                .single()
                .execute()
            )

            if not response.data:
                raise UserNotFoundError(f"Пользователь '{username}' не найден")

            user_data = cast(dict[str, Any], response.data)  # type: ignore[arg-type]
            is_admin = user_data.get("is_admin", False)
            stored_hash = cast(str, user_data["password_hash"])  # type: ignore[index]

            # Особая логика для admin: если пароль в БД пустой, разрешить пустой пароль
            if is_admin and username == "admin" and not stored_hash and password == "":
                # Вход без пароля для admin (пароль еще не установлен)
                pass
            elif not bcrypt.checkpw(password.encode(), stored_hash.encode()):
                raise InvalidCredentialsError("Неверный пароль")

            user = self._create_user_from_data(user_data)
            self._current_user = user

            # Проверка, нужно ли предложить сменить пароль
            if is_admin and password == "":
                logger.info(f"Пользователь '{username}' авторизован с пустым паролем")
            else:
                logger.info(f"Пользователь '{username}' успешно авторизован")

            return user

        except Exception as e:
            if isinstance(e, (InvalidCredentialsError, UserNotFoundError)):
                raise
            logger.error(f"Ошибка при авторизации: {e}")
            raise AuthError(f"Ошибка авторизации: {e}")

    def logout(self) -> None:
        """Выйти из системы."""
        if self._current_user:
            logger.info(
                f"Пользователь '{self._current_user.username}' вышел из системы"
            )
        self._current_user = None

    def is_authenticated(self) -> bool:
        """Проверить, авторизован ли пользователь.

        Returns:
            True если авторизован, иначе False.
        """
        return self._current_user is not None

    def is_admin(self) -> bool:
        """Проверить, является ли текущий пользователь админом.

        Returns:
            True если админ, иначе False.
        """
        return self._current_user is not None and self._current_user.is_admin

    def has_write_permission(self) -> bool:
        """Проверить, есть ли у текущего пользователя права на запись.

        Returns:
            True если есть права на запись, иначе False.
        """
        if self._current_user is None:
            return False
        return self._current_user.file_permission == FilePermission.READ_WRITE

    def create_user(
        self,
        username: str,
        full_name: str,
        email: str,
        password: str,
        file_permission: FilePermission = FilePermission.READ_ONLY,
    ) -> User:
        """Создать нового пользователя.

        Args:
            username: Имя пользователя (уникальное).
            full_name: Полное имя.
            email: Email адрес.
            password: Пароль.
            file_permission: Права доступа к файлам.

        Returns:
            Созданный пользователь.

        Raises:
            PermissionDeniedError: Если текущий пользователь не админ.
            AuthError: Если не удалось создать пользователя.
        """
        if not self.is_admin():
            raise PermissionDeniedError(
                "Только администратор может создавать пользователей"
            )

        # Хеширование пароля
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        try:
            response = (
                self.client.client.table("sup_user")
                .insert(
                    {
                        "username": username,
                        "full_name": full_name,
                        "email": email,
                        "password_hash": password_hash,
                        "file_permission": file_permission.value,
                        "is_admin": False,
                        "is_active": True,
                    }
                )
                .execute()
            )

            if not response.data:
                raise AuthError("Не удалось создать пользователя")

            user_data = cast(dict[str, Any], response.data[0])
            user = self._create_user_from_data(user_data)
            logger.info(f"Пользователь '{username}' успешно создан")
            return user

        except Exception as e:
            logger.error(f"Ошибка при создании пользователя: {e}")
            raise AuthError(f"Ошибка создания пользователя: {e}")

    def update_user(
        self,
        user_id: str,
        full_name: Optional[str] = None,
        email: Optional[str] = None,
        password: Optional[str] = None,
        file_permission: Optional[FilePermission] = None,
        is_active: Optional[bool] = None,
    ) -> User:
        """Обновить данные пользователя.

        Args:
            user_id: ID пользователя.
            full_name: Новое полное имя.
            email: Новый email.
            password: Новый пароль.
            file_permission: Новые права доступа.
            is_active: Новый статус активности.

        Returns:
            Обновленный пользователь.

        Raises:
            PermissionDeniedError: Если текущий пользователь не админ.
            UserNotFoundError: Если пользователь не найден.
        """
        if not self.is_admin():
            raise PermissionDeniedError(
                "Только администратор может обновлять пользователей"
            )

        update_data: dict = {}

        if full_name is not None:
            update_data["full_name"] = full_name
        if email is not None:
            update_data["email"] = email
        if password is not None:
            update_data["password_hash"] = bcrypt.hashpw(
                password.encode(), bcrypt.gensalt()
            ).decode()
        if file_permission is not None:
            update_data["file_permission"] = file_permission.value
        if is_active is not None:
            update_data["is_active"] = is_active

        if not update_data:
            raise ValueError("Нет данных для обновления")

        try:
            response = (
                self.client.client.table("sup_user")
                .update(update_data)
                .eq("id", user_id)
                .execute()
            )

            if not response.data:
                raise UserNotFoundError(f"Пользователь с ID '{user_id}' не найден")

            user_data = cast(dict[str, Any], response.data[0])  # type: ignore[index]
            return self._create_user_from_data(user_data)

        except Exception as e:
            if isinstance(e, UserNotFoundError):
                raise
            logger.error(f"Ошибка при обновлении пользователя: {e}")
            raise AuthError(f"Ошибка обновления пользователя: {e}")

    def delete_user(self, user_id: str) -> None:
        """Удалить пользователя.

        Args:
            user_id: ID пользователя.

        Raises:
            PermissionDeniedError: Если текущий пользователь не админ
                или пытается удалить самого себя.
            UserNotFoundError: Если пользователь не найден.
        """
        if not self.is_admin():
            raise PermissionDeniedError(
                "Только администратор может удалять пользователей"
            )

        if self._current_user and self._current_user.id == user_id:
            raise PermissionDeniedError("Нельзя удалить самого себя")

        try:
            response = (
                self.client.client.table("sup_user")
                .delete()
                .eq("id", user_id)
                .execute()
            )

            if not response.data:
                raise UserNotFoundError(f"Пользователь с ID '{user_id}' не найден")

            logger.info(f"Пользователь с ID '{user_id}' удален")

        except Exception as e:
            if isinstance(e, UserNotFoundError):
                raise
            logger.error(f"Ошибка при удалении пользователя: {e}")
            raise AuthError(f"Ошибка удаления пользователя: {e}")

    def list_users(self) -> list[User]:
        """Получить список всех пользователей.

        Returns:
            Список пользователей.

        Raises:
            PermissionDeniedError: Если текущий пользователь не админ.
        """
        if not self.is_admin():
            raise PermissionDeniedError(
                "Только администратор может просматривать список пользователей"
            )

        try:
            response = self.client.client.table("sup_user").select("*").execute()

            users: list[User] = []
            for user_data in response.data:  # type: ignore[attr-defined]
                users.append(
                    self._create_user_from_data(cast(dict[str, Any], user_data))
                )
            return users

        except Exception as e:
            logger.error(f"Ошибка при получении списка пользователей: {e}")
            raise AuthError(f"Ошибка получения списка пользователей: {e}")

    def change_password(self, user_id: str, new_password: str) -> None:
        """Изменить пароль пользователя.

        Args:
            user_id: ID пользователя.
            new_password: Новый пароль.

        Raises:
            PermissionDeniedError: Если текущий пользователь не админ
                и пытается изменить пароль другого пользователя.
            UserNotFoundError: Если пользователь не найден.
        """
        if not self.is_admin() and (
            self._current_user is None or self._current_user.id != user_id
        ):
            raise PermissionDeniedError("Можно изменить только свой пароль")

        password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()

        try:
            response = (
                self.client.client.table("sup_user")
                .update({"password_hash": password_hash})
                .eq("id", user_id)
                .execute()
            )

            if not response.data:
                raise UserNotFoundError(f"Пользователь с ID '{user_id}' не найден")

            logger.info(f"Пароль пользователя '{user_id}' изменен")

        except Exception as e:
            if isinstance(e, UserNotFoundError):
                raise
            logger.error(f"Ошибка при изменении пароля: {e}")
            raise AuthError(f"Ошибка изменения пароля: {e}")

    def _create_user_from_data(self, data: dict) -> User:
        """Создать объект User из данных БД.

        Args:
            data: Данные из БД.

        Returns:
            Объект User.
        """
        return User(
            id=data["id"],
            username=data["username"],
            full_name=data["full_name"],
            email=data["email"],
            file_permission=FilePermission(data["file_permission"]),
            is_admin=data["is_admin"],
            is_active=data["is_active"],
            created_at=datetime.fromisoformat(
                data["created_at"].replace("Z", "+00:00")
            ),
            updated_at=datetime.fromisoformat(
                data["updated_at"].replace("Z", "+00:00")
            ),
        )


def verify_password_strength(password: str) -> tuple[bool, str]:
    """Проверить надежность пароля.

    Args:
        password: Пароль для проверки.

    Returns:
        Кортеж (валиден, сообщение).
    """
    if len(password) < 6:
        return False, "Пароль должен содержать минимум 6 символов"

    return True, "Пароль надежен"
