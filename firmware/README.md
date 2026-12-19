# Firmware EduDrone Cage (dựa trên ESP-Drone)

Firmware là **ESP-Drone của Espressif** (nhân Crazyflie), ghim ở commit `9d5a4f8` (master tháng 12/2026, ESP-IDF **release/v5.5** hoặc v6.1). Thư mục này không chép lại cả ESP-Drone. Nó chỉ chứa:

| File | Vai trò |
|---|---|
| `patches/0001-edudrone-cage.patch` | Các thay đổi cho EduDrone Cage, áp lên ESP-Drone gốc |
| `sdkconfig.defaults.edudrone` | Cấu hình cho board rev B |
| `build.sh` | Clone ESP-Drone đúng commit, áp patch, build (tuỳ chọn: nạp và mở monitor) |
| `../.github/workflows/firmware.yml` | GitHub tự build mỗi lần đổi `firmware/`, xuất file `.bin` trong mục Actions → Artifacts |

## Có gì khác ESP-Drone gốc
1. **Hồ sơ motor `MOTOR_BRUSHED_8520`**: `thrustBase` = 34000, `thrustMin` = 12000, ước theo TWR khoảng 1.7–2.1 (treo ở 50–55% ga). **Đây là số ước, phải chỉnh khi bay** (xem bước 5).
2. **Chọn hướng gắn IMU (`IMU_MOUNT`)**: bản gốc cố định chip xoay 90° như board ESP-Drone. Board rev B dùng GY-521 gắn mặt dưới, **mặt chip quay lên**, nên có thêm 4 lựa chọn: trục X của chip chỉ về mũi / trái / đuôi / phải. Mặc định `YAW0`; **phải kiểm bằng phép thử nghiêng ở bước 2.**
3. **Bảo vệ pin (`battery_guard`)**: bản gốc chỉ cảnh báo (hàm `pmSystemShutdown()` để trống, vẫn cho bay khi pin yếu). Bản này:
   - Pin dưới **3.30 V liên tục 3 giây**: tự hạ cánh. Chế độ giữ độ cao thì hạ 0.25 m/s; chế độ ga tay thì giảm dần lực đẩy về 0 trong 5 giây.
   - Pin dưới **3.10 V liên tục 1 giây**: hạ nhanh gấp đôi, tối đa 5 giây thì cắt motor.
   - Đã đáp hoặc chưa cất cánh: **khoá motor**. Chỉ mở lại khi điện áp nghỉ trên 3.65 V **và** cần ga về 0, nên motor không tự quay lên.
   - Sụt áp ngắn lúc tăng ga (dưới 3 giây) không tính. Cắm USB mà không có pin (VBAT khoảng 0 V) cũng không tính.
   - Chỉnh ngưỡng qua tham số `batGuard.lowMv`, `critMv`, `rearmMv`, `enable`. Theo dõi qua log `batGuard.state` (0 bình thường, 1 đang hạ, 2 khoá) và `batGuard.vbatMv`.
4. **LED show WS2812** trên J4 (GPIO13), mặc định 8 LED, dùng bộ RMT của ESP32-S3:
   - Tham số nhóm `ledshow`:
     - `mode`: 0 tắt, 1 màu đứng, 2 nháy, 3 thở, 4 cầu vồng, 5 màu theo pin (mặc định), 6 chạy đuổi.
     - `r`, `g`, `b`: màu cho các chế độ dùng màu.
     - `bright`: độ sáng, mặc định 48/255. 8 LED trắng tối đa ăn khoảng 0.5 A.
     - `periodMs`: chu kỳ hiệu ứng.
   - **Khi bảo vệ pin đang hạ cánh hoặc khoá motor, dải LED nháy đỏ**, bất kể đang ở chế độ nào.
   - App EduDrone (Blockly) đổi hiệu ứng bằng cách ghi các tham số này qua CRTP, như mọi tham số Crazyflie khác.

Bảng chân của board rev B trùng bảng chân mặc định của ESP-Drone (`TARGET_ESP32_S2_DRONE_V1_2`), nên không phải sửa phần chân. Cầu chia áp đo pin 100k/100k (×2) cũng khớp với hệ số ×2 trong `pm_esplane.c`.

## Build
**Cách 1: để GitHub build.** Đẩy thay đổi trong `firmware/` lên, vào tab **Actions** → *Firmware*, tải artifact `edudrone-cage-firmware`. Trong đó có `edudrone-cage-merged.bin`: nạp một file ở địa chỉ 0x0.

**Cách 2: build trên máy** (cần ESP-IDF release/v5.5):
```bash
. ~/esp/esp-idf/export.sh
./firmware/build.sh                    # chỉ build
./firmware/build.sh flash /dev/ttyACM0 # build + nạp + monitor (Windows: COM5)
```

