# EduDrone Cage

Drone nhỏ có **lồng cầu bảo vệ** cho dự án EduDrone: học sinh THCS lập trình Blockly, chương trình chạy được trên drone thật. Mạch dùng ESP32-S3, linh kiện dán SMD, ít linh kiện. Khung và lồng in 3D, thiết kế tham số bằng OpenSCAD. Firmware dựa trên [ESP-Drone](https://github.com/espressif/esp-drone) của Espressif.

![Lắp ráp](docs/images/assembly.png)

| | |
|---|---|
| ![Tách rời](docs/images/exploded.png) | ![Khung trong](docs/images/inner.png) |

## Thông số (v0.2)

| Mục | Giá trị |
|---|---|
| MCU | ESP32-S3-MINI-1-N8, nạp qua USB-C trực tiếp |
| IMU | MPU6050 (module GY-521 hàn rời, từ rev B) |
| Giữ vị trí | PMW3901 (cảm biến quang học) + VL53L1X (ToF), module có sẵn |
| Motor / cánh | 4× coreless 8520, cánh 65mm, driver AO3400A |
| Pin | LiPo 1S 550mAh ≥ 20C, giắc BT2.0 |
| Lồng | Cầu Ø186mm, 12 gân in phẳng, mép cánh cách lồng 7mm |
| Khối lượng | Phần in 26.7g, AUW ước tính ~73g |
| Firmware | ESP-Drone, target `esp32s3`, cấu hình `TARGET_ESP32_S2_DRONE_V1_2` (giữ nguyên bảng chân mặc định) |

## Cấu trúc

```
cad/edudrone_cage.scad   # khung + lồng tham số (OpenSCAD)
cad/stl/                 # STL in sẵn: frame, cradle, rib (×12), hub_top, hub_bottom
pcb/                     # mạch SKiDL, board KiCad 7, BOM, thư viện footprint
hardware/HARDWARE.md     # sơ đồ khối, bảng chân pin, mạch từng khối, BOM, khối lượng, firmware
firmware/                # ESP-Drone + patch EduDrone Cage, build.sh, GitHub Actions xuất file .bin
docs/images/             # ảnh render
```

## In 3D

```bash
openscad -D 'part="frame"'      -o frame.stl      cad/edudrone_cage.scad
openscad -D 'part="cradle"'     -o cradle.stl     cad/edudrone_cage.scad
openscad -D 'part="rib"'        -o rib.stl        cad/edudrone_cage.scad   # in 12 cái
openscad -D 'part="hub_top"'    -o hub_top.stl    cad/edudrone_cage.scad
openscad -D 'part="hub_bottom"' -o hub_bottom.stl cad/edudrone_cage.scad
```

- In bằng PETG, lớp 0.2mm, 3 perimeter, gân để infill 100%. **Cần bàn in ≥ 200mm.**
- Khe lắp ghép chỉnh bằng biến `clr` (mặc định 0.2mm).
- Đo module PMW3901+VL53L1X bạn mua rồi sửa `flow_sz` / `flow_hole` trước khi in khay pin.
- Hướng dẫn lắp nằm trong [hardware/HARDWARE.md §8](hardware/HARDWARE.md).

## Trạng thái

- [x] BA: chốt yêu cầu
- [x] Chốt bảng chân pin theo ESP-Drone
- [x] Khung + lồng OpenSCAD v0.2 (đã qua Reviewer)
- [x] Tài liệu mạch + BOM v0.2 (đã qua Reviewer)
- [x] Sơ đồ mạch (SKiDL, ERC sạch) + PCB KiCad 36×44mm, xem [pcb/](pcb/README.md)
- [x] Đi dây PCB (DRC sạch) + Gerber/khoan/paste/BOM/CPL (`pcb/fab/`, sinh bằng `export_fab.py`)
- [ ] In thử độ khớp gân/hub
- [ ] Firmware: hồ sơ motor 8520, cắt motor khi pin yếu, driver WS2812 (GPIO13)
- [ ] Tester: đo lực đẩy, thử sụt áp/brownout, bay giữ vị trí

## Giấy phép

- Phần cứng (CAD, STL, mạch, PCB, tài liệu): **CERN-OHL-S-2.0**, xem [LICENSE](LICENSE).
- Firmware (`firmware/`, patch trên ESP-Drone): **GPL-3.0**, theo ESP-Drone/Crazyflie.
- Footprint ESP32-S3-MINI-1 lấy từ [espressif/kicad-libraries](https://github.com/espressif/kicad-libraries), giấy phép CC-BY-SA 4.0.

---
Arden · THCS Kim Đồng
