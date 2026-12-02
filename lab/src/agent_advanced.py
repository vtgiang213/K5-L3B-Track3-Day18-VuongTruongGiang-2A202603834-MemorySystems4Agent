from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config import LabConfig, load_config
from memory_store import CompactMemoryManager, UserProfileStore, estimate_tokens, extract_profile_updates
from model_provider import build_chat_model


@dataclass
class AgentContext:
    user_id: str
    memory_path: str


class AdvancedAgent:
    """TODO CP3: implement Agent B / Advanced Agent.

    Required memory layers:
    1. within-session memory
    2. persistent `User.md`
    3. compact memory for long threads
    """

    def __init__(self, config: LabConfig | None = None, force_offline: bool = False) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.profile_store = UserProfileStore(self.config.state_dir / "profiles")
        self.compact_memory = CompactMemoryManager(
            threshold_tokens=self.config.compact_threshold_tokens,
            keep_messages=self.config.compact_keep_messages,
        )
        self.thread_tokens: dict[str, int] = {}
        self.thread_prompt_tokens: dict[str, int] = {}

        # (Tuỳ chọn, bonus) bật live mode khi config cho phép, ví dụ:
        # if not force_offline and self.config.live_mode:
        #     self.langchain_agent = self._maybe_build_langchain_agent()
        self.langchain_agent = None

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        """TODO CP3: route between offline mode and live mode.

        Return contract (dùng chung cho benchmark và chấm tự động):
        - trả về `dict` có ít nhất key `"response"` (str): câu trả lời của agent
        - có thể thêm key khác, ví dụ `"prompt_tokens"`, `"mode"`
        """

        return self._reply_offline(user_id, f"{thread_id!r}:{user_id}", message)

    def token_usage(self, thread_id: str) -> int:
        prefix = f"{thread_id!r}:"
        return sum(value for key, value in self.thread_tokens.items() if key.startswith(prefix))

    def prompt_token_usage(self, thread_id: str) -> int:
        prefix = f"{thread_id!r}:"
        return sum(value for key, value in self.thread_prompt_tokens.items() if key.startswith(prefix))

    def memory_file_size(self, user_id: str) -> int:
        return self.profile_store.file_size(user_id)

    def compaction_count(self, thread_id: str) -> int:
        prefix = f"{thread_id!r}:"
        return sum(
            self.compact_memory.compaction_count(key)
            for key in self.compact_memory.state
            if key.startswith(prefix)
        )

    def _reply_offline(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        """TODO CP3: implement the deterministic advanced path.

        Pseudocode:
        1. Extract stable profile facts from the incoming message.
        2. Persist those facts into `User.md`.
        3. Append the message into compact memory.
        4. Estimate prompt-context load from `User.md` + summary + recent messages.
        5. Generate a response that can answer long-term recall questions.
        6. Append the assistant reply and update token counters.
        """

        updates = extract_profile_updates(message)
        if updates:
            profile = self.profile_store.read_text(user_id)
            lines = profile.splitlines() if profile else ["# User profile", ""]
            original_lines = lines.copy()
            for key, value in updates.items():
                prefix = f"- {key}: "
                stored_line = f"{prefix}{value}"
                indices = [index for index, line in enumerate(lines) if line.startswith(prefix)]
                if indices:
                    lines[indices[0]] = stored_line
                    for index in reversed(indices[1:]):
                        del lines[index]
                else:
                    lines.append(stored_line)
            if lines != original_lines:
                self.profile_store.write_text(user_id, "\n".join(lines) + "\n")

        # The current user message must appear in full in every measured prompt.
        self.compact_memory.keep_messages = max(1, self.compact_memory.keep_messages)
        self.compact_memory.append(thread_id, "user", message)
        prompt_tokens = self._estimate_prompt_context_tokens(user_id, thread_id)
        answer = self._offline_response(user_id, thread_id, message)
        self.compact_memory.append(thread_id, "assistant", answer)

        self.thread_tokens[thread_id] = (
            self.thread_tokens.get(thread_id, 0) + estimate_tokens(message) + estimate_tokens(answer)
        )
        self.thread_prompt_tokens[thread_id] = self.thread_prompt_tokens.get(thread_id, 0) + prompt_tokens
        return {"response": answer, "prompt_tokens": prompt_tokens, "mode": "offline"}

    def _estimate_prompt_context_tokens(self, user_id: str, thread_id: str) -> int:
        """TODO CP3: estimate the context carried into one turn.

        Hint:
        - Include `User.md`
        - Include compact summary text
        - Include recent kept messages
        """

        context = self.compact_memory.context(thread_id)
        return (
            estimate_tokens(self.profile_store.read_text(user_id))
            + estimate_tokens(context["summary"])
            + sum(estimate_tokens(item["content"]) for item in context["messages"])
        )

    def _offline_response(self, user_id: str, thread_id: str, message: str) -> str:
        """TODO CP3: return a deterministic answer using persisted memory.

        Make sure the advanced agent can answer questions like:
        - "Mình tên gì?"
        - "Hiện tại mình làm nghề gì?"
        - "Nhắc lại style trả lời mình thích"
        - questions in the long stress dataset
        """

        import json
        import re

        from memory_store import PROFILE_FIELDS
        from vi_text import normalize_text

        query = normalize_text(message).casefold()
        if "?" not in query and not re.search(r"\b(?:nhắc lại|nhớ lại|tóm tắt|gì|ở đâu|thế nào)\b", query):
            return "Mình đã ghi nhận nội dung bạn vừa nói."

        context = self.compact_memory.context(thread_id)
        summary = json.loads(context["summary"]) if context["summary"] else {"facts": {}, "notes": []}
        facts = dict(summary["facts"])
        for item in context["messages"]:
            if item["role"] == "user":
                facts.update(extract_profile_updates(item["content"]))
        for line in self.profile_store.read_text(user_id).splitlines():
            field, separator, value = line.removeprefix("- ").partition(": ")
            if separator and line.startswith("- ") and field in PROFILE_FIELDS and value.strip():
                facts[field] = value

        intents = {
            "name": r"\btên\b|\blà ai\b",
            "location": r"\b(?:ở đâu|nơi ở|sống ở|sống tại|đang sống|đang ở|hiện ở|còn ở)\b",
            "profession": r"\b(?:nghề|công việc|làm gì)\b",
            "response_style": r"\b(?:style|kiểu trả lời|cách trả lời|cách trình bày)\b",
            "interests": r"\b(?:mối quan tâm|sở thích|quan tâm)\b",
            "favorite_drink": r"\b(?:đồ uống|thức uống|uống gì)\b",
            "favorite_food": r"\b(?:món ăn|đồ ăn|ăn gì)\b",
            "pet": r"\b(?:nuôi|thú cưng)\b",
        }
        requested = [key for key, pattern in intents.items() if re.search(pattern, query)]
        if not requested and re.search(r"\b(?:đã nói|chủ đề|bối cảnh|hội thoại)\b", query):
            notes = summary["notes"]
            if notes:
                return "\n".join(f"- {note}" for note in notes)
        if not requested and re.search(r"\b(?:về mình|về tôi|về tớ)\b", query):
            requested = list(PROFILE_FIELDS)

        answer = [f"- {PROFILE_FIELDS[key]}: {facts[key]}" for key in requested if key in facts]
        return "\n".join(answer) if answer else "Mình chưa có thông tin đó."

    def _maybe_build_langchain_agent(self):
        """TUỲ CHỌN (bonus live mode) — bỏ qua được nếu chỉ làm offline.

        Wire a live agent with tools and compact middleware.

        High-level design:
        - `build_chat_model(self.config.model)` for the selected provider
        - `InMemorySaver` for short-term thread state
        - tool to read `User.md`
        - tool to write/edit `User.md`
        - dynamic prompt that injects profile memory
        - summarization middleware for long threads
        """

        raise NotImplementedError
