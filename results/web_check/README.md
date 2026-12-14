# Đối chiếu thủ công với trang web BTC

1. Mở https://it-hackathon-2026.vercel.app/, nạp `input_set_000027.json` làm đầu vào.
2. "Nạp bố trí" → `output_ok.json`. Kỳ vọng: "Vi phạm 0", 12 bộ (khớp `python -m nesting verify`).
3. "Nạp bố trí" → `output_gap_violation.json` (mảnh #1 bị dời chồng lên mảnh khác). Kỳ vọng: web báo vi phạm khe dao, `verify` cũng báo `valid: false`.

`output_ok.json` sinh bằng `--config right.json` (chỉ xoay bội của 90°) vì web chỉ nhận các góc đó; tổng 384 mảnh < giới hạn 400 của web.
