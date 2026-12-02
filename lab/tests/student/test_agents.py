from __future__ import annotations

from pathlib import Path

from agent_advanced import AdvancedAgent
from agent_baseline import BaselineAgent
from config import load_config


def make_config(tmp_path: Path):
    """TODO CP5: build an isolated config for tests."""

    # Hint:
    # - point `state_dir` into tmp_path
    # - reduce compact threshold so compaction happens quickly in tests
    from dataclasses import replace

    config = load_config(tmp_path)
    return replace(
        config,
        state_dir=tmp_path / "state",
        compact_threshold_tokens=100,
        compact_keep_messages=2,
        live_mode=False,
    )


def test_user_markdown_read_write_edit(tmp_path: Path) -> None:
    """TODO CP5: verify `User.md` can be created, updated, and edited."""

    from memory_store import UserProfileStore

    store = UserProfileStore(tmp_path / "profiles")
    assert store.read_text("reader-a") == ""
    original = "# Hồ sơ\r\n- Nơi ở: Bến Tre\r\n- Quê: Bến Tre\r\n"
    path = store.write_text("reader-a", original)
    other_path = store.write_text("Reader-a", "Hồ sơ độc lập")
    assert path.name == "User.md"
    assert path != other_path
    assert store.edit_text("reader-a", "Bến Tre", "Tuy Hòa")
    assert not store.edit_text("reader-a", "Quảng Ngãi", "Vinh")
    updated = original.replace("Bến Tre", "Tuy Hòa", 1)
    assert UserProfileStore(store.root_dir).read_text("reader-a") == updated
    assert store.read_text("Reader-a") == "Hồ sơ độc lập"
    assert store.file_size("reader-a") == len(updated.encode("utf-8"))


def test_compact_trigger(tmp_path: Path) -> None:
    """TODO CP5: verify long threads trigger compaction."""

    from memory_store import CompactMemoryManager, estimate_tokens, summarize_messages

    config = make_config(tmp_path)
    manager = CompactMemoryManager(config.compact_threshold_tokens, config.compact_keep_messages)
    turns = ["Tôi tên là Khánh Linh."] + [
        f"Bản ghi {index}. " + "Nhóm đang cập nhật tài liệu cho đợt bàn giao. " * 14
        for index in range(8)
    ]
    for turn in turns:
        manager.append("original", "user", turn)
    manager.append("separate", "user", "Một cuộc trò chuyện độc lập.")

    context = manager.context("original")
    assert context["compactions"] >= 2
    assert "Khánh Linh" in context["summary"]
    assert context["messages"] == [{"role": "user", "content": turn} for turn in turns[-2:]]
    assert estimate_tokens(context["summary"]) < sum(estimate_tokens(turn) for turn in turns[:-2])
    assert manager.compaction_count("separate") == 0
    content = "Chào bạn. Kho lưu trữ cần sao lưu vào thứ Sáu trước khi chuyển máy chủ."
    assert "sao lưu vào thứ Sáu" in summarize_messages([{"role": "user", "content": content}])


def test_cross_session_recall(tmp_path: Path) -> None:
    """TODO CP5: verify advanced remembers across sessions and baseline does not."""

    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)
    introduction = "Tôi tên là Khánh Linh. Tôi đang sống ở Tuy Hòa."
    question = "Tên tôi và nơi ở hiện tại là gì?"
    baseline.reply("reader-a", "learn", introduction)
    assert "Khánh Linh" in baseline.reply("reader-a", "learn", question)["response"]
    assert "Khánh Linh" not in baseline.reply("reader-a", "fresh", question)["response"]
    assert "Khánh Linh" not in baseline.reply("reader-b", "learn", question)["response"]
    assert not list(config.state_dir.rglob("User.md"))

    advanced.reply("reader-a", "learn", introduction)
    advanced.reply("reader-b", "learn", "Tôi tên là Hải Nam. Tôi ở Bến Tre.")
    advanced.reply("reader-a", "learn", "Tôi không còn ở Tuy Hòa. Tôi chuyển vào Phan Rang sống rồi.")
    advanced.reply("reader-a", "learn", "Tôi đang làm tại Đà Lạt với vai trò biên tập viên.")
    advanced.reply("reader-a", "learn", "Từ tháng sau, tôi làm ở Vinh với vai trò quản lý nội dung.")
    advanced.reply("reader-a", "learn", "Tôi thích ăn bánh xèo và uống nước mía.")
    advanced.reply("reader-a", "learn", "Đừng giải thích dài dòng, cứ đi thẳng vào trọng tâm.")
    advanced.reply("reader-a", "learn", "Tôi có sống ở Bến Tre không?")
    advanced.reply("reader-a", "learn", "Tôi đang ở Vũng Tàu để họp.")
    advanced.reply("reader-a", "learn", "Tôi tên gì")
    restarted = AdvancedAgent(config, force_offline=True)
    answer = restarted.reply("reader-a", "fresh", question)["response"]
    assert "Khánh Linh" in answer
    assert "Phan Rang" in answer
    assert all(value not in answer for value in ("Tuy Hòa", "Hải Nam", "Bến Tre", "Vũng Tàu", "Đà Lạt"))
    answer = restarted.reply(
        "reader-a", "preferences", "Nghề hiện tại, món ăn, đồ uống và phong cách trả lời của tôi là gì?"
    )["response"]
    assert "Nghề nghiệp hiện tại: biên tập viên" in answer
    assert "Đồ uống yêu thích: nước mía" in answer
    assert "Món ăn yêu thích: bánh xèo" in answer
    assert "đi thẳng vào trọng tâm" in answer
    assert "quản lý nội dung" not in answer


def test_compact_reduces_prompt_load_on_long_thread(tmp_path: Path) -> None:
    """TODO CP5: compare prompt load of baseline vs advanced on a long thread."""

    from memory_store import estimate_tokens

    config = make_config(tmp_path)
    baseline = BaselineAgent(config, force_offline=True)
    advanced = AdvancedAgent(config, force_offline=True)
    messages = ["Mình tên là Nhật Minh."] + [
        f"Lượt {index}. " + "Đây là phần mô tả dài về quy trình bàn giao tài liệu. " * 12
        for index in range(12)
    ]
    for agent in (baseline, advanced):
        prompt_total = 0
        conversation_total = 0
        for message in messages:
            result = agent.reply("reader", "long", message)
            prompt_total += result["prompt_tokens"]
            conversation_total += estimate_tokens(message) + estimate_tokens(result["response"])
        assert agent.prompt_token_usage("long") == prompt_total
        assert agent.token_usage("long") == conversation_total

    assert baseline.compaction_count("long") == 0
    assert advanced.compaction_count("long") > 0
    assert 0 < advanced.prompt_token_usage("long") < baseline.prompt_token_usage("long")
