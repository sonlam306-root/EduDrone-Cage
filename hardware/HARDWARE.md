# EduDrone Cage v0.3: tài liệu phần cứng (Dev, đã qua Reviewer 2 vòng)

Drone 8520 / cánh 65mm có lồng cầu Ø186. Chạy firmware **ESP-Drone** (Espressif), target `esp32s3`, cấu hình phần cứng `TARGET_ESP32_S2_DRONE_V1_2`. Bản này dùng **đúng bảng chân mặc định** của cấu hình đó nên không phải sửa menuconfig phần pin.

---

## 1. Sơ đồ khối

```
 LiPo 1S ──BT2.0── VBAT ─┬───────────────► 4 × motor 8520 (+) ──► AO3400A (drain) ──► GND
 (3.0–4.2V)               │                    ▲ gate ← GPIO5/6/3/4 (LEDC PWM)
                          ├─► chia áp 100k/100k ──► GPIO2 (ADC, VBAT/2)
                          ├─► WS2812-2020 × 2–4 (LED show, data GPIO13)
                          └─► AO3401 (ideal-diode, tắt khi cắm USB) ─┐
 USB-C VBUS ──► B5819W ──────────────────────────────────────────────┴─► VSYS ─► ME6211C33 ─► 3V3
                                                                                   │
           ┌───────────────────────────┬──────────────────────┬─────────────────────┘
     ESP32-S3-MINI-1-N8     GY-521 MPU6050 (I2C0)      Đầu nối board cảm biến quang học
     USB D-/D+ = GPIO19/20       SDA11 SCL10 INT12     SPI: MISO37 MOSI35 CLK36 CS34
                                                       I2C1: SDA40 SCL41 (VL53L1X)
```

**Nguyên tắc an toàn:** motor chỉ lấy điện từ VBAT. Cắm USB không có pin thì ESP32 vẫn chạy để nạp code, nhưng **motor không thể quay** (đúng khi gate AO3401 nối thẳng VBUS, §3.1), an toàn khi học sinh cắm máy tính lúc đang lắp cánh.

---

## 2. Bảng chân pin (khớp mặc định ESP-Drone `TARGET_ESP32_S2_DRONE_V1_2`)

| Chức năng | GPIO | Ghi chú |
|---|---|---|
| MOT_1 (trước-phải) | 5 | LEDC PWM, mixer: `m1 = T − r + p + y` |
| MOT_2 (sau-phải) | 6 | `m2 = T − r − p − y` |
| MOT_3 (sau-trái) | 3 | GPIO3 là chân strapping JTAG, chỉ có tác dụng khi đã đốt eFuse nên dùng được. Có R kéo xuống 10k ở gate |
| MOT_4 (trước-trái) | 4 | `m4 = T + r + p − y` |
| I2C0 SDA / SCL (MPU6050) | 11 / 10 | Kéo lên nằm sẵn trên module GY-521 |
| MPU6050 INT | 12 | |
| I2C1 SDA / SCL (VL53L1X) | 40 / 41 | Kéo lên 4.7k trên mạch chính |
| SPI MISO / MOSI / CLK | 37 / 35 / 36 | PMW3901 |
| SPI CS0 (PMW3901 nCS) | 34 | Firmware dùng `CONFIG_SPI_PIN_CS0` làm nCS cho flow deck |
| ADC pin (VBAT/2) | 2 | |
| LED xanh dương / đỏ / xanh lá | 7 / 8 / 9 | LED 0603 trạng thái (firmware dùng sẵn) |
| EXT_IO1 | 1 | Đưa ra pad dự phòng |
| Buzzer +/− | 39 / 38 | Không gắn buzzer, chỉ có test pad TP4/TP5 (motor tự kêu bíp được) |
| WS2812 data | 13 | **Ngoài ESP-Drone**, viết driver riêng cho LED show |
| USB D− / D+ | 19 / 20 | USB-Serial-JTAG có sẵn trong chip, không cần CH340 |
| BOOT | 0 | Nút nhấn xuống GND |
| EN | — | RC 10k + 1µF, nút RST |

Hai chân tránh dùng: GPIO45/46 (strapping VDD_SPI / boot) và GPIO26–32 (flash trong module).

**Chiều quay cánh:** theo mixer, M1 và M3 quay cùng chiều, M2 và M4 quay chiều ngược lại. Trước khi lắp cánh, kiểm chiều thực tế bằng lệnh test motor trong app/cfclient. Đảo chiều motor chổi than bằng cách đảo 2 dây.

---

## 3. Chi tiết từng khối

