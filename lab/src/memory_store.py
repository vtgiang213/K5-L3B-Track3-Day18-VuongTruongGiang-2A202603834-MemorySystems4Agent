from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# Schema gợi ý (CHO SẴN): các field mà câu hỏi recall trong `lab/raw-data/` cần tới.
# Không bắt buộc lưu đúng dạng key-value này (lưu câu khẳng định nguyên văn rồi truy xuất
# theo từ khoá cũng được); tách fact thành field có cấu trúc là hướng bonus "Entity extraction".
PROFILE_FIELDS = {
    "name": "Tên",
    "location": "Nơi ở hiện tại",
    "profession": "Nghề nghiệp hiện tại",
    "response_style": "Style trả lời mong muốn",
    "interests": "Mối quan tâm kỹ thuật",
    "favorite_drink": "Đồ uống yêu thích",
    "favorite_food": "Món ăn yêu thích",
    "pet": "Thú cưng",
}


def estimate_tokens(text: str) -> int:
    """TODO CP1: implement a simple token estimator.

    Example idea:
    - Strip whitespace
    - Return 0 for empty text
    - Approximate tokens from character count, e.g. len(text) / 4
    """

    return (len(text.strip()) + 3) // 4


@dataclass
class UserProfileStore:
    """Persistent storage for `User.md`.

    TODO CP1:
    - Map each user id to one markdown file
    - Support read / write / edit operations
    - Optionally expose helpers like `facts()` or `upsert_fact()`
    """

    root_dir: Path

    def path_for(self, user_id: str) -> Path:
        # TODO CP1: slugify or sanitize the user id before building the file path.
        import hashlib

        if not user_id.strip():
            raise ValueError("User ID must not be empty")
        directory = hashlib.sha256(user_id.encode("utf-8")).hexdigest()
        path = self.root_dir / directory / "User.md"
        if path.resolve() != self.root_dir.resolve() / directory / "User.md":
            raise ValueError("Profile path must stay inside the profile directory")
        return path

    def read_text(self, user_id: str) -> str:
        # TODO CP1: return file content or an empty default markdown profile.
        try:
            return self.path_for(user_id).read_bytes().decode("utf-8")
        except FileNotFoundError:
            return ""

    def write_text(self, user_id: str, content: str) -> Path:
        # TODO CP1: write markdown to disk and return the file path.
        from tempfile import NamedTemporaryFile

        path = self.path_for(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = NamedTemporaryFile(dir=path.parent, delete=False)
        temporary_path = Path(temporary.name)
        try:
            with temporary:
                temporary.write(content.encode("utf-8"))
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
        return path

    def edit_text(self, user_id: str, search_text: str, replacement: str) -> bool:
        # TODO CP1: replace one occurrence inside User.md and return whether it changed.
        content = self.read_text(user_id)
        if not search_text or search_text == replacement or search_text not in content:
            return False
        self.write_text(user_id, content.replace(search_text, replacement, 1))
        return True

    def file_size(self, user_id: str) -> int:
        # TODO CP1: return the current file size in bytes.
        try:
            return self.path_for(user_id).stat().st_size
        except FileNotFoundError:
            return 0


def extract_profile_updates(message: str) -> dict[str, str]:
    """TODO CP1: convert raw user text into stable profile facts.

    Field cần nhớ: xem `PROFILE_FIELDS` ở đầu file.

    Không cần viết regex cho mọi cách nói. Hai hướng đều hợp lệ:
    - đơn giản: giữ các câu khẳng định ổn định (bỏ câu hỏi) làm "ghi chú", recall bằng từ khoá
    - có cấu trúc (bonus): tách thành field theo `PROFILE_FIELDS`

    Có thể dùng helper cho sẵn trong `vi_text.py`: `normalize_text()`, `split_sentences()`,
    `find_known_locations()`.

    Pseudocode:
    1. Tách câu, bỏ câu hỏi.
    2. Lấy fact từ câu khẳng định; cẩn thận với đính chính ("không còn...", "giờ chuyển sang...")
       và nhiễu ("chỉ là câu đùa", "chỉ là nơi đi họp").
    3. Return only the facts that are confidently present in the message.
    """

    import re

    from vi_text import split_sentences

    subject = r"(?:mình|tôi|tớ|em)"
    personal_liking = rf"\b{subject}\s+(?:(?:vẫn|rất|cũng)\s+)*(?:thích|mê|chuộng)\s+"
    future = r"\b(?:sắp|sẽ|dự định|dự tính|(?:từ|đến|kể từ)\s+(?:tuần|tháng|năm)\s+(?:sau|tới))\b"
    patterns = {
        "name": rf"(?:\btên\s+{subject}\s+là|\b{subject}\s+tên(?:\s+là)?)\s+",
        "location": (
            rf"(?:\b{subject}\s+(?:(?:hiện(?: tại)?|vẫn|đang|mới|đã)\s+)*"
            r"(?:(?:chuyển sang|chuyển đến)\s+)?(?:sống ở|sống tại|ở)|"
            rf"\b{subject}\s+(?:(?:đã|vừa|mới)\s+)?(?:dọn|chuyển)\s+(?:ra|vào|về|lên|xuống|sang|đến)"
            r"(?=\s+[^,;!?]+?\s+(?:sống|định cư)\b)|"
            r"\bnơi ở(?: hiện tại)?\s+là|\bnơi ở[^,.;!?]{0,35}?\btừ\s+[^,.;!?]+?\s+sang|"
            r"(?:^|(?<=[,;]))\s*(?:hiện(?: tại)?\s+ở|(?:chuyển đến|chuyển sang sống ở)))\s+"
        ),
        "profession": (
            rf"(?:\b{subject}\s+(?:(?:hiện(?: tại)?|vẫn|đang|mới|đã)\s+)*làm(?: việc)?"
            r"\s+(?:ở|tại|cho)\s+[^,;!?]+?\s+(?:với vai trò|trong vai trò|với vị trí)|"
            rf"\b{subject}\s+(?:(?:hiện(?: tại)?|vẫn|đang)\s+)*làm(?: nghề| công việc)?|"
            rf"\bnghề(?: nghiệp)?(?: hiện tại| của {subject})?(?:\s+(?:thì|vẫn|hiện tại))*\s+là|"
            r"(?:^|(?<=[,;]))\s*(?:đang làm|(?:giờ|nay) chuyển sang)|\bvà đang làm)\s+"
        ),
        "response_style": (
            rf"(?:\b{subject}\s+(?:vẫn\s+)?muốn\s+(?:bạn\s+)?(?:câu trả lời|trả lời)"
            r"(?:\s+theo dạng)?|\b(?:style|phong cách) trả lời (?:là|vẫn giữ nguyên:)|\bhãy trả lời|"
            r"\b(?:cứ|hãy)\s+(?=(?:đi thẳng|tập trung|trình bày)\b)|"
            r"\b(?=(?:đừng|tránh|không cần)\s+(?:trả lời|giải thích)\b))\s*"
        ),
        "interests": (
            rf"\b{subject}\s+(?:(?:đang|vẫn|rất)\s+)*(?:quan tâm(?: nhiều)? đến|thích)\s+(?!\s*(?:uống|ăn)\b)"
        ),
        "favorite_drink": (
            rf"(?:\b(?:đồ uống|thức uống) yêu thích(?: của {subject})?\s+là\s+|"
            rf"{personal_liking}(?:ăn\s+[^.;!?]+?\s+và\s+)?uống\s+)"
        ),
        "favorite_food": (
            rf"(?:\b(?:món ăn|đồ ăn) yêu thích(?: của {subject})?\s+là\s+|"
            rf"{personal_liking}(?:uống\s+[^.;!?]+?\s+và\s+)?ăn\s+)"
        ),
        "pet": rf"\b{subject}\s+(?:đang\s+)?nuôi\s+",
    }
    endings = {
        "name": r"[,;:]|\s+và\s+(?:đang|hiện|ở|làm)\b",
        "location": (
            r"[,;:]|\s+(?:sống|định cư|chứ|dù|nhưng|còn|mỗi ngày|trong giai đoạn|từ tuần|để)\b|"
            r"\s+và\s+(?:đang|làm|hiện)\b"
        ),
        "profession": r"[,;:]|\s+(?:cho|tại|ở|nhưng|chứ|và|chưa|nữa|từ xa)\b",
        "response_style": r"[;:]|\s+(?:như mình|khi nói về|hơn là)\b",
        "interests": r"[;:]|\s+(?:vì|hơn là|và cách)\b",
        "favorite_drink": r"[,;]|\s+và\s+ăn\b",
        "favorite_food": r"[,;]|\s+và\s+uống\b",
        "pet": r"[,;]",
    }
    updates: dict[str, str] = {}
    for sentence in split_sentences(message):
        if "?" in sentence or re.search(
            r"\b(?:gì|thế nào|hay không|đúng không|phải không|ở đâu|nhắc lại|nhớ lại)\b",
            sentence, re.IGNORECASE,
        ):
            continue
        for field_name, pattern in patterns.items():
            for match in re.finditer(pattern, sentence, re.IGNORECASE):
                prefix = sentence[:match.start()]
                clause_prefix = re.split(r"[,;:]|\bnhưng\b", prefix, flags=re.IGNORECASE)[-1]
                if re.search(
                    r"\b(?:không|đùa|giả sử|nếu|tạm thời|lúc đầu|trước đây|chỉ là)\b",
                    clause_prefix, re.IGNORECASE,
                ) or re.search(r"\btạm thời\b[^.!?]*:", prefix, re.IGNORECASE):
                    continue
                if field_name in {"location", "profession"} and (
                    re.search(future, clause_prefix, re.IGNORECASE)
                    or re.match(rf"\s*{future}", prefix, re.IGNORECASE)
                ):
                    continue
                tail = sentence[match.end():]
                if field_name == "location" and re.match(
                    r"[^;.!?]*?(?:,\s*)?\b(?:để họp|để đi họp|đi công tác|chỉ là nơi đi họp)\b",
                    tail, re.IGNORECASE,
                ):
                    continue
                if field_name == "profession" and re.match(r"(?:việc|ở|tại|cho|gì|tạm)\b", tail, re.IGNORECASE):
                    continue
                value = re.split(endings[field_name], tail, maxsplit=1, flags=re.IGNORECASE)[0]
                value = value.strip(" .!?,;:\"“”")
                if not value or len(value) > 160 or re.search(
                    r"\b(?:câu đùa|đi họp|công tác|\w+ gì|ở đó|đâu|không đổi)\b",
                    value, re.IGNORECASE,
                ):
                    continue
                if field_name == "location" and re.match(r"(?:đó|đây|nhà|văn phòng)\b", value, re.IGNORECASE):
                    continue
                if field_name == "response_style":
                    if not re.search(
                        r"ngắn|gọn|súc tích|dài dòng|trọng tâm|bullet|ví dụ|trade-off|chi tiết|rõ|cấu trúc|định lượng",
                        value, re.IGNORECASE,
                    ):
                        continue
                updates[field_name] = value
    return updates


def summarize_messages(messages: list[dict[str, str]], max_items: int = 6) -> str:
    """TODO CP1: create a compact summary of older messages.

    This can be heuristic text concatenation first.
    Later, you can replace it with an LLM-based summary if desired.
    """

    import json
    import re
    from textwrap import shorten

    from vi_text import split_sentences

    facts: dict[str, str] = {}
    notes: list[str] = []
    for message in messages:
        if message["role"] == "summary":
            previous = json.loads(message["content"])
            facts.update(previous["facts"])
            notes.extend(previous["notes"])
            continue
        if message["role"] != "user":
            continue
        updates = extract_profile_updates(message["content"])
        facts.update(updates)
        sentences = split_sentences(message["content"])
        statements = [sentence for sentence in sentences if "?" not in sentence]
        if statements and max_items > 0:
            def detail(sentence: str) -> tuple[bool, int]:
                words = set(re.findall(r"\w+", sentence.casefold()))
                return 6 <= len(words) and len(sentence) <= 150, min(len(words), 16)

            sentence = max(statements, key=detail)
            note = shorten(sentence, width=150, placeholder="…")
            if note not in notes:
                notes.append(note)
    return json.dumps(
        {"facts": facts, "notes": notes[-max_items:] if max_items > 0 else []},
        ensure_ascii=False,
    ) if facts or notes else ""


@dataclass
class CompactMemoryManager:
    """TODO CP1: implement compact memory for long threads.

    Goal:
    - Keep recent messages in full
    - When the thread grows too large, move older content into a summary
    - Track how many compactions happened for benchmarking
    """

    threshold_tokens: int
    keep_messages: int
    state: dict[str, dict[str, object]] = field(default_factory=dict)

    def append(self, thread_id: str, role: str, content: str) -> None:
        # TODO CP1:
        # 1. create thread state if missing
        # 2. append the new message
        # 3. trigger compaction if needed
        state = self.state.setdefault(thread_id, {"messages": [], "summary": "", "compactions": 0})
        messages = state["messages"]
        messages.append({"role": role, "content": content})
        keep = max(0, self.keep_messages)
        if len(messages) <= keep:
            return
        tokens = estimate_tokens(state["summary"]) + sum(
            estimate_tokens(message["content"]) for message in messages
        )
        if tokens <= self.threshold_tokens:
            return

        cut = len(messages) - keep
        older = messages[:cut]
        if state["summary"]:
            older.insert(0, {"role": "summary", "content": state["summary"]})
        state["summary"] = summarize_messages(older)
        state["messages"] = messages[cut:]
        state["compactions"] += 1

    def context(self, thread_id: str) -> dict[str, object]:
        # TODO CP1: return per-thread state with keys like messages, summary, compactions.
        state = self.state.get(thread_id, {"messages": [], "summary": "", "compactions": 0})
        return {
            "messages": [message.copy() for message in state["messages"]],
            "summary": state["summary"],
            "compactions": state["compactions"],
        }

    def compaction_count(self, thread_id: str) -> int:
        # TODO CP1: return number of compactions for this thread.
        state = self.state.get(thread_id)
        return state["compactions"] if state else 0
