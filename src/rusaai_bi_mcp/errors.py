"""Galat domain dengan kode stabil untuk envelope JSON-RPC."""


class ToolError(Exception):
    """Galat yang aman ditampilkan ke pemanggil tool."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class UnknownToolError(ToolError):
    def __init__(self, name: str) -> None:
        super().__init__("unknown_tool", f"tool tidak dikenal: {name}")


class ToolNotImplementedError(ToolError):
    def __init__(self, name: str) -> None:
        super().__init__(
            "tool_not_implemented",
            f"tool {name} terdaftar di katalog P0 tetapi belum diimplementasikan",
        )