### 3.1 Nguồn
- **J1: giắc BT2.0** (hoặc chỉ để pad hàn dây pin trực tiếp). **Không dùng JST-PH 2.0**: giắc này chịu khoảng 2A, trong khi drone treo đã kéo khoảng 5A, đỉnh 8–10A.
- **Bus VBAT/GND chung:** board 4 lớp, In1 = mặt phẳng GND kín, In2 = mặt phẳng VBAT kín. Mọi pad dòng lớn xuống mặt phẳng bằng nhiều via (pad pin 6 via, source MOSFET 4 via, pad motor (+) 2 via trong pad). Nhánh MOTn_N rộng 0.8mm.
- **C100:** 1× 220µF 6.3V polymer (case B, EIA-3528; đặt trên đường VBAT) + 2× 10µF 0805 gần mỗi cặp motor. Đây là tụ chống sụt áp khi motor đổi ga đột ngột.
- **Q5 AO3401** (P-MOSFET SOT-23) làm ideal-diode cho nhánh pin → VSYS: drain = VBAT, source = VSYS (diode thân hướng VBAT → VSYS). **Gate nối thẳng VBUS**, thêm 100k kéo xuống GND, **không dùng cầu chia**. Cắm USB: Vg = 5V > Vs ≈ 4.65V nên PMOS tắt, diode thân bị phân cực ngược, pin không bị nạp ngược. Rút USB: gate về 0V nên PMOS dẫn.
  > *v0.1 dùng cầu chia 100k/100k nên gate chỉ ≈ 2.5V, Vgs ≈ −2.1V, PMOS vẫn dẫn. Hậu quả: USB nạp thẳng vào LiPo không qua mạch sạc, và motor quay được khi chỉ cắm USB. Đã sửa.*
- **D5 B5819W:** VBUS → VSYS. **C4 4.7µF** trên VBUS sát cổng USB.
- **U2 ME6211C33M5G** (SOT-23-5, 500mA): VSYS → 3V3. **10µF vào + 22µF trên VSYS**, 10µF + 100nF ra. EN nối VIN. Lúc WiFi phát (~350mA), dropout khoảng 0.25–0.3V, nên khi VBAT có tải tụt dưới ~3.3V thì 3V3 sẽ xuống dưới 3.0V.
- **Đo pin:** 100k/100k từ VBAT, 100nF ở GPIO2.
- Bật cờ **brownout 2.7V** trong sdkconfig. Firmware cần **cắt motor có kiểm soát** trước khi ESP bị reset (xem §7).

### 3.2 ESP32-S3-MINI-1-N8
- Mỗi chân 3V3 có 100nF, thêm 1× 10µF chung.
- **Anten PCB phải thò ra ngoài mép PCB**, hoặc giữ vùng cấm đồng 15×5mm theo datasheet. Không đi dây hay đổ đồng dưới anten.
- USB-C 16 chân (chỉ dùng USB2): CC1/CC2 mỗi chân 5.1k xuống GND; **nối A6↔B6 (D+) và A7↔B7 (D−)** để cắm xoay chiều nào cũng nhận; D+/D− đi thẳng vào GPIO20/19, chạy cặp vi sai ngắn. ESD (USBLC6-2SC6) là tuỳ chọn, rev A có thể bỏ.

### 3.3 IMU: module GY-521 (MPU-6050), hàn rời (rev B)
- Rev A dùng chip MPU-6050 QFN-24 hàn thẳng lên board: chân 0.5mm khó hàn tay, LCSC hết hàng, nhiều hàng nhái. **Rev B đổi sang module GY-521** (khoảng 21×16mm, ~1.8g, header 1×8 2.54mm), tự hàn bằng mỏ hàn thường, hỏng thì thay module.
- **J9 (hàng 8 lỗ 2.54mm), từ chân 1:** VCC, GND, SCL, SDA, XDA, XCL, AD0, INT. Tên chân in ở cả hai mặt board.
  - VCC = **VSYS** (3.5–4.7V) vào LDO 3.3V riêng của module, để nguồn IMU tách khỏi nhiễu Wi-Fi trên 3V3.
  - SCL/SDA = I2C0 (GPIO10/11), INT = GPIO12, **AD0 = GND** (0x68, mặc định ESP-Drone). XDA/XCL không dùng.
  - Mạch chính **không gắn điện trở kéo lên I2C0**: module đã có sẵn (kéo lên 3.3V của module).
