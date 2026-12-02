from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from config import LabConfig, load_config
from memory_store import estimate_tokens
from model_provider import build_chat_model


@dataclass
class SessionState:
    messages: list[dict[str, str]] = field(default_factory=list)
    token_usage: int = 0
    prompt_tokens_processed: int = 0


class BaselineAgent:
    """TODO CP2: implement Agent A.

    Requirements:
    - Within-session memory only
    - No persistent `User.md`
    - Should forget long-term facts across new threads
    """

    def __init__(self, config: LabConfig | None = None, force_offline: bool = False) -> None:
        self.config = config or load_config()
        self.force_offline = force_offline
        self.sessions: dict[str, SessionState] = {}

        # (Tuỳ chọn, bonus) bật live mode khi config cho phép, ví dụ:
        # if not force_offline and self.config.live_mode:
        #     self.langchain_agent = self._maybe_build_langchain_agent()
        self.langchain_agent = None

    def reply(self, user_id: str, thread_id: str, message: str) -> dict[str, Any]:
        """TODO CP2: return the agent response and token accounting.

        Pseudocode:
        - If a live agent exists, call the live path.
        - Otherwise use a deterministic offline path.

        Return contract (dùng chung cho benchmark và chấm tự động):
        - trả về `dict` có ít nhất key `"response"` (str): câu trả lời của agent
        - có thể thêm key khác, ví dụ `"prompt_tokens"`, `"mode"`
        """

        return self._reply_offline(f"{thread_id!r}:{user_id}", message)

    def token_usage(self, thread_id: str) -> int:
        # TODO CP2: return cumulative agent token count for one thread.
        prefix = f"{thread_id!r}:"
        return sum(session.token_usage for key, session in self.sessions.items() if key.startswith(prefix))

    def prompt_token_usage(self, thread_id: str) -> int:
        # TODO CP2: estimate how much prompt context this baseline kept processing.
        prefix = f"{thread_id!r}:"
        return sum(
            session.prompt_tokens_processed for key, session in self.sessions.items() if key.startswith(prefix)
        )

    def compaction_count(self, thread_id: str) -> int:
        # Baseline has no compact memory.
        return 0

    def memory_file_size(self, user_id: str) -> int:
        # Baseline has no persistent memory file, so memory growth is always 0.
        return 0

    def _reply_offline(self, thread_id: str, message: str) -> dict[str, Any]:
        """TODO CP2: implement a simple offline behavior.

        Suggested behavior:
        - Store the new user message in the session
        - Generate a short deterministic reply
        - Update token counts
        - Never remember facts across different thread ids
        """

        import re

        from memory_store import PROFILE_FIELDS, extract_profile_updates
        from vi_text import normalize_text

        session = self.sessions.setdefault(thread_id, SessionState())
        query = normalize_text(message).casefold()
        if "?" in query or re.search(r"\b(?:nhắc lại|nhớ lại|tóm tắt|gì|ở đâu|thế nào)\b", query):
            facts: dict[str, str] = {}
            for prior in session.messages:
                if prior["role"] == "user":
                    facts.update(extract_profile_updates(prior["content"]))
            if facts:
                answer = "\n".join(f"- {PROFILE_FIELDS[key]}: {value}" for key, value in facts.items())
            else:
                answer = "Mình chưa có thông tin đó trong cuộc trò chuyện này."
        else:
            answer = "Mình đã ghi nhận nội dung bạn vừa nói."

        session.messages.append({"role": "user", "content": message})
        prompt_tokens = sum(estimate_tokens(item["content"]) for item in session.messages)
        session.messages.append({"role": "assistant", "content": answer})
        session.token_usage += estimate_tokens(message) + estimate_tokens(answer)
        session.prompt_tokens_processed += prompt_tokens
        return {"response": answer, "prompt_tokens": prompt_tokens, "mode": "offline"}

    def _maybe_build_langchain_agent(self):
        """TUỲ CHỌN (bonus live mode) — bỏ qua được nếu chỉ làm offline.

        Optionally wire `create_agent` + `InMemorySaver` here.

        Use `build_chat_model(self.config.model)` so the baseline can run with any supported provider.
        """

        raise NotImplementedError
