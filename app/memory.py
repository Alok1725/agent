"""Conversation memory in Postgres, so chats and paused tickets survive a restart.

LangGraph's PostgresSaver stores each conversation's state (messages, a paused ticket)
in three tables. Its async twin needs psycopg's async mode, which refuses Windows'
default event loop; and that loop is the one the MCP client needs to start the employee
server. So we use the plain PostgresSaver and give it async methods that run its normal
ones in a worker thread. It works the same on Windows and Linux.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import ChannelVersions, Checkpoint, CheckpointMetadata, CheckpointTuple
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

CHECKPOINT_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


def create_checkpoint_tables(owner_url: str) -> None:
    """Run once, as the owner: the app's own login may not create tables."""
    # PostgresSaver needs autocommit (some of its index steps can't run in a transaction)
    # and rows as dictionaries.
    with psycopg.connect(owner_url, autocommit=True, row_factory=dict_row) as conn:
        PostgresSaver(conn).setup()


class ThreadedPostgresSaver(PostgresSaver):
    """PostgresSaver with async methods that run the sync ones in a worker thread."""

    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        return await asyncio.to_thread(self.get_tuple, config)

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        found = await asyncio.to_thread(
            lambda: list(self.list(config, filter=filter, before=before, limit=limit))
        )
        for item in found:
            yield item

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        return await asyncio.to_thread(self.put, config, checkpoint, metadata, new_versions)

    async def aput_writes(
        self, config: RunnableConfig, writes: Sequence[tuple[str, Any]], task_id: str, task_path: str = ""
    ) -> None:
        await asyncio.to_thread(self.put_writes, config, writes, task_id, task_path)

    async def adelete_thread(self, thread_id: str) -> None:
        await asyncio.to_thread(self.delete_thread, thread_id)


@contextmanager
def open_memory(database_url: str) -> Iterator[ThreadedPostgresSaver]:
    """Use the memory's own login: it can read and write these three tables only."""
    with ConnectionPool(
        database_url,
        min_size=1,
        max_size=4,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0},
        open=True,
    ) as pool:
        yield ThreadedPostgresSaver(pool)