- **Cách gắn (bắt buộc đúng chiều):** module nằm ở **mặt dưới** board, **mặt linh kiện (có chip) quay LÊN, hướng vào board**. Nhựa header 2.5mm nằm giữa hai board, linh kiện của module (cao khoảng 1.1mm) lọt trong khe đó.
  - Vì vậy **phải hàn header với phần nhựa nằm ở mặt có chip**, chân thò ra phía mặt có chip. Ngược với kiểu hàn để cắm breadboard. Nếu module đã hàn sẵn header kiểu breadboard thì phải gỡ ra hàn lại.
  - **Lật ngược module (chip quay xuống) thì thứ tự chân bị lật gương: INT của module dính VSYS, dễ cháy chip.** Cắm đúng chân VCC của module vào lỗ có chữ VCC.
  - Chân header xuyên lên, hàn ở mặt trên rồi cắt bớt. Ở mặt dưới module, cắt chân sát mặt module và dán một miếng Kapton để không cọ vào pin.
  - Thân module chìa về phía trước, chip MPU nằm khoảng 2.7mm trước tâm board.
- **Khung:** phần chữ X ở tâm đã bỏ. Tay bắt vào khung chữ nhật cao 4mm, chừa lỗ trống 25×31mm cho module. Boss vít khay pin giảm còn Ø5 để chừa 1mm hai bên module. Mặt dưới module cách mặt trên pin khoảng 1.7mm.
- **Chống rung:** 8 chân header cứng nên lót xốp giữa hai board không có tác dụng. Dùng ống đệm cao su ở 4 cột PCB và bộ lọc phần mềm.
- Nhiều GY-521 là hàng nhái: kiểm WHO_AM_I = 0x68 khi bring-up.

### 3.4 Driver motor (× 4)
- GPIO → **R 100Ω** → gate **AO3400A** (48mΩ @2.5V, 5.7A; SI2302 thường chỉ ~80mΩ / 2.6A cùng chân). Gate có **10k** kéo xuống GND để motor không giật lúc ESP khởi động.
- Motor (+) → VBAT, motor (−) → drain, source → GND.
- **PMEG4030ER** (3A, SOD-123W) chống ngược song song motor (cathode về VBAT). B5819W 1A không đủ, vì dòng xả qua diode đạt đỉnh bằng dòng motor.
- 2 pad hàn dây motor cho mỗi motor, đặt ở mép PCB theo hướng tay khung (45°).
- Đường VBAT/GND của motor rộng ≥ 0.8mm (1oz). GND motor nối về GND chung **tại một điểm gần cổng pin**.

### 3.5 Board cảm biến quang học (PMW3901 + VL53L1X)
- Rev A **dùng module có sẵn** (PMW3901 + VL53L1X trên một board, nguồn vào 3.3V và có LDO 1.8V riêng cho PMW3901). Lý do: PMW3901 cần VDD 1.8V riêng, tự làm board sẽ thêm LDO và linh kiện.
- Đầu nối trên mạch chính **J3 (1.0mm, 8 chân), từ chân 1**: **GND**, 3V3, MISO37, MOSI35, CLK36, CS34, SDA40, SCL41. Chân 1 (GND) nằm cạnh pad giữ của đầu nối. **Bấm cáp theo đúng thứ tự này** (đã đổi so với bản trước: GND lên chân 1).
- Khung có đế 20×20mm, 2 lỗ M2 cách 15mm, tham số `flow_sz` và `flow_hole`. **Đo module thật rồi sửa tham số trước khi in.**
- Firmware tự nhận: `ENABLE_POSITION_HOLD_MODE=y`, khởi tạo VL53L1X qua `I2C1_DEV` và PMW3901 qua `CONFIG_SPI_PIN_CS0`.

### 3.6 LED
- 3 LED trạng thái 0603 (xanh dương/đỏ/xanh lá) + R 1k, nối GPIO7/8/9.
- **LED show:** header 3 chân (VBAT, GND, DIN←GPIO13 qua 33Ω) để nối dải 2–4 WS2812-2020/SK6812-mini gắn trên vòng xích đạo. WS2812 chạy ở 3.5–4.2V từ pin 1S vẫn nhận mức logic 3.3V, nhưng **cần thử thực tế**.

---

## 4. PCB
- **36 × 44mm, 4 lớp, dày 1.0mm** (F.Cu / In1 GND / In2 VBAT / B.Cu; rev A nới từ 34 × 40 để đi dây thoáng, nặng thêm khoảng 0.4g), 4 lỗ M2 khoảng cách **28 × 34mm** (khớp cột trên khung). Nên dùng ống đệm cao su M2 chống rung cho IMU.
- In1 là GND kín, In2 là VBAT kín; mặt trên và mặt dưới đổ thêm GND. Vùng anten (phần module thò ra mép trước) không có đồng ở mọi lớp.
- Lụa mặt dưới góc: **Arden**.
- Mặt trên: ESP32-S3-MINI-1 phía mép trước, anten hướng ra ngoài; hàng lỗ GY-521 ngay sau tâm (module gắn mặt dưới); 4 MOSFET và diode ở 4 góc gần pad motor.

