"""Custom domain exceptions."""


class EcoTraceError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class InvalidTransitionError(EcoTraceError):
    def __init__(self, from_status: str, to_status: str):
        super().__init__(
            f"Invalid status transition from '{from_status}' to '{to_status}'.",
            status_code=409,
        )


class ConflictError(EcoTraceError):
    def __init__(self, message: str):
        super().__init__(message, status_code=409)
