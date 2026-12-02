# Báo cáo cá nhân — Day18 Track3: Memory Systems for AI Agent

## Thông tin và cách tái hiện

- **Họ và tên** Vương Trường Giang
- **MSSV** 2A202603834
- **Repo** [Repo cá nhân theo Git remote](https://github.com/vtgiang213/K5-L3B-Track3-Day18-VuongTruongGiang-2A202603834-MemorySystems4Agent)
- **Phiên bản đã chạy** Commit `b15f5e4f6adc749297e9ca0c343db261fc5137ec` lưu code CP1–CP5, test và ba log kiểm chứng.
- **Môi trường** Python 3.11.9, Windows build 26200, PowerShell và pytest 8.4.2 trong `.venv`. Core và benchmark chạy offline.

Chạy từ thư mục gốc. Mỗi lần gọi pytest dùng một thư mục tạm riêng trong `.pytest_cache` để tránh lỗi quyền ở thư mục tạm mặc định của Windows.

```powershell
$labPython = '.\.venv\Scripts\python.exe'
& $labPython -m pip install -r lab/config/requirements.txt
& $labPython lab/tools/check_frozen.py
New-Item -ItemType Directory -Path .pytest_cache -Force | Out-Null
$labRun = [guid]::NewGuid().ToString('N').Substring(0, 12)
& $labPython lab/tools/test_lab.py lab/tests/autograder -q --basetemp ".pytest_cache/core-$labRun"
& $labPython lab/tools/test_lab.py lab/tests/student -q --basetemp ".pytest_cache/student-$labRun"
& $labPython lab/src/benchmark.py
& $labPython lab/src/benchmark.py
& $labPython lab/tools/test_lab.py -q --basetemp ".pytest_cache/all-$labRun"
```

## Thiết kế CP1–CP3

- **Bộ nhớ ngắn hạn** `BaselineAgent._reply_offline()` giữ lịch sử đầy đủ trong RAM theo cặp thread và người dùng, rồi tìm dữ kiện đã nói trong lịch sử khi được hỏi. Advanced giữ tin nhắn gần nhất theo cùng cách phân vùng. Hai người dùng đặt cùng ID thread vẫn có hai lịch sử riêng. [Baseline](../../lab/src/agent_baseline.py) · [Advanced](../../lab/src/agent_advanced.py)
- **Hồ sơ bền vững** `UserProfileStore` tạo một thư mục theo SHA-256 của ID người dùng và kiểm tra đường dẫn sau khi resolve để tránh thoát root hoặc trỏ nhầm sang hồ sơ khác. `User.md` dùng UTF-8 và lưu mỗi trường dưới dạng `- field: value`. Khi ghi, store tạo file tạm cùng thư mục rồi thay file đích. `edit_text()` thay lần xuất hiện đầu tiên của chuỗi tìm. [Memory store](../../lab/src/memory_store.py)
- **Bộ nhớ nén** `CompactMemoryManager.append()` cộng token ước lượng của summary và các tin nhắn đang giữ. Khi vượt ngưỡng và có phần lịch sử cũ để nén, manager giữ nguyên thứ tự các tin nhắn gần nhất, đưa phần cũ vào summary và tăng bộ đếm của thread. Summary hợp nhất các trường dữ kiện với summary lần trước, chọn câu trần thuật giàu nội dung từ mỗi tin nhắn cũ và giữ tối đa sáu ghi chú, mỗi ghi chú tối đa 150 ký tự. [Memory store](../../lab/src/memory_store.py)
- **Đính chính và nhiễu** `extract_profile_updates()` chuẩn hóa và tách câu tiếng Việt, lọc câu hỏi, mệnh đề phủ định, câu đùa và các mẫu đi họp hoặc công tác. Các câu nói về nhà ở, địa điểm làm việc và chức danh được xét riêng. Với nơi ở và nghề, mẫu có mốc tương lai được bỏ qua để giữ dữ kiện hiện tại. Câu nêu sở thích ăn và uống có thể cập nhật cả hai trường. Yêu cầu về cách trả lời giữ nguyên cách diễn đạt đã trích. Khi có đính chính, `AdvancedAgent._reply_offline()` thay giá trị của trường tương ứng trong hồ sơ. Khi trả lời, Advanced ưu tiên hồ sơ hiện tại để summary của thread cũ không lấn át dữ kiện đã cập nhật. [Memory store](../../lab/src/memory_store.py) · [Advanced](../../lab/src/agent_advanced.py)
- **Ước lượng token** `estimate_tokens()` bỏ khoảng trắng ở hai đầu rồi tính `ceil(số ký tự / 4)`. Cả hai agent dùng cùng công thức và trả 0 cho chuỗi rỗng. [Memory store](../../lab/src/memory_store.py)

## Hai bảng benchmark CP4

### Standard · 10 hội thoại, 101 lượt, 14 câu recall

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2934 | 13169 | 0.0000 | 0.0000 | 0 | 0 |
| Advanced | 2953 | 19704 | 0.9286 | 4.7143 | 275 | 0 |

### Long-Context Stress · 1 hội thoại, 16 lượt, 3 câu recall

| Agent | Agent tokens only | Prompt tokens processed | Cross-session recall | Response quality | Memory growth (bytes) | Compactions |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 2790 | 22714 | 0.0000 | 0.0000 | 0 | 0 |
| Advanced | 2695 | 8708 | 1.0000 | 5.0000 | 239 | 12 |

- **Recall** Chuẩn hóa NFC và dùng `casefold()` cho câu trả lời và chuỗi kỳ vọng. Mỗi câu đạt 1 điểm nếu đủ mọi chuỗi, 0,5 nếu khớp một phần, 0 nếu không khớp hoặc danh sách kỳ vọng rỗng. Bảng ghi trung bình theo số câu recall.
- **Quality** Mỗi câu lấy `4 × điểm recall`, cộng 1 nếu có ít nhất một chuỗi khớp và câu trả lời sau khi bỏ khoảng trắng ở hai đầu dài tối đa 300 ký tự. Bảng ghi trung bình trên cùng các câu recall, thuộc khoảng 0–5.
- **Token và compaction** Agent tokens cộng user và assistant mỗi lượt một lần. Prompt tokens tính lịch sử được dùng ở từng lượt. Với Advanced, prompt gồm hồ sơ, summary và các tin gần nhất, trong đó tin nhắn hiện tại nằm trong phần tin nhắn gần nhất đúng một lần. Tổng token và số lần compact đều gồm thread nhập liệu và thread recall.
- **State và tính lặp lại** Mỗi suite nhận một thư mục tạm mới. Hai agent nhận cùng thứ tự hội thoại. Ngay sau mỗi hội thoại, mỗi câu recall dùng một thread riêng. Các hội thoại cùng suite dùng lại hồ sơ đã học. Memory growth là tổng byte hồ sơ sau suite trừ trước suite. Hai lần chạy độc lập cho cùng kết quả ở cả hai bảng. [Log benchmark](../../lab/results/benchmark.txt) · [Mã benchmark](../../lab/src/benchmark.py)

## Phân tích và test CP5

- **Recall qua instance mới** Test tạo Advanced mới dùng lại cùng thư mục state và hỏi trong thread mới. Kết quả vẫn có tên và nơi ở đã đính chính vì hồ sơ đọc được từ đĩa. Theo giao thức benchmark, mỗi câu recall dùng thread mới nên Baseline có recall 0 trong cả hai bộ.
- **Hội thoại ngắn** Standard ghi nhận Advanced xử lý thêm 6.535 token prompt, tăng 49,6%. Không có lượt compact và hồ sơ được đưa vào ngữ cảnh ở nhiều lượt. Tổng token user và assistant tăng 19, từ 2.934 lên 2.953.
- **Hội thoại dài** Stress ghi nhận 12 lần compact. Prompt giảm 14.006 token, tương đương 61,7%, vì phần lịch sử cũ được thay bằng summary ngắn. Tổng token hội thoại giảm khoảng 3,4% do câu trả lời khác nhau.
- **So khớp recall** Ở Standard, Advanced đạt trọn điểm 12 câu và nửa điểm ở hai câu về phong cách trả lời. Cả hai câu giữ được dữ kiện còn lại và trả về “bullet ngắn”, đúng theo cách người dùng mô tả, nhưng phép chấm tìm chuỗi “ngắn gọn”. Trường hợp này cho thấy kết quả phụ thuộc vào cách viết chuỗi kỳ vọng. [Log benchmark](../../lab/results/benchmark.txt)
- **Tăng trưởng bộ nhớ và giới hạn** Advanced tăng 275 byte hồ sơ ở Standard và 239 byte ở Stress. Đó là dung lượng cuối của các hồ sơ trong từng suite. Ghi đè theo trường giúp mỗi hồ sơ không tích lũy toàn bộ lịch sử, còn tổng dung lượng vẫn tăng theo số người dùng. Regex có thể nhận nhầm lời nói gián tiếp hoặc bỏ sót cách diễn đạt mới, và dữ kiện ghi nhầm có thể tồn tại qua nhiều phiên. Summary giữ dữ kiện hồ sơ và các trích đoạn ngắn nên có thể mất lý do, trình tự sự kiện và chi tiết cần cho câu hỏi tiếp nối. Khớp chuỗi có thể cho điểm dù câu trả lời kèm dữ kiện mâu thuẫn. Token là ước lượng theo ký tự và quality chỉ đo khớp chuỗi cùng độ ngắn của câu trả lời.

| Test cá nhân | Hành vi được kiểm tra |
|---|---|
| `test_user_markdown_read_write_edit` | Giữ nguyên byte UTF-8 và CRLF, thay đúng một lần, đọc lại từ store mới và tách hai ID chỉ khác chữ hoa. |
| `test_compact_trigger` | Nén nhiều lần, giữ tên Khánh Linh trong summary, bảo toàn thứ tự hai tin gần nhất, giảm token, tách thread và giữ nội dung quan trọng sau lời chào. |
| `test_cross_session_recall` | So sánh Baseline với Advanced sau khi đổi thread và dựng lại instance. Thử hai người trùng ID thread, chuyển nơi ở, đi họp, vai trò hiện tại và tương lai, câu nêu cùng lúc món ăn và đồ uống, yêu cầu trả lời trực tiếp và câu hỏi tên thiếu dấu hỏi. |
| `test_compact_reduces_prompt_load_on_long_thread` | Cộng token trực tiếp từ các lượt trả lời để đối chiếu counter và kiểm tra tổng prompt của Advanced thấp hơn Baseline trên cùng đầu vào dài. |

Khi mở rộng ca đính chính, mẫu nhận diện nơi ở có thể cắt câu ở chữ “để”, dẫn đến ghi địa điểm trong câu “Tôi đang ở Vũng Tàu để họp.” Bộ trích xuất hiện kiểm tra cụm chỉ mục đích đi họp trước khi cắt giá trị. Test cá nhân kiểm tra rằng sau khi tạo lại Advanced, câu trả lời vẫn chứa Phan Rang và loại trừ Vũng Tàu. Lần xác minh cuối đạt 27 test core, 4 test cá nhân và 51 test toàn bộ, gồm 20 test hạ tầng. Checker xác nhận 39/39 file khóa khớp. [Test cá nhân](../../lab/tests/student/test_agents.py) · [Log core](../../lab/results/pytest-core.txt) · [Log cá nhân](../../lab/results/pytest-student.txt)

## Bonus và tự đánh giá

Bonus chưa thực hiện, **0/10**. B1 0/3, B2 0/3, B3 0/4.

| Tiêu chí | Tự đánh giá dự kiến | Căn cứ |
|---|---:|---|
| C1 | 5/5 | Estimator dùng chung, xác định và trả 0 cho chuỗi rỗng. |
| C2 | 10/10 | CRUD, tách ID, kích thước UTF-8 và kiểm tra đường dẫn. |
| C3 | 14/15 | Giữ dữ kiện qua nhiều lần compact và giảm prompt. Ghi chú còn giới hạn khi trả lời về chuỗi sự kiện dài. |
| C4 | 10/10 | Nhớ trong thread, quên khi đổi thread và cộng đủ hai counter. |
| C5 | 15/15 | Đọc lại qua instance mới và tính hồ sơ, summary, recent vào prompt. |
| C6 | 9/10 | Test đính chính, nhiễu và tách người dùng. Mẫu tiếng Việt vẫn có thể bỏ sót cách diễn đạt khác các cấu trúc đang hỗ trợ. |
| C7 | 10/10 | Hai bảng đủ sáu chỉ số, phương pháp tính recall và quality có thể tái hiện. |
| C8 | 10/10 | Recall theo từng hội thoại, một thread cho mỗi câu, suite độc lập và hai lần chạy trùng nhau. |
| C9 | 5/5 | Bốn test có assertion kiểm chứng hành vi và dùng state tạm. |
| C10 | 10/10 | Có hai bảng, phân tích, ba log chạy thật và SHA của commit code đã kiểm tra. |
| **Tổng bắt buộc** | **98/100** | Ước tính theo rubric và bằng chứng hiện có. |

## AI, tài liệu tham khảo và khó khăn

**Tài liệu tham khảo.** Hợp đồng của đề quy định giao diện, cách tính recall và phạm vi cộng token. Rubric và checkpoint quy định bằng chứng cần có. Helper tiếng Việt được dùng để chuẩn hóa văn bản và tách câu. [Hợp đồng và phép đo](../../docs/contracts.md) · [Checkpoint](../../docs/CHECKPOINTS.md) · [Rubric](../../docs/RUBRIC.md) · [Helper tiếng Việt](../../lab/src/vi_text.py)

**Sử dụng AI.**

| Phần | Tôi tự làm | Codex hỗ trợ |
|---|---|---|
| CP1 | Viết hàm đếm token, đọc, ghi và sửa `User.md`, trích dữ kiện và nén lịch sử. | Giải thích yêu cầu, gợi ý cách chia nhỏ hàm và đọc lỗi test. |
| CP2–CP3 | Nối Baseline và Advanced với phần bộ nhớ tôi viết. | Góp ý cách tách người dùng và thread, chẩn đoán lỗi nhớ qua phiên hoặc đính chính. |
| CP4 | Viết benchmark và chạy hai lần. | Giải thích sáu chỉ số và rà cách tính token, recall và compaction. |
| CP5 | Viết bốn test, chạy lấy log và viết nhận xét từ kết quả tôi thu được. | Góp ý về các tình huống test cần bắt và đối chiếu báo cáo với mẫu. |

**Khó khăn khi kiểm chứng.** Cần phân biệt nơi ở với địa điểm làm việc hoặc đi họp. Khi sửa dữ kiện, có thể đối chiếu câu trả lời sau khi tạo lại Advanced với nội dung `User.md` để xác nhận dữ kiện mới đã thay dữ kiện cũ. Với benchmark, trường hợp “bullet ngắn” và “ngắn gọn” cho thấy cách chấm theo chuỗi có thể khác với cách người đọc hiểu câu trả lời.