---

## 5. BOM mạch chính (rev B)

| Ref | Linh kiện | MPN gợi ý | Gói | SL |
|---|---|---|---|---|
| U1 | MCU | ESP32-S3-MINI-1-N8 | module | 1 |
| U2 | LDO 3.3V 500mA | ME6211C33M5G-N | SOT-23-5 | 1 |
| J9 | IMU | **module GY-521** (MPU-6050), hàn tay | header 1×8 2.54 | 1 |
| Q1–Q4 | N-MOSFET motor | **AO3400A** | SOT-23 | 4 |
| Q5 | P-MOSFET ideal-diode | AO3401A | SOT-23 | 1 |
| D1–D4 | Diode chống ngược motor | **PMEG4030ER** (hoặc SS34 SMA, nặng hơn) | SOD-123W | 4 |
| D5 | Diode VBUS | B5819W | SOD-123 | 1 |
| LED1–3 | LED B/R/G | — | 0603 | 3 |
| J1 | Cổng pin | **BT2.0** hoặc pad hàn | — | 1 |
| J2 | USB-C 16P | TYPE-C-31-M-12 hoặc tương đương | SMD | 1 |
| J3 | Cổng board cảm biến quang học | SH 1.0 8P đứng (BM08B-SRSS-TB) | SMD | 1 |
| J4 | Header LED WS2812 | SH 1.0 3P đứng (BM03B-SRSS-TB) | SMD | 1 |
| J5–J8 | Pad hàn dây motor M1–M4 | pad Arden, hàn tay | — | 4 |
| TP1–TP5 | Test pad EXT_IO1, U0TXD, U0RXD, BUZ+, BUZ− | — | — | 5 |
| SW1, SW2 | BOOT, RST | Nút 3×4 SMD | — | 2 |
| C100 | 220µF 6.3V polymer | — | 3528 (case B) | 1 |
| C | 10µF 16V | — | 0805 | 5 |
| C | 22µF 10V (VSYS) | — | 0805 | 1 |
| C4 | 4.7µF 10V (VBUS) | — | 0603 | 1 |
| C | 1µF (EN) | — | 0603 | 1 |
| C | 100nF | — | 0402 | 5 |
| R | 10k (gate × 4, EN, kéo lên GPIO0) | — | 0402 | 6 |
| R | 100k (chia áp × 2, gate PMOS kéo xuống × 1) | — | 0402 | 3 |
| R | 100Ω gate | — | 0402 | 4 |
| R | 4.7k pull-up I2C1 (cảm biến quang học) | — | 0402 | 2 |
| R | 5.1k CC | — | 0402 | 2 |
| R | 1k LED, 33Ω DIN | — | 0402 | 3 + 1 |

Mạch có **53 linh kiện SMD**, tất cả ở mặt trên. Pad pin, pad motor, test pad và module GY-521 là hàn tay (DNP). Mã LCSC của 6 linh kiện chính đã kiểm trên trang LCSC/JLC, xem `pcb/bom.csv`. Các linh kiện thụ động điền bằng BOM Tool của JLC.

**Mua ngoài:** 4× motor coreless 8520 (2 CW + 2 CCW, dây đỏ-xanh / trắng-đen), 4× cánh 65mm (2A + 2B, trục 0.8mm), pin LiPo 1S 550mAh **≥ 20C** ~60×17×8.5mm giắc **BT2.0**, dây velcro 10mm, module PMW3901 + VL53L1X, **module GY-521**, 4× ống đệm cao su M2, 6× vít M2×6.

---

## 6. Ngân sách khối lượng (đo từ STL, PETG đặc 100%)

| Phần | g |
|---|---|
| Khung (tay + ống motor + vòng xích đạo; rev B bỏ chữ X ở tâm, khung chữ nhật cao 4mm) | 10.2 |
| Khay pin | 2.2 |
| 12 gân | 9.6 |
| Hub trên + vòng đế | 4.7 |
| **Phần in** | **26.7** |
| 4 motor 8520 (~4.8g) + 4 cánh | ~21 |
| Pin 1S 550mAh | ~14 |
| PCB + linh kiện | ~4 |
| Module GY-521 + chân header | ~2.5 |
| Module cảm biến quang học | ~2 |
| Vít, dây, keo | ~2 |
| **AUW ước tính** | **~73g** |

