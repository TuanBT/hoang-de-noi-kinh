# Hoàng Đế Nội Kinh: bản chép lời bài giảng của thầy Ni Hải Hạ

29 bài giảng (khoảng 14 giờ) từ kênh [Cổ Y Ký](https://www.youtube.com/@Coyky/videos),
chuyển thành chữ và sắp thành trang web tra cứu.

**Xem web:** <https://tuanbt.github.io/hoang-de-noi-kinh/>

> Chữ được chép tự động và chưa hiệu đính, có thể sai tên huyệt, vị thuốc, liều lượng
> hoặc thuật ngữ. Nội dung chỉ để học tập, tham khảo, không thay thế việc thăm khám,
> chẩn đoán, kê đơn hay điều trị của người có chuyên môn.

## Trong kho này

| Thư mục | Nội dung |
| --- | --- |
| `docs/` | Trang web tĩnh: mục lục, trang tổng hợp, trang từng bài kèm video, tìm kiếm có hoặc không dấu, bảng thuật ngữ |
| `TONG-HOP.md` | Toàn bộ phần tổng hợp trong một file |
| `transcripts/` | Bản chữ từng bài (Markdown, mỗi đoạn có liên kết tới đúng mốc video) |
| `docs/text/` | Bản chữ thuần `.txt`, gồm cả file gộp `toan-bo.txt` |
| `data/` | Dữ liệu gốc (phụ đề, kết quả Whisper) và phần biên soạn (mục lục, thiên, thuật ngữ, sửa lỗi) |
| `scripts/` | Mã tải, chép lời và dựng web |

## Xem trang web trên máy

Mở `docs/index.html`, hoặc chạy máy chủ tạm (cần cách này để video nhúng phát được):

```sh
python3 -m http.server 8000 -d docs
```

rồi vào <http://localhost:8000>.

## Nguồn chữ

- 26 bài dùng phụ đề tự động tiếng Việt của YouTube.
- Bài 3, 8 và 15 chép bằng Whisper `large-v3-turbo`, vì YouTube nhận nhầm là tiếng Anh nên không có phụ đề tiếng Việt gốc.
- Đoạn phụ đề YouTube bỏ sót được chép bù bằng Whisper (`data/whisper/gaps.json`).
- Một số lỗi nghe nhầm lặp lại được sửa tự động theo `data/corrections.json`.

Mục lục (`data/outline.json`), việc xếp bài theo thiên (`data/thien.json`) và phần tổng hợp
(`data/tonghop/`) do AI biên soạn từ bản chữ, chưa được người có chuyên môn rà soát.

## Phần tổng hợp

[Đọc trên web](https://tuanbt.github.io/hoang-de-noi-kinh/tong-hop.html) hoặc trong [TONG-HOP.md](TONG-HOP.md).

| File trong `data/tonghop/` | Nội dung |
| --- | --- |
| `bai/NN.md` | Ý chính, chuyện lâm sàng, điều cần thận trọng của từng bài |
| `chu-de/*.md` | 9 chuyên đề kèm bảng tra |
| `thien.md` | Tóm tắt 19 thiên |
| `tong-ket.md` | Tổng kết khoá giảng |

Mỗi ý dẫn nguồn bằng `{giây}` (trong `bai/`) hoặc `{bài:giây}`. Mốc không hợp lệ làm việc dựng web dừng lại.

## Sửa và cập nhật

Sửa lỗi chữ: thêm cặp `"sai": "đúng"` vào `data/corrections.json`, rồi chạy

```sh
python3 scripts/build.py
```

Lấy video mới của kênh (cần `node`, `ffmpeg`; phần Whisper cần Mac chip Apple):

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sh scripts/update.sh
```

Sau đó thêm mục lục cho bài mới vào `data/outline.json`, `data/thien.json` và ghi chú vào `data/tonghop/bai/`.

## Bản quyền

Bài giảng và video thuộc về tác giả và chủ sở hữu tương ứng.
