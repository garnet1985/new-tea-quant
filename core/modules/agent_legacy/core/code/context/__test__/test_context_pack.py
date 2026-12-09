"""分层 context 打包：digest / 工具清扫。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.context import context_pack as cp


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions" / "default"
    root.mkdir(parents=True)

    def _dir(session_id: str = "default") -> Path:
        path = tmp_path / "sessions" / str(session_id or "default")
        path.mkdir(parents=True, exist_ok=True)
        (path / "archive").mkdir(exist_ok=True)
        return path

    monkeypatch.setattr(cp, "session_directory", _dir)
    import core.modules.agent_legacy.core.code.memory.session_store as store

    monkeypatch.setattr(store, "session_directory", _dir)
    return root


def _write_transcript(session_dir: Path, n: int) -> None:
    path = session_dir / "transcript.jsonl"
    lines = []
    for i in range(n):
        lines.append(
            json.dumps(
                {"user": f"问题{i} " + ("详" * 40), "reply": f"回答{i} " + ("结" * 50)},
                ensure_ascii=False,
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_build_session_memory_digest_and_verbatim(session_dir: Path) -> None:
    _write_transcript(session_dir, 10)
    mem = cp.build_session_memory("default", verbatim_turns=2, digest_turns=8)
    assert mem
    assert mem[0]["role"] == "system"
    assert "更早对话摘要" in mem[0]["content"] or "会话压缩摘要" in mem[0]["content"]
    # 2 turns → up to 4 messages after digest system
    roles = [m["role"] for m in mem[1:]]
    assert roles.count("user") == 2
    assert roles.count("assistant") == 2
    assert "问题8" in mem[-2]["content"] or "问题9" in "".join(
        m["content"] for m in mem if m["role"] == "user"
    )


def test_llm_summary_preferred_over_extractive(session_dir: Path) -> None:
    _write_transcript(session_dir, 8)
    cp.save_compact_summary("default", "用户要测均线策略，待确认回测计划。")
    mem = cp.build_session_memory("default", verbatim_turns=2, digest_turns=8)
    assert mem[0]["role"] == "system"
    assert "均线策略" in mem[0]["content"]
    assert "更早对话摘要（抽取）" not in mem[0]["content"]


def test_compact_working_keeps_last_tool_pairs() -> None:
    messages = [{"role": "system", "content": "sys"}]
    messages.append({"role": "user", "content": "帮我建策略"})
    for i in range(6):
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps({"tool": f"t{i}", "arguments": {}}, ensure_ascii=False),
            }
        )
        messages.append(
            {
                "role": "user",
                "content": "工具结果：\n" + json.dumps({"ok": True, "n": i}),
            }
        )
    out = cp.compact_working_messages(messages, keep_tool_pairs=2)
    assert out[0]["content"] == "sys"
    assert out[1]["content"] == "帮我建策略"
    assert any(str(m.get("content") or "").startswith("已完成工具：") for m in out)
    # last two pairs kept → 4 messages + maybe done note
    tool_results = [
        m for m in out if str(m.get("content") or "").startswith("工具结果：")
    ]
    assert len(tool_results) == 2


def test_build_tried_board() -> None:
    board = cp.build_tried_board(
        {"list_dir|{\"path\":\"strategies\"}": "path=strategies count=2"},
        max_items=12,
    )
    assert board is not None
    assert board["role"] == "user"
    assert board["content"].startswith("本轮已试工具：")
    assert "list_dir" in board["content"]
    assert "path=strategies" in board["content"]
    stripped = cp.strip_tried_board(
        [{"role": "user", "content": "真问题"}, board, {"role": "assistant", "content": "{}"}]
    )
    assert len(stripped) == 2
    assert stripped[0]["content"] == "真问题"


def test_compact_dropped_note_keeps_list_dir_digest() -> None:
    messages = [{"role": "system", "content": "sys"}]
    messages.append({"role": "user", "content": "看看有哪些策略"})
    for i in range(4):
        path = "strategies" if i == 0 else f"strategies/s{i}"
        entries = [
            {"name": "demo", "kind": "dir", "path": f"{path}/demo"},
            {"name": "chase_heat", "kind": "dir", "path": f"{path}/chase_heat"},
        ]
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps(
                    {"tool": "list_dir", "arguments": {"path": path}},
                    ensure_ascii=False,
                ),
            }
        )
        messages.append(
            {
                "role": "user",
                "content": "工具结果：\n"
                + json.dumps(
                    {
                        "ok": True,
                        "path": path,
                        "count": 2,
                        "entries": entries,
                    },
                    ensure_ascii=False,
                ),
            }
        )
    out = cp.compact_working_messages(messages, keep_tool_pairs=1)
    notes = [
        str(m.get("content") or "")
        for m in out
        if str(m.get("content") or "").startswith("已完成工具：")
    ]
    assert notes
    note = notes[0]
    assert "path=strategies" in note
    assert "count=2" in note
    assert "demo/" in note or "chase_heat/" in note
    assert "search_files" in note
    assert "勿重复无意义调用" not in note


def test_clip_tool_result() -> None:
    big = "工具结果：\n" + ("x" * 20_000)
    clipped = cp.clip_tool_result_content(big)
    assert len(clipped) < len(big)
    assert "截断" in clipped


def test_clip_tool_result_slims_json_fat_fields() -> None:
    payload = {
        "ok": True,
        "path": "strategies/demo/strategy.py",
        "content": "A" * 5_000,
        "opportunities": [{"id": i} for i in range(20)],
    }
    body = "工具结果：\n" + json.dumps(payload, ensure_ascii=False)
    clipped = cp.clip_tool_result_content(body)
    assert len(clipped) < len(body)
    assert "AAAA" in clipped  # 仍保留开头
    assert "opportunities_truncated" in clipped or "截断" in clipped
    # 不应把 20 条机会整表塞进观察
    assert clipped.count('"id"') <= 10


def test_compact_default_keeps_two_pairs() -> None:
    messages = [{"role": "system", "content": "sys"}, {"role": "user", "content": "帮我建策略"}]
    for i in range(4):
        messages.append(
            {
                "role": "assistant",
                "content": json.dumps({"tool": f"t{i}", "arguments": {}}, ensure_ascii=False),
            }
        )
        messages.append(
            {
                "role": "user",
                "content": "工具结果：\n" + json.dumps({"ok": True, "n": i}),
            }
        )
    out = cp.compact_working_messages(messages)
    tool_results = [
        m for m in out if str(m.get("content") or "").startswith("工具结果：")
    ]
    assert len(tool_results) == 2


def test_messages_over_budget() -> None:
    small = [{"role": "user", "content": "hi"}]
    assert cp.messages_over_budget(small, msg_threshold=28, char_threshold=60_000) is False
    many = [{"role": "user", "content": f"u{i}"} for i in range(30)]
    assert cp.messages_over_budget(many, msg_threshold=28, char_threshold=60_000) is True


def test_should_llm_compact(session_dir: Path) -> None:
    assert cp.should_llm_compact("default") is False
    _write_transcript(session_dir, 8)
    assert cp.should_llm_compact("default") is True
    cp.save_compact_summary("default", "已有摘要")
    # 8 turns, verbatim 3 → older 5; DIGEST_TURNS=12 → not > 12
    assert cp.should_llm_compact("default") is False
    assert cp.should_llm_compact("default", force=True) is True
