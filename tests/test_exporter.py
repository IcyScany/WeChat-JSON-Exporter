from __future__ import annotations

import json
from datetime import datetime
from unittest.mock import Mock

from wechat_json_exporter.ui import ExportWorker
from pathlib import Path

from wechat_json_exporter.exporter import export_json
from wechat_json_exporter.models import Conversation, ConversationKind, Message, MessageType


class FakeSource:
    def __init__(self) -> None:
        self.conversation = Conversation("friend", "朋友", ConversationKind.DIRECT)

    def list_conversations(self) -> list[Conversation]:
        return [self.conversation]

    def get_messages(
        self,
        conversation_id: str,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> list[Message]:
        messages = [
            Message(
                id="m1",
                conversation_id="friend",
                sender="朋友",
                timestamp=datetime(2026, 8, 21, 10),
                type=MessageType.TEXT,
                content="你好",
            ),
            Message(
                id="m2",
                conversation_id="friend",
                sender="朋友",
                timestamp=datetime(2026, 8, 22, 10),
                type=MessageType.TEXT,
                content="再见",
            ),
        ]
        return [
            message
            for message in messages
            if (start is None or message.timestamp >= start)
            and (end is None or message.timestamp <= end)
        ]


def test_export_json_only(tmp_path: Path) -> None:
    output = tmp_path / "chat.json"
    output, count = export_json(
        FakeSource(),
        "friend",
        output,
        datetime(2026, 8, 21),
        datetime(2026, 8, 21, 23, 59),
    )

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert count == 1
    assert payload["conversations"][0]["messages"][0]["content"] == "你好"


def test_export_worker_keeps_qthread_start_callable(tmp_path: Path) -> None:
    start = datetime(2026, 8, 21)
    end = datetime(2026, 8, 22)
    worker = ExportWorker(Mock(), "friend", tmp_path / "chat.json", start, end)

    assert callable(worker.start)
    assert worker.start_at == start
    assert worker.end_at == end
