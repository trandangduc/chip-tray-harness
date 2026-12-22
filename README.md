# Chip tray harness

Bộ công cụ để AI (Gemini, Claude, Codex…) hoặc người thiết kế khay in 3D đựng 4 chip BGA, xếp chồng và gài vào nhau. Một lệnh sẽ dựng hình 3D, tính độ bền, mô phỏng lật/rung/sốc, cắt lớp in, rồi chấm từng yêu cầu.

## Dùng với AI

```bash
git clone https://github.com/trandangduc/chip-tray-harness && cd chip-tray-harness
gemini        # hoặc: claude, codex
```

AI tự đọc hướng dẫn: Gemini CLI đọc `GEMINI.md`, Claude Code đọc `CLAUDE.md`, Codex đọc `AGENTS.md` (hai file đầu trỏ về `AGENTS.md`). Với AI trên web, đưa link repo và bảo nó đọc `AGENTS.md` trước; AI không chạy được lệnh thì chỉ góp ý được, không cho ra kết quả mô phỏng.

Câu mẫu:

> Đọc AGENTS.md. Làm khay cho chip 45 × 45 mm, cao 3,2 mm đã gồm bi 0,45 mm, bi phủ 43 × 43 mm, nắp 33 mm, nặng 25 g. Chạy đủ các bước, sửa tới khi không còn cổng FAIL, rồi nói rõ số nào còn giả định.

AI phải tự lên mạng tìm datasheet và kích thước chip. Code ép việc đó: số ghi "datasheet" phải kèm link, trang và câu trích, và bộ harness tự mở lại nguồn để đối chiếu; số nào còn giả định thì phải khai đã tìm ở ít nhất 3 nơi. Muốn chắc nhất thì đặt file datasheet vào `evidence/`. AI cần có công cụ tìm web.

## Chạy tay

```bash
./setup.sh --slicer          # cài vào .venv và tools/, không cần sudo
python harness.py all        # khoảng 1,5 phút
python harness.py web        # mở http://127.0.0.1:8000
```

Kết quả ở `out/<tên>/`: `tray.stl` (in), `tray.step` (SolidWorks, FreeCAD), `assembly.step`, `tray.gcode` (chỉ để kiểm, không in thẳng), `report.md`, `index.html`.

`setup.sh` đã chạy thử trên Ubuntu. Trên macOS hoặc Windows (chưa thử): tạo `.venv`, `pip install -r requirements.txt`, cài PrusaSlicer rồi đặt biến `PRUSA_SLICER` trỏ tới file chạy.

## Kết luận nghĩa là gì

| Kết luận | Nghĩa |
|---|---|
| `FAIL` | Có cổng không đạt, phải sửa thiết kế |
| `INCOMPLETE` | Có bước chưa chạy, hoặc kết quả cũ hơn cấu hình/mã |
| `SIMULATED_ONLY` | Đạt trên máy tính; còn số giả định hoặc chưa thử thật |
| `VERIFIED` | Đã đo chip thật và ghi đủ phép thử thật |

Ghi một phép thử thật: `python harness.py record flip_shake pass "An lắc 2 khay 1 phút, chip không xê dịch"`. Đổi thiết kế thì các phép thử cũ hết hiệu lực. `python harness.py release` từ chối mọi thứ chưa `VERIFIED`.

## Bên trong

| File | Việc |
|---|---|
| `configs/*.json` | Mọi số liệu chip, khay, vật liệu, sai số; mỗi số chip khai nguồn |
| `requirements.json` | Yêu cầu nào do cổng nào chứng minh |
| `harness/gates.json` | Ngưỡng đạt, có bài thử khoá lại |
| `harness/evidence.py` | Mở lại nguồn, kiểm câu trích và con số |
| `harness/model.py` | Hình 3D (CadQuery) |
| `harness/fem.py` | Độ cứng, ứng suất (scikit-fem + Gmsh), sai số Monte Carlo, phân tích "nếu số giả định sai" |
| `harness/motion.py` | Lật, rung, sốc (MuJoCo) |
| `harness/slicing.py` | Cắt lớp (PrusaSlicer), tìm support và phần in treo |
| `tests/test_harness.py` | Thiết kế cố ý hỏng phải bị bắt |
