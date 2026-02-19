"""Custom exceptions for Supabase storage operations."""


class SupabaseError(Exception):
    """Base exception for Supabase-related errors."""

    pass


class ConfigurationError(SupabaseError):
    """Raised when Supabase configuration is invalid."""

    pass


class UploadError(SupabaseError):
    """Raised when file upload fails."""

    pass


class FileNotFoundError(SupabaseError):
    """Raised when a file is not found."""

    pass


class BucketNotFoundError(SupabaseError):
    """Raised when a storage bucket is not found."""

    pass


class InvalidFileError(SupabaseError):
    """Raised when file validation fails."""

    pass
