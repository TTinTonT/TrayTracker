# Hướng Dẫn Cài Đặt Tray Tracker

## Bước 1: Cài đặt Python và Dependencies

### Kiểm tra Python
Mở Command Prompt hoặc PowerShell và chạy:
```bash
python --version
```

Nếu chưa có Python, tải về từ: https://www.python.org/downloads/

### Cài đặt các thư viện cần thiết
```bash
pip install -r requirements.txt
```

## Bước 2: Chạy Server

### Cách 1: Dùng file start.bat (Windows)
Chỉ cần double-click vào file `start.bat`

### Cách 2: Dùng lệnh Python
```bash
python main.py
```

### Cách 3: Dùng uvicorn (khuyên dùng)
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Server sẽ chạy tại: `http://0.0.0.0:8000`

## Bước 3: Tìm IP của máy host

### Windows
Mở Command Prompt và chạy:
```bash
ipconfig
```

Tìm dòng **IPv4 Address**, ví dụ: `192.168.1.100`

### Linux/Mac
```bash
ifconfig
```
hoặc
```bash
ip addr
```

## Bước 4: Truy cập từ các máy khác trong LAN

Từ bất kỳ máy nào trong cùng mạng WiFi, mở trình duyệt và truy cập:

```
http://[IP_CỦA_MÁY_HOST]:8000
```

Ví dụ: `http://192.168.1.100:8000`

## Bước 5: Mở Firewall (nếu cần)

### Windows
1. Mở **Windows Defender Firewall**
2. Chọn **Advanced settings**
3. Chọn **Inbound Rules** → **New Rule**
4. Chọn **Port** → **Next**
5. Chọn **TCP**, nhập port **8000** → **Next**
6. Chọn **Allow the connection** → **Next**
7. Chọn tất cả profiles → **Next**
8. Đặt tên: "Tray Tracker" → **Finish**

### Hoặc dùng PowerShell (Admin):
```powershell
New-NetFirewallRule -DisplayName "Tray Tracker" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
```

## Cách Sử Dụng

### 1. Scan IN Tray
- Chọn station (ETF hoặc MTF)
- Chọn "IN"
- Nhập SN 13 chữ số (ví dụ: `1835025000123`)
- Nhấn "Quét Tray" hoặc Enter

### 2. Scan OUT Tray
- Tìm tray trong danh sách
- Nhấn nút "OUT"
- Chọn:
  - **OK** = Chuyển đến station kia
  - **Cancel** = Xóa tray

### 3. Tìm kiếm
Nhập SN vào ô tìm kiếm để tìm tray

### 4. Rescan Everything
- Nhấn "Rescan Everything"
- Chọn station
- Nhập danh sách SN (mỗi SN một dòng)
- Nhấn "Xem trước" để so sánh
- Nhấn "Xác nhận" để áp dụng

## Lưu Ý

- ✅ Tất cả users trong cùng WiFi sẽ thấy dữ liệu giống nhau (real-time sync)
- ✅ Tray được verify khi cả 2 station đều scan
- ✅ Tray tự động được nhóm theo prefix (6 chữ số đầu)
- ✅ Database được lưu tại file `tray_tracker.db` trên máy host

## Troubleshooting

### Không kết nối được từ máy khác
1. Kiểm tra firewall đã mở port 8000 chưa
2. Kiểm tra IP của máy host
3. Đảm bảo các máy cùng mạng LAN/WiFi
4. Thử ping IP của máy host từ máy khác

### Lỗi "Module not found"
Chạy lại:
```bash
pip install -r requirements.txt
```

### Server không chạy
Kiểm tra port 8000 đã bị dùng chưa:
```bash
netstat -ano | findstr :8000
```

Nếu có, đổi port trong `main.py` hoặc dùng:
```bash
uvicorn main:app --host 0.0.0.0 --port 8001
```

