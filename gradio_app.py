"""Gradio веб-интерфейс для Supabase Storage с авторизацией.

Предоставляет drag-and-drop загрузку файлов, просмотр загруженных файлов
и управление пользователями с системой авторизации.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

import gradio as gr

from supabase_storage import (
    FileUploader,
    SupabaseClient,
    ConfigurationError,
    UserManager,
    FilePermission,
    InvalidCredentialsError,
    UserNotFoundError,
    PermissionDeniedError,
    verify_password_strength,
)

logger = logging.getLogger(__name__)


class GradioStorageApp:
    """Gradio приложение для управления файлами в Supabase Storage с авторизацией."""

    def __init__(self) -> None:
        """Инициализировать приложение."""
        self.uploader: Optional[FileUploader] = None
        self.client: Optional[SupabaseClient] = None
        self.auth_manager: Optional[UserManager] = None
        self._init_client()

    def _init_client(self) -> None:
        """Инициализировать клиент Supabase."""
        try:
            self.client = SupabaseClient()
            self.uploader = FileUploader(self.client)
            self.auth_manager = UserManager(self.client)
            logger.info("Клиент Supabase и менеджер авторизации инициализированы")
        except ConfigurationError as e:
            logger.error(f"Ошибка конфигурации: {e}")
            self.client = None
            self.uploader = None
            self.auth_manager = None

    def get_buckets(self) -> list[str]:
        """Получить список доступных бакетов.

        Returns:
            Список имен бакетов.
        """
        if not self.client:
            return []

        try:
            buckets_response = self.client.client.storage.list_buckets()
            bucket_names = []
            if isinstance(buckets_response, list):
                for bucket in buckets_response:
                    if isinstance(bucket, dict) and "name" in bucket:
                        bucket_names.append(bucket["name"])
                    elif hasattr(bucket, "name") and not isinstance(bucket, dict):
                        bucket_names.append(bucket.name)
            return sorted(bucket_names)
        except Exception as e:
            logger.error(f"Ошибка получения списка бакетов: {e}")
            return []

    def upload_files(
        self, files: list, bucket_name: str
    ) -> tuple[str, list[list[str]]]:
        """Загрузить файлы в Supabase Storage.

        Args:
            files: Список временных путей к файлам.
            bucket_name: Имя целевого бакета.

        Returns:
            Кортеж (сообщение, данные таблицы).
        """
        if not self.uploader:
            return "❌ Ошибка: клиент Supabase не инициализирован", []

        if not self.auth_manager or not self.auth_manager.is_authenticated():
            return "❌ Ошибка: необходимо авторизоваться", []

        if not self.auth_manager.has_write_permission():
            return "❌ Ошибка: недостаточно прав для загрузки файлов", []

        if not bucket_name:
            return "❌ Ошибка: выберите бакет", []

        if not files:
            return "⚠️ Нет файлов для загрузки", []

        uploaded_files = []
        errors = []

        for file_path in files:
            try:
                path = Path(file_path)
                public_url = self.uploader.upload_file(
                    file_path=path,
                    bucket_name=bucket_name,
                )
                uploaded_files.append(
                    {
                        "name": path.name,
                        "url": public_url,
                        "size": f"{path.stat().st_size / 1024:.1f} KB",
                    }
                )
            except Exception as e:
                errors.append(f"{Path(file_path).name}: {e}")
                logger.error(f"Ошибка загрузки {file_path}: {e}")

        # Обновить список файлов
        table_data = self._get_files_table(bucket_name)

        if errors:
            msg = (
                f"✅ Загружено {len(uploaded_files)} файлов\n❌ Ошибок: {len(errors)}\n"
            )
            msg += "\n".join(errors)
            return msg, table_data

        return f"✅ Успешно загружено {len(uploaded_files)} файлов", table_data

    def _get_files_table(self, bucket_name: str) -> list[list[str]]:
        """Получить данные для таблицы файлов.

        Args:
            bucket_name: Имя бакета.

        Returns:
            Список строк для таблицы.
        """
        if not self.uploader or not bucket_name:
            return []

        try:
            files = self.uploader.list_files(bucket_name)
            table_data = []
            for file_info in files:
                name = file_info.get("name", "")
                public_url = ""
                if self.client:
                    public_url = self.client.client.storage.from_(
                        bucket_name
                    ).get_public_url(name)

                updated_at = file_info.get("updated_at", "")
                if updated_at:
                    updated_at = updated_at[:10]  # Только дата

                metadata = file_info.get("metadata", {})
                size = metadata.get("size", 0)
                if size:
                    size_str = f"{size / 1024:.1f} KB"
                else:
                    size_str = "-"

                table_data.append([name, size_str, updated_at, public_url])

            return table_data
        except Exception as e:
            logger.error(f"Ошибка получения списка файлов: {e}")
            return []

    def refresh_files(self, bucket_name: str) -> list[list[str]]:
        """Обновить список файлов в таблице.

        Args:
            bucket_name: Имя бакета.

        Returns:
            Данные таблицы.
        """
        return self._get_files_table(bucket_name)

    def login(self, username: str, password: str) -> tuple[str, Any, Any]:
        """Обработать вход пользователя.

        Args:
            username: Имя пользователя.
            password: Пароль.

        Returns:
            Кортеж (сообщение, видимость панели входа, видимость главной панели).
        """
        if not self.auth_manager:
            return (
                "❌ Ошибка: система авторизации не инициализирована",
                gr.update(visible=True),
                gr.update(visible=False),
            )

        try:
            user = self.auth_manager.login(username, password)
            return (
                f"✅ Добро пожаловать, {user.full_name}!",
                gr.update(visible=False),
                gr.update(visible=True),
            )
        except InvalidCredentialsError:
            return (
                "❌ Неверное имя пользователя или пароль",
                gr.update(visible=True),
                gr.update(visible=False),
            )
        except UserNotFoundError:
            return (
                "❌ Пользователь не найден",
                gr.update(visible=True),
                gr.update(visible=False),
            )
        except Exception as e:
            logger.error(f"Ошибка входа: {e}")
            return (
                f"❌ Ошибка входа: {e}",
                gr.update(visible=True),
                gr.update(visible=False),
            )

    def logout(self) -> tuple[str, Any, Any]:
        """Обработать выход пользователя.

        Returns:
            Кортеж (сообщение, видимость панели входа, видимость главной панели).
        """
        if self.auth_manager:
            self.auth_manager.logout()
        return (
            "👋 Вы вышли из системы",
            gr.update(visible=True),
            gr.update(visible=False),
        )

    def get_current_user_info(self) -> str:
        """Получить информацию о текущем пользователе.

        Returns:
            Строка с информацией о пользователе.
        """
        if not self.auth_manager or not self.auth_manager.current_user:
            return "Не авторизован"

        user = self.auth_manager.current_user
        return f"👤 {user.full_name} ({user.username}) | Права: {user.file_permission.value}"

    def create_user(
        self, username: str, full_name: str, email: str, password: str, permission: str
    ) -> tuple[str, list[list[str]]]:
        """Создать нового пользователя.

        Args:
            username: Имя пользователя.
            full_name: Полное имя.
            email: Email.
            password: Пароль.
            permission: Права доступа ('R/O' или 'R/W').

        Returns:
            Кортеж (сообщение, данные таблицы пользователей).
        """
        if not self.auth_manager:
            return "❌ Ошибка: система авторизации не инициализирована", []

        try:
            # Проверка надежности пароля
            is_valid, msg = verify_password_strength(password)
            if not is_valid:
                return f"❌ {msg}", self._get_users_table()

            file_perm = (
                FilePermission.READ_WRITE
                if permission == "R/W"
                else FilePermission.READ_ONLY
            )

            user = self.auth_manager.create_user(
                username=username,
                full_name=full_name,
                email=email,
                password=password,
                file_permission=file_perm,
            )
            return (
                f"✅ Пользователь '{user.username}' успешно создан",
                self._get_users_table(),
            )
        except PermissionDeniedError as e:
            return f"❌ {e}", self._get_users_table()
        except Exception as e:
            logger.error(f"Ошибка создания пользователя: {e}")
            return f"❌ Ошибка создания пользователя: {e}", self._get_users_table()

    def _get_users_table(self) -> list[list[str]]:
        """Получить данные для таблицы пользователей.

        Returns:
            Список строк для таблицы.
        """
        if not self.auth_manager:
            return []

        try:
            users = self.auth_manager.list_users()
            table_data = []
            for user in users:
                status = "Активен" if user.is_active else "Заблокирован"
                admin_status = "Админ" if user.is_admin else "Пользователь"

                table_data.append(
                    [
                        user.id,
                        user.username,
                        user.full_name,
                        user.email,
                        user.file_permission.value,
                        admin_status,
                        status,
                    ]
                )
            return table_data
        except Exception as e:
            logger.error(f"Ошибка получения списка пользователей: {e}")
            return []

    def delete_user(self, user_id: str) -> tuple[str, list[list[str]]]:
        """Удалить пользователя.

        Args:
            user_id: ID пользователя.

        Returns:
            Кортеж (сообщение, данные таблицы пользователей).
        """
        if not self.auth_manager:
            return "❌ Ошибка: система авторизации не инициализирована", []

        try:
            self.auth_manager.delete_user(user_id)
            return "✅ Пользователь успешно удален", self._get_users_table()
        except PermissionDeniedError as e:
            return f"❌ {e}", self._get_users_table()
        except UserNotFoundError:
            return "❌ Пользователь не найден", self._get_users_table()
        except Exception as e:
            logger.error(f"Ошибка удаления пользователя: {e}")
            return f"❌ Ошибка удаления пользователя: {e}", self._get_users_table()

    def update_user_status(
        self, user_id: str, is_active: bool
    ) -> tuple[str, list[list[str]]]:
        """Обновить статус пользователя.

        Args:
            user_id: ID пользователя.
            is_active: Новый статус активности.

        Returns:
            Кортеж (сообщение, данные таблицы пользователей).
        """
        if not self.auth_manager:
            return "❌ Ошибка: система авторизации не инициализирована", []

        try:
            self.auth_manager.update_user(user_id, is_active=is_active)
            status_text = "активирован" if is_active else "заблокирован"
            return f"✅ Пользователь {status_text}", self._get_users_table()
        except Exception as e:
            logger.error(f"Ошибка обновления статуса пользователя: {e}")
            return f"❌ Ошибка: {e}", self._get_users_table()

    def create_interface(self) -> gr.Blocks:
        """Создать Gradio интерфейс.

        Returns:
            Gradio Blocks приложение.
        """
        buckets = self.get_buckets()

        with gr.Blocks(title="Supabase Storage Manager") as app:
            gr.Markdown(
                "# 📦 Supabase Storage Manager\n"
                "Загружайте файлы в Supabase Storage и управляйте ими."
            )

            if not self.client:
                gr.Markdown(
                    "⚠️ **Внимание:** Не удалось подключиться к Supabase. "
                    "Проверьте переменные окружения `API_URL` и `SERVICE_ROLE_KEY`."
                )

            # === ПАНЕЛЬ ВХОДА ===
            with gr.Group(visible=True) as login_panel:
                gr.Markdown("## 🔐 Авторизация")

                with gr.Row():
                    with gr.Column(scale=1):
                        login_username = gr.Textbox(
                            label="Имя пользователя",
                            placeholder="Введите имя пользователя",
                        )
                        login_password = gr.Textbox(
                            label="Пароль",
                            placeholder="Введите пароль (оставьте пустым для admin)",
                            type="password",
                        )
                        login_btn = gr.Button("🔑 Войти", variant="primary")
                        login_status = gr.Textbox(label="Статус", interactive=False)

                    with gr.Column(scale=2):
                        gr.Markdown("### ℹ️ Информация")
                        gr.Markdown(
                            "Для входа используйте учетные данные, предоставленные администратором.\n\n"
                            "**По умолчанию:**\n"
                            "- Имя пользователя: `admin`\n"
                            "- Пароль: (оставьте поле пустым)\n\n"
                            "🔒 **Важно:** После входа смените пароль в настройках!"
                        )

            # === ГЛАВНАЯ ПАНЕЛЬ (после авторизации) ===
            with gr.Group(visible=False) as main_panel:
                # Информация о пользователе
                with gr.Row():
                    user_info = gr.Textbox(
                        label="Текущий пользователь",
                        value="Не авторизован",
                        interactive=False,
                    )
                    logout_btn = gr.Button("🚪 Выйти", size="sm")

                with gr.Tabs():
                    # === ВКЛАДКА: ФАЙЛЫ ===
                    with gr.TabItem("📁 Файлы"):
                        with gr.Row():
                            # Левая панель - загрузка
                            with gr.Column(scale=1):
                                gr.Markdown("## 📤 Загрузка файлов")

                                bucket_dropdown = gr.Dropdown(
                                    choices=buckets,
                                    label="Выберите бакет",
                                    value=buckets[0] if buckets else None,
                                )

                                refresh_buckets_btn = gr.Button(
                                    "🔄 Обновить бакеты", size="sm"
                                )

                                file_input = gr.File(
                                    label="Перетащите файлы сюда",
                                    file_count="multiple",
                                    file_types=None,
                                )

                                upload_btn = gr.Button(
                                    "📤 Загрузить в Supabase", variant="primary"
                                )

                                upload_status = gr.Textbox(
                                    label="Статус загрузки",
                                    interactive=False,
                                    lines=3,
                                )

                            # Правая панель - файлы
                            with gr.Column(scale=2):
                                gr.Markdown("## 📁 Загруженные файлы")

                                refresh_files_btn = gr.Button(
                                    "🔄 Обновить список файлов", size="sm"
                                )

                                files_table = gr.Dataframe(
                                    headers=["Имя файла", "Размер", "Обновлен", "URL"],
                                    label="Файлы в бакете",
                                    interactive=False,
                                    wrap=True,
                                )

                                gr.Markdown(
                                    "💡 **Подсказка:** Кликните на URL, чтобы открыть файл."
                                )

                    # === ВКЛАДКА: ПОЛЬЗОВАТЕЛИ (только для админов) ===
                    with gr.TabItem("👥 Управление пользователями"):
                        gr.Markdown("## 📋 Список пользователей")

                        with gr.Row():
                            refresh_users_btn = gr.Button(
                                "🔄 Обновить список", size="sm"
                            )

                        users_table = gr.Dataframe(
                            headers=[
                                "ID",
                                "Логин",
                                "Имя",
                                "Email",
                                "Права",
                                "Роль",
                                "Статус",
                            ],
                            label="Пользователи",
                            interactive=False,
                            wrap=True,
                        )

                        with gr.Row():
                            with gr.Column(scale=2):
                                # Создание пользователя
                                gr.Markdown("## ➕ Создать пользователя")

                                new_username = gr.Textbox(
                                    label="Имя пользователя*",
                                    placeholder="латинские буквы и цифры",
                                )
                                new_full_name = gr.Textbox(
                                    label="Полное имя*",
                                    placeholder="Фамилия Имя",
                                )
                                new_email = gr.Textbox(
                                    label="Email*",
                                    placeholder="user@example.com",
                                )
                                new_password = gr.Textbox(
                                    label="Пароль*",
                                    placeholder="минимум 6 символов",
                                    type="password",
                                )
                                new_permission = gr.Dropdown(
                                    choices=[
                                        "R/O (Только чтение)",
                                        "R/W (Чтение и запись)",
                                    ],
                                    label="Права доступа к файлам",
                                    value="R/O (Только чтение)",
                                )

                                create_user_btn = gr.Button(
                                    "✅ Создать пользователя", variant="primary"
                                )
                                create_user_status = gr.Textbox(
                                    label="Статус", interactive=False
                                )

                            with gr.Column(scale=1):
                                # Управление пользователями
                                gr.Markdown("## ⚙️ Управление")

                                user_id_to_delete = gr.Textbox(
                                    label="ID пользователя для удаления",
                                    placeholder="вставьте ID из таблицы",
                                )
                                delete_user_btn = gr.Button("🗑️ Удалить", variant="stop")

                                delete_user_status = gr.Textbox(
                                    label="Статус удаления", interactive=False
                                )

            # === ОБРАБОТЧИКИ СОБЫТИЙ ===

            # Вход
            def on_login(username, password):
                msg, login_vis, main_vis = self.login(username, password)
                user_info_text = (
                    self.get_current_user_info()
                    if self.auth_manager and self.auth_manager.is_authenticated()
                    else "Не авторизован"
                )
                return msg, login_vis, main_vis, user_info_text

            login_btn.click(
                fn=on_login,
                inputs=[login_username, login_password],
                outputs=[login_status, login_panel, main_panel, user_info],
            )

            # Выход
            def on_logout():
                msg, login_vis, main_vis = self.logout()
                return msg, login_vis, main_vis, "Не авторизован"

            logout_btn.click(
                fn=on_logout,
                outputs=[login_status, login_panel, main_panel, user_info],
            )

            # Обновление бакетов
            def update_buckets():
                new_buckets = self.get_buckets()
                return gr.Dropdown(
                    choices=new_buckets, value=new_buckets[0] if new_buckets else None
                )

            refresh_buckets_btn.click(
                fn=update_buckets,
                outputs=bucket_dropdown,
            )

            # Загрузка файлов
            def on_upload(files, bucket):
                if not files:
                    return "⚠️ Выберите файлы для загрузки", self._get_files_table(
                        bucket
                    )
                file_paths = [f.name for f in files] if files else []
                return self.upload_files(file_paths, bucket)

            upload_btn.click(
                fn=on_upload,
                inputs=[file_input, bucket_dropdown],
                outputs=[upload_status, files_table],
            )

            # Обновление списка файлов
            def on_refresh(bucket):
                if not bucket:
                    return []
                return self.refresh_files(bucket)

            refresh_files_btn.click(
                fn=on_refresh,
                inputs=bucket_dropdown,
                outputs=files_table,
            )

            bucket_dropdown.change(
                fn=on_refresh,
                inputs=bucket_dropdown,
                outputs=files_table,
            )

            # Управление пользователями
            def on_create_user(username, full_name, email, password, permission):
                perm_value = "R/W" if "R/W" in permission else "R/O"
                return self.create_user(
                    username, full_name, email, password, perm_value
                )

            create_user_btn.click(
                fn=on_create_user,
                inputs=[
                    new_username,
                    new_full_name,
                    new_email,
                    new_password,
                    new_permission,
                ],
                outputs=[create_user_status, users_table],
            )

            def on_refresh_users():
                return self._get_users_table()

            refresh_users_btn.click(
                fn=on_refresh_users,
                outputs=users_table,
            )

            def on_delete_user(user_id):
                return self.delete_user(user_id)

            delete_user_btn.click(
                fn=on_delete_user,
                inputs=user_id_to_delete,
                outputs=[delete_user_status, users_table],
            )

            # Загрузка начальных данных
            if buckets:
                app.load(
                    fn=lambda: self._get_files_table(buckets[0]),
                    outputs=files_table,
                )

        return app


def create_app() -> gr.Blocks:
    """Создать и вернуть Gradio приложение.

    Returns:
        Gradio Blocks приложение.
    """
    app = GradioStorageApp()
    return app.create_interface()


def main() -> None:
    """Запустить Gradio приложение."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    app = create_app()
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        show_error=True,
    )


if __name__ == "__main__":
    main()
