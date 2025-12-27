# Tray Tracker - RPA Orchestrator-Worker System

Hệ thống tracking tray với serial number 13 chữ số, hỗ trợ 2 station ETF và MTF với đồng bộ real-time qua LAN.

## Tính năng chính

- ✅ **Tracking tray theo Serial Number (13 chữ số)**
- ✅ **2 Station**: ETF và MTF
- ✅ **IN/OUT operations**: Quét tray vào/ra khỏi station
- ✅ **Auto-verify**: Tray được verify khi cả 2 station đều scan
- ✅ **Grouping**: Tự động nhóm các tray có SN tương tự nhau
- ✅ **Search**: Tìm kiếm tray theo SN
- ✅ **Rescan Everything**: Cho phép rescan toàn bộ tray tại một station
- ✅ **Real-time sync**: Đồng bộ dữ liệu real-time qua WebSocket cho tất cả users trong LAN

## Cài đặt

### Yêu cầu
- Python 3.8+
- Windows/Linux/Mac

### Bước 1: Cài đặt dependencies

```bash
pip install -r requirements.txt
```

### Bước 2: Chạy server

```bash
python main.py
```

Hoặc với uvicorn:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Server sẽ chạy tại: `http://0.0.0.0:8000`

### Bước 3: Truy cập từ các máy trong LAN

Từ các máy khác trong cùng mạng LAN, mở trình duyệt và truy cập:

```
http://[IP_CỦA_MÁY_HOST]:8000
```

Ví dụ: `http://192.168.1.100:8000`

Để tìm IP của máy host:
- Windows: `ipconfig` (xem IPv4 Address)
- Linux/Mac: `ifconfig` hoặc `ip addr`

## Cách sử dụng

### 1. Scan IN tray

1. Chọn station (ETF hoặc MTF)
2. Chọn hành động "IN"
3. Nhập hoặc quét SN (13 chữ số)
4. Nhấn "Quét Tray" hoặc Enter

Tray sẽ tự động được thêm vào station đã chọn.

### 2. Scan OUT tray

1. Tìm tray trong danh sách station
2. Nhấn nút "OUT" trên tray đó
3. Chọn:
   - **OK**: Chuyển đến station kia (ETF ↔ MTF)
   - **Cancel**: Xóa tray khỏi hệ thống

### 3. Verify tray

Khi một tray đã được scan ở cả 2 station (ETF và MTF), tray sẽ hiển thị badge "✓ Đã verify" và có border màu xanh.

### 4. Tìm kiếm

Nhập SN vào ô tìm kiếm, hệ thống sẽ hiển thị kết quả matching.

### 5. Rescan Everything

1. Nhấn nút "Rescan Everything"
2. Chọn station cần rescan
3. Nhập danh sách SN (mỗi SN một dòng hoặc cách nhau bằng dấu phẩy)
4. Nhấn "Xem trước" để xem so sánh trước/sau
5. Nhấn "Xác nhận" để áp dụng thay đổi

## Cấu trúc dữ liệu

### Tray Model
- `serial_number`: SN 13 chữ số (unique)
- `current_station`: "ETF" hoặc "MTF"
- `verified_by_etf`: true/false
- `verified_by_mtf`: true/false
- `is_verified`: true nếu cả 2 station đều verify
- `history`: Lịch sử di chuyển của tray

## API Endpoints

### GET `/api/trays`
Lấy danh sách tất cả trays
- Query params:
  - `station`: Lọc theo station (ETF/MTF)
  - `search`: Tìm kiếm theo SN

### POST `/api/scan/in`
Scan tray vào station
```json
{
  "serial_number": "1835025000123",
  "station": "ETF",
  "action": "IN"
}
```

### POST `/api/scan/out`
Scan tray ra khỏi station
```json
{
  "serial_number": "1835025000123",
  "from_station": "ETF",
  "to_station": "MTF"  // hoặc null để xóa
}
```

### POST `/api/rescan`
Xem trước rescan
```json
{
  "station": "ETF",
  "scanned_sns": ["1835025000123", "1842045000012"]
}
```

### POST `/api/rescan/confirm`
Xác nhận và áp dụng rescan
```json
{
  "station": "ETF",
  "scanned_sns": ["1835025000123", "1842045000012"]
}
```

### WebSocket `/ws`
Kết nối WebSocket để nhận real-time updates

## Database

Hệ thống sử dụng SQLite, file database: `tray_tracker.db`

## Lưu ý

- Đảm bảo firewall cho phép port 8000
- Tất cả users phải cùng mạng LAN với máy host
- Dữ liệu được đồng bộ real-time qua WebSocket
- Database được lưu local trên máy host

## Troubleshooting

### Không kết nối được từ máy khác
1. Kiểm tra firewall đã mở port 8000 chưa
2. Kiểm tra IP của máy host
3. Đảm bảo các máy cùng mạng LAN

### WebSocket không hoạt động
- Kiểm tra console browser để xem lỗi
- Server sẽ tự động reconnect sau 3 giây nếu mất kết nối

## License

Internal use only