**Nạp qua cổng USB-C** (ESP32-S3 có USB sẵn, không cần mạch nạp):
- Lần đầu, hoặc khi nạp không vào: giữ **BOOT (SW1)**, nhấn rồi thả **RST (SW2)**, sau đó thả BOOT.
- Nạp file merged bằng web tool hoặc: `esptool.py --chip esp32s3 write_flash 0x0 edudrone-cage-merged.bin`.

## Lên mạch lần đầu: làm đúng thứ tự, THÁO CÁNH trước
1. **Chỉ cắm USB, chưa cắm pin.** Mở monitor, phải thấy `MPU6050 I2C connection [OK]` (WHO_AM_I = 0x68). Dải LED màu xanh dương nghĩa là đang chạy bằng USB, không có pin.
2. **Thử nghiêng để kiểm hướng IMU.** Kết nối bằng cfclient (Crazyflie client, qua Wi-Fi `EDUDRONE-xxxx`) hoặc app ESP-Drone, xem log `acc.x`, `acc.y`, `acc.z`.
   - Đặt phẳng: `acc.z` ≈ +1.
   - **Chúc mũi xuống** khoảng 30° rồi xem số nào đổi:

     | Khi chúc mũi xuống (đang build `YAW0`) | Chọn |
     |---|---|
     | `acc.x` giảm (âm) | `YAW0`: đã đúng |
     | `acc.y` tăng (dương) | `YAW90` |
     | `acc.x` tăng (dương) | `YAW180` |
     | `acc.y` giảm (âm) | `YAW270` |

   - Kiểm lại: nghiêng **cánh phải xuống** thì `acc.y` phải dương; **quay mũi sang trái** (nhìn từ trên) thì `gyro.z` phải dương.
   - Sửa trong `sdkconfig.defaults.edudrone` (`CONFIG_IMU_MOUNT_YAWxx=y`) rồi build lại. Nếu build trên máy đã có sẵn `sdkconfig` thì xoá file đó trước.
3. **Thử motor (vẫn tháo cánh):** bật tạm `CONFIG_MOTORS_STARTUP_TEST=y`. Lúc khởi động, motor quay lần lượt M1 trước-phải → M2 sau-phải → M3 sau-trái → M4 trước-trái.
   - Kiểm đúng vị trí. Kiểm chiều quay theo mixer Crazyflie: M1 và M3 cùng chiều, M2 và M4 chiều ngược lại.
   - Sai chiều thì đổi motor CW/CCW (motor coreless đảo chiều bằng cách đổi 2 dây).
   - Thử xong thì tắt lại.
4. **Thử bảo vệ pin trên bàn (tháo cánh):** cấp nguồn VBAT bằng nguồn chỉnh được, ga nhẹ, rồi hạ dần áp xuống 3.25 V. Sau khoảng 3 giây, LED phải nháy đỏ và motor dừng. Tăng áp lên 3.8 V, kéo ga về 0 thì mới bay lại được.
5. **Bay treo, chỉnh `thrustBase`:** gắn cánh, bay ở chế độ giữ độ cao (cần board flow + ToF), quan sát lúc vào chế độ giữ:
   - Drone tụt xuống: tăng `posCtlPid.thrustBase` từng bước khoảng 1000.
   - Drone vọt lên: giảm.
   - Có số đúng thì ghi vào `position_controller_pid.c` (khối `CONFIG_MOTOR_BRUSHED_8520`) rồi cập nhật patch.

## Sửa patch
```bash
cd firmware/esp-drone        # sau khi chạy build.sh một lần
# sửa code, rồi:
git add -A && git commit --amend --no-edit
git format-patch -1 --stdout > ../patches/0001-edudrone-cage.patch
```

## Đã kiểm / chưa kiểm
- ✅ Logic bảo vệ pin đã chạy thử trên máy tính bằng bộ test riêng với 5 tình huống, đều đạt: hạ cánh ở chế độ ga tay, hạ cánh ở chế độ giữ độ cao lúc pin tới mức tới hạn, không cho cất cánh khi pin yếu, bỏ qua sụt áp ngắn, không kích hoạt khi chỉ cắm USB.
- ✅ Mã nguồn mới đã qua kiểm cú pháp bằng gcc.
- ✅ **Build đầy đủ bằng ESP-IDF v5.5 trên GitHub Actions đạt**, không có cảnh báo ở các file mới. App khoảng 0.92MB, phân vùng 1.5MB còn trống 37%.
- ⏳ Chưa thử trên phần cứng thật: hướng IMU, `thrustBase`, PID, LED WS2812.