Lực đẩy 8520 + 65mm ở 1S khoảng 30–38g/motor khi pin đầy, giảm khi pin sụt áp. Tổng 120–150g, nên **TWR ≈ 1.7–2.1**. Ước tính treo ở 50–55% ga, khoảng 5A, bay được khoảng 5 phút. Đủ để giữ vị trí trong nhà, nhưng **không dư**. Việc đầu tiên của Tester là đo lực đẩy thật bằng cân.

---

## 7. Firmware: việc cần làm
1. `idf.py set-target esp32s3` → menuconfig: giữ `TARGET_ESP32_S2_DRONE_V1_2`, bật `ENABLE_POSITION_HOLD_MODE`.
2. Hồ sơ motor mặc định là `MOTOR_BRUSHED_720`. Motor 8520 + 65mm nặng và mạnh hơn nên **phải tinh chỉnh lại thrust base + PID** (hoặc thêm hồ sơ `MOTOR_BRUSHED_8520`).
3. Thêm driver WS2812 (RMT) trên GPIO13 cho LED show. Kênh RMT không đụng LEDC motor.
4. **Phải viết thêm code cắt motor khi pin yếu**, không có sẵn để bật. Ngưỡng mặc định LOW 3.2V / CRITICAL 3.0V (`pm_esplane.h`), nhưng `pmSystemShutdown()` đang để trống và trạng thái lowPower vẫn gọi `systemSetCanFly(true)`. Cần làm: ≤ 3.4V thì cảnh báo + hạ cánh tự động, ≤ 3.2V thì tắt motor.
5. Kênh ADC đo pin bị cố định CH1 (`adc_esp32.c:43`), nên **không được đổi GPIO2**.
6. Không đổi sang module có PSRAM (N4R2) nếu chưa kiểm lại GPIO33–37.
7. **Hướng trục IMU (rev B):** GY-521 gắn mặt chip quay lên nên trục Z không bị đảo so với chip gắn thẳng trên board. Trục X/Y của module so với mũi drone có thể khác bố trí gốc của ESP-Drone (trục X của GY-521 vuông góc hay song song với hàng chân tuỳ lô).
   - Trước khi bay, kiểm trên máy thật: đặt drone nằm phẳng thì az ≈ +1g. Chúc mũi xuống, nghiêng phải, quay phải, rồi so dấu với quy ước firmware.
   - Nếu lệch thì sửa ánh xạ trục trong đoạn đọc MPU6050 (`sensors_mpu6050_*.c` trong `components/core/crazyflie/hal`).
   - Kiểm WHO_AM_I = 0x68.

---

## 8. Lắp lồng
1. In: khung (mặt đáy tay nằm trên bàn, **cần bàn in ≥ 200mm**), khay pin (lật ngược), 12 gân in phẳng, hub trên, vòng đế. PETG, 0.2mm, 3 perimeter, infill 100% cho gân.
2. Cắm 12 gân vào các khe chữ U trên vòng xích đạo.
3. Ấn hub trên và vòng đế vào tab đầu gân. **Rãnh là rãnh mù**: hub trên có nắp 0.8mm, vòng đế có sàn 0.8mm, nên khi hạ cánh lực đè lên sàn chứ không đẩy vòng đế tụt vào trong. Cố định thêm bằng một giọt keo epoxy.
4. **Bắt khay pin vào khung (2 vít M2) trước khi gắn PCB**, vì vít nằm dưới PCB. Pin luồn theo trục y, nằm đúng khe giữa 2 gân (`rib_phase = 15°`), giữ bằng dây velcro qua 4 cửa sổ trên thành khay.
5. Lỗ Ø54 ở vòng đế để cảm biến quang học + ToF nhìn xuống sàn. Không dán gì che lỗ này.
6. Khe hở thiết kế: mép cánh đến mặt trong lồng ở cao độ cánh là **7mm**, đến gân gần nhất 10.8mm. Đỉnh ống kẹp motor hạ xuống z = 8 để hub cánh không cọ.
7. **Giới hạn đã biết:** khe giữa các gân ở cao độ cánh khoảng 47mm, ngón tay trẻ em vẫn lọt tới đầu cánh. Nếu cần chống ngón tay thì thêm vòng ngang ở z ≈ 15 (khoảng +2.5g).
8. PMW3901 cần ≥ 80mm tới sàn, nhưng khi đậu chỉ còn khoảng 70mm. Dữ liệu cảm biến quang học khi drone nằm dưới đất là không hợp lệ, firmware chỉ nên dùng sau khi cất cánh.
