class ApiError(Exception):
    """Rendered as {"error": message} with the given status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message
