from fastapi import status


class AppError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    detail: str = "Application error"

    def __init__(self, detail: str | None = None):
        if detail:
            self.detail = detail
        super().__init__(self.detail)


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Resource not found"


class AlreadyExistsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    detail = "Resource already exists"


class InvalidCredentialsError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Invalid credentials"


class InactiveUserError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    detail = "User account is inactive"


class PermissionDeniedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    detail = "You do not have permission to perform this action"


class UnsupportedFileTypeError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    detail = "Unsupported file type"


class FileTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    detail = "File exceeds the maximum allowed size"


class LLMProviderError(AppError):
    status_code = status.HTTP_502_BAD_GATEWAY
    detail = "The AI provider is currently unavailable. Please try again shortly."


class InvalidModelError(AppError):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Unknown or unsupported model"
