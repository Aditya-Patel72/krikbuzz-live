"""Socket.IO handlers package."""
from backend.sockets.match_socket import register_match_socket_handlers
from backend.sockets.chat_socket import register_chat_socket_handlers

__all__ = ["register_match_socket_handlers", "register_chat_socket_handlers"]
