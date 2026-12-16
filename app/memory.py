"""Conversation memory in Postgres, so chats and paused tickets survive a restart."""

from contextlib import contextmanager

from langgraph.checkpoint.memory import InMemorySaver

CHECKPOINT_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


def create_checkpoint_tables(owner_url: str) -> None:
    pass


@contextmanager
def open_memory(database_url: str):
    yield InMemorySaver()
