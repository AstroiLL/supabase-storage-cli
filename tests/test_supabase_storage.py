import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from supabase_storage import SupabaseClient, FileUploader
from supabase_storage.exceptions import (
    ConfigurationError,
    FileNotFoundError,
    InvalidFileError,
)


class TestSupabaseClient:
    """Test SupabaseClient class."""

    def test_init_missing_url(self) -> None:
        """Test initialization fails when URL is missing."""
        # Mock load_dotenv to avoid loading actual .env file
        with patch("supabase_storage.client.load_dotenv"):
            with patch.dict("os.environ", {}, clear=True):
                with pytest.raises(
                    ConfigurationError, match="API_URL Supabase является обязательным"
                ):
                    SupabaseClient()

    def test_init_missing_key(self) -> None:
        """Test initialization fails when key is missing."""
        # Mock load_dotenv to avoid loading actual .env file
        with patch("supabase_storage.client.load_dotenv"):
            with patch.dict(
                "os.environ", {"API_URL": "https://test.supabase.co"}, clear=True
            ):
                with pytest.raises(
                    ConfigurationError,
                    match="Ключ службы Supabase является обязательным",
                ):
                    SupabaseClient()

    @patch.dict(
        "os.environ",
        {"API_URL": "https://test.supabase.co", "SERVICE_ROLE_KEY": "test_key"},
    )
    def test_init_success(self) -> None:
        """Test successful initialization."""
        # Mock load_dotenv to avoid loading actual .env file
        with patch("supabase_storage.client.load_dotenv"):
            client = SupabaseClient()
            assert client.url == "https://test.supabase.co"
            assert client.key == "test_key"

    @patch.dict(
        "os.environ",
        {"API_URL": "https://test.supabase.co", "SERVICE_ROLE_KEY": "test_key"},
    )
    def test_client_property(self) -> None:
        """Test client property creates client on first access."""
        # Mock load_dotenv to avoid loading actual .env file
        with patch("supabase_storage.client.load_dotenv"):
            client = SupabaseClient()
            mock_client = Mock()
            with patch(
                "supabase_storage.client.create_client", return_value=mock_client
            ):
                assert client.client is mock_client


class TestFileUploader:
    """Test FileUploader class."""

    def test_validate_file_not_exists(self) -> None:
        """Test validation fails when file doesn't exist."""
        client = Mock(spec=SupabaseClient)
        uploader = FileUploader(client)
        non_existent_path = Path("/non/existent/file.txt")

        with pytest.raises(FileNotFoundError, match="File not found"):
            uploader.validate_file(non_existent_path)

    def test_validate_file_is_directory(self) -> None:
        """Test validation fails when path is directory."""
        client = Mock(spec=SupabaseClient)
        uploader = FileUploader(client)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_file", return_value=False),
        ):
            path = Path("/fake/directory")
            with pytest.raises(InvalidFileError, match="Path is not a file"):
                uploader.validate_file(path)

    def test_validate_file_empty(self) -> None:
        """Test validation fails when file is empty."""
        client = Mock(spec=SupabaseClient)
        uploader = FileUploader(client)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_file", return_value=True),
            patch("pathlib.Path.stat") as mock_stat,
        ):
            mock_stat.return_value.st_size = 0
            path = Path("/fake/empty.txt")
            with pytest.raises(InvalidFileError, match="File is empty"):
                uploader.validate_file(path)

    def test_validate_file_success(self) -> None:
        """Test successful file validation."""
        client = Mock(spec=SupabaseClient)
        uploader = FileUploader(client)

        with (
            patch("pathlib.Path.exists", return_value=True),
            patch("pathlib.Path.is_file", return_value=True),
            patch("pathlib.Path.stat") as mock_stat,
        ):
            mock_stat.return_value.st_size = 1024
            path = Path("/fake/valid.txt")

            # Should not raise any exception
            uploader.validate_file(path)


if __name__ == "__main__":
    pytest.main([__file__])
