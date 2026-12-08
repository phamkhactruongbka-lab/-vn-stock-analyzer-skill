# Hướng dẫn sử dụng Phân tích Chứng khoán Việt Nam

Tài liệu này hướng dẫn cách chạy **Web App** và **CLI** của skill `vn-stock-analyzer` để tải dữ liệu và phân tích kỹ thuật cổ phiếu Việt Nam (HOSE, HNX, UPCOM) từ nguồn API công khai của VNDIRECT (`api-finfo.vndirect.com.vn/v4`), không cần API key.

---

## 1. Yêu cầu môi trường

- Python `>= 3.11` (đã cài sẵn trên máy).
- Thư viện `requests` (đã có sẵn trong môi trường hiện tại).
- Kết nối Internet tới `api-finfo.vndirect.com.vn`.

---

## 2. Chạy Web App (Giao diện trực quan)

Khởi chạy server local:

```powershell
python skills/vn-stock-analyzer/scripts/web_app.py --host 127.0.0.1 --port 8765
```

Sau đó mở trình duyệt tại địa chỉ:

- **http://127.0.0.1:8765**

### Tính năng trên Web App
- **Bối cảnh thị trường & Trần tỷ trọng (Market Posture & Exposure):** Tự động đánh giá `VNINDEX` (hoặc benchmark đã chọn) và gợi ý tỷ trọng cổ phiếu tối đa (`100%` khi `STRONG_UPTREND`, `80%` khi `UPTREND`, `50%` khi `RECOVERY`, `40%` khi `CONSOLIDATION`, `20%` khi `DOWNTREND`).
- **Nhập danh sách mã & Lọc Top Setup:** Nhập mã cổ phiếu hoặc chỉ số cách nhau bởi dấu phẩy hoặc khoảng trắng (ví dụ: `FPT, VCB, HPG, MWG, SSI` hoặc `VNINDEX, VN30, HNX, UPCOM`), hoặc bấm các nút nhóm nhanh (*Bluechips*, *Ngân hàng*, *Chứng khoán*, *Thép*, *Công nghệ & Bán lẻ*, *Chỉ số thị trường*). Có tùy chọn **Chỉ hiện Top Setup (`Trend >= 5` & `VCP >= 2`)**.
- **Bảng tổng hợp chỉ báo:** Hiển thị sàn, ngày cập nhật, giá đóng cửa (đơn vị nghìn VND), % thay đổi 1 ngày, `RSI(14)`, `ATR%`, `Volume Ratio`, lợi nhuận 3 tháng, RS so với benchmark, `VCP` (`0/4`–`4/4`), `Trend Score` (`0/8`–`8/8`) và trạng thái xu hướng (`STRONG_UPTREND`, `UPTREND`, `RECOVERY`, `DOWNTREND`, `CONSOLIDATION`).
- **Chi tiết & Kiểm duyệt rủi ro trước lệnh (Risk Gatekeeper):** Nhấp vào một mã bất kỳ trong bảng để xem biểu đồ giá 120 phiên, các đường `SMA 20/50/150/200`, đỉnh/đáy 52 tuần, chỉ số siết nền VCP/cạn cung, đồng thời kiểm duyệt lệnh (`APPROVED` / `CAUTION` / `REJECTED`) theo:
  - Tỷ lệ `Reward/Risk >= 2.0`
  - Rủi ro mỗi lệnh `<= 2.0%` NAV và trần tỷ trọng mỗi mã (mặc định `20%`)
  - Cảnh báo quá mua (`RSI > 75`) hoặc ngược xu hướng thị trường
  - Tự động tính khối lượng mua làm tròn theo **lô 100 cổ phiếu**.

Để dừng Web App, nhấn `Ctrl + C` trong cửa sổ terminal đang chạy server.

---

## 3. Chạy qua dòng lệnh (CLI) & Xuất báo cáo / CSV

### Lệnh cơ bản
Phân tích nhiều mã, so sánh với `VNINDEX` và xuất file báo cáo + CSV vào thư mục `reports/`:

```powershell
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py --tickers FPT VCB HPG --days 400 --export-csv --output-dir reports/
```

### Các tùy chọn (flags) thường dùng
| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `--tickers` | Danh sách mã cổ phiếu hoặc chỉ số (bắt buộc) | — |
| `--days` | Số ngày lịch sử cần tải | `400` |
| `--benchmark` | Mã chỉ số dùng để tính sức mạnh tương đối (RS) | `VNINDEX` |
| `--no-benchmark` | Tắt so sánh với chỉ số benchmark | `False` |
| `--raw` | Dùng giá gốc chưa điều chỉnh thay vì giá điều chỉnh cổ tức/chia tách | `False` |
| `--vnd` | Nhân giá cổ phiếu với `1000` để xuất theo đơn vị VND đầy đủ (thay vì nghìn VND) | `False` |
| `--export-csv` | Xuất file CSV OHLCV chuẩn (`date,open,high,low,close,volume`) cho từng mã | `False` |
| `--output-dir` | Thư mục lưu báo cáo JSON, Markdown và CSV | `reports` |

### Ví dụ nâng cao

Xuất giá theo đơn vị **VND đầy đủ** (hữu ích khi dùng chung với `position-sizer` theo tài khoản VND):

```powershell
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py --tickers FPT --vnd --export-csv --output-dir reports/
```

Chỉ phân tích nhanh chỉ số thị trường, không cần benchmark:

```powershell
python skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py --tickers VNINDEX VN30 HNX --no-benchmark --output-dir reports/
```

---

## 4. Kết nối với các skill có sẵn khác

### 4.1. Dùng CSV đã xuất với `volatility-target-sizer`
File CSV xuất ra từ `--export-csv` (ví dụ `reports/FPT_ohlcv_2026-12-08.csv`) có ngày ISO tăng dần (`YYYY-MM-DD`) và cột `date,open,high,low,close,volume`, tương thích trực tiếp với `volatility-target-sizer`.

### 4.2. Tính khối lượng vào lệnh chi tiết với `position-sizer`
Sau khi xem giá đóng cửa và `ATR(14)` từ báo cáo, bạn có thể chạy `position_sizer.py` (lưu ý: nếu dùng đơn vị VND đầy đủ thì nhập `--account-size`, `--entry`, `--stop` cùng đơn vị VND, và tự làm tròn xuống bội số của 100 cổ phiếu khi đặt lệnh trên sàn Việt Nam):

```powershell
python skills/position-sizer/scripts/position_sizer.py --account-size 100000000 --entry 47850 --stop 44350 --risk-pct 1.0 --output-dir reports/
```

---

## 5. Kiểm thử (Unit Tests)

Để chạy bộ kiểm thử offline cho `vn-stock-analyzer`:

```powershell
python -m pytest skills/vn-stock-analyzer/scripts/tests/test_vn_stock_analyzer.py -v
```

---

## 6. Cấu trúc file liên quan

- `skills/vn-stock-analyzer/SKILL.md` — Đặc tả skill.
- `skills/vn-stock-analyzer/scripts/vndirect_client.py` — Client tải dữ liệu từ VNDIRECT `finfo-api v4`.
- `skills/vn-stock-analyzer/scripts/technical_indicators.py` — Tính chỉ báo kỹ thuật và Trend Score.
- `skills/vn-stock-analyzer/scripts/vn_stock_analyzer.py` — Script CLI xuất JSON, Markdown, CSV.
- `skills/vn-stock-analyzer/scripts/web_app.py` — Web App giao diện local.
- `skills/vn-stock-analyzer/scripts/tests/test_vn_stock_analyzer.py` — Unit tests.
