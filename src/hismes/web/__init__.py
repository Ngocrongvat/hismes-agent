"""Web dashboard — stdlib http.server, SPA + JSON API + chat."""

from .server import serve, make_handler, DEFAULT_PORT

__all__ = ["serve", "make_handler", "DEFAULT_PORT"]
