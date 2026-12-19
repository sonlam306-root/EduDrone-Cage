# PCB rev B: mạch chính EduDrone Cage (36 × 44mm, 4 lớp, dày 1.0mm)

> **Rev B so với rev A:** bỏ chip MPU-6050 QFN-24 (khó hàn tay, LCSC hết hàng). Thay bằng hàng 8 lỗ 2.54mm (J9) cho **module GY-521** gắn ở mặt dưới. Rev A không đặt.

![PCB rev B 4 lớp đã đi dây](../docs/images/pcb_rev_b_routed.png)
*Từ trái: F.Cu (linh kiện), In1 = GND kín, In2 = VBAT kín, B.Cu (tín hiệu + GND, khung module GY-521 trên lụa mặt dưới).*

## Trạng thái
| Bước | Trạng thái |
|---|---|
| Sơ đồ mạch (SKiDL) → netlist, ERC | ✅ ERC sạch |
| Viền, 4 lỗ M2 (28×34), luật JLC, lụa Arden mặt dưới | ✅ |
| Xếp lớp 4 lớp: F.Cu tín hiệu + GND / **In1 GND kín** / **In2 VBAT kín** / B.Cu tín hiệu + GND | ✅ |
| Vùng cấm Ø5.0 quanh 4 lỗ M2 (mọi lớp đồng), vùng anten không đồng ở mọi lớp | ✅ |
| Netclass: `POWER` 0.8mm cho `VBAT`, `MOT*_N`; `PWR04` 0.4mm cho `VBUS`, `VSYS` (dòng nhỏ, phải thoát được khỏi chân USB-C và SOT-23); `V3` 0.3mm cho `+3V3` | ✅ |
| Fanout trước khi autoroute (`prefanout.py`): pad pin 8 via, source MOSFET 4 via, catốt diode flyback 2 via, pad motor (+) 2 via trong pad, mọi pad GND/VBAT của linh kiện nhỏ 1 via | ✅ |
| **Đi dây** (`route4.sh`: Freerouting 1.9.0 + `finish_routing.py`) | ✅ **DRC: 0 chỗ chưa nối, 0 lỗi khe hở, 0 lỗi nối nhiệt** (chỉ còn cảnh báo lụa) |
| Gerber 4 lớp + khoan + paste + BOM + CPL | ✅ `python3 export_fab.py` → `pcb/fab/` |
| Reviewer rev B | ✅ mạch, mặt phẳng, nguồn VSYS cho GY-521, DRC, fab đạt. Lỗi chặn (lắp module chip quay xuống làm lật gương thứ tự chân) đã xử lý: chốt cách gắn **chip quay lên**, ghi rõ trên lụa và tài liệu |

## File
| File | Vai trò |
|---|---|
| `edudrone_cage_circuit.py` | **Nguồn sự thật của mạch** (SKiDL). Sửa mạch thì sửa ở đây |
| `edudrone_cage.net` | Netlist KiCad sinh từ file trên |
| `build_pcb.py` | Dựng lại `edudrone_cage.kicad_pcb`: viền, lỗ, 4 lớp, đặt linh kiện, gán net, mặt phẳng, vùng cấm, netclass |
| `prefanout.py` | Đặt sẵn via xuống mặt phẳng cho pad nguồn trước khi autoroute |
| `route4.sh` | Đi dây tự động: DSN → Freerouting 1.9.0 → `finish_routing.py` → DRC |
| `finish_routing.py` | Nạp kết quả Freerouting (SES), thêm via còn thiếu, khâu GND, đổ đồng, DRC |
| `export_fab.py` | Kiểm DRC rồi xuất Gerber/khoan/BOM/CPL. Còn lỗi thì dừng |
| `edudrone_cage.kicad_pcb` / `.kicad_pro` | Board KiCad 7 |
| `fp-lib-table` + `lib/` | Thư viện footprint của dự án: `Espressif` (ESP32-S3-MINI-1, lấy từ espressif/kicad-libraries, CC-BY-SA 4.0) và `Arden` (pad hàn motor/pin) |
| `mini1_pins.json` | Bảng 65 chân MINI-1 rút từ symbol chính hãng |
| `bom.csv` | BOM tay (giá, ghi chú nguồn mua). BOM/CPL cho JLC do `export_fab.py` sinh |

```bash
export KICAD7_SYMBOL_DIR=/usr/share/kicad/symbols
python3 edudrone_cage_circuit.py   # ERC + netlist
python3 build_pcb.py               # CHÚ Ý: ghi đè edudrone_cage.kicad_pcb, mất phần đi dây
FREEROUTING_JAR=~/freerouting-1.9.0.jar ./route4.sh   # cần java + xvfb-run
python3 export_fab.py
```
> Freerouting cho kết quả hơi khác nhau mỗi lần chạy. Nếu DRC còn chỗ chưa nối thì chạy lại `route4.sh`.
> Sửa tay trong KiCad thì **đừng chạy lại `build_pcb.py`** (sẽ mất phần đi dây).

## Bố trí (gốc = tâm PCB, −y = phía trước)
- **U1 ESP32-S3-MINI-1** ở mép trước, **vùng anten thò ra ngoài mép PCB**. Rule-area của footprint cấm đồng ở phần còn lại trên board, ở mọi lớp.
- **J9 = hàng 8 lỗ GY-521** ở y = +4 (ngay sau tâm), chân 1 (VCC) bên trái. Thứ tự: VCC, GND, SCL, SDA, XDA, XCL, AD0, INT; tên chân in ở cả hai mặt.
  - Module gắn **mặt dưới**, **mặt chip quay LÊN (vào board)**, nhựa header 2.5mm ở giữa, thân chìa về phía trước (khung 21×16 vẽ trên lụa mặt dưới). Chip MPU nằm khoảng (0, −2.7).
  - **Lật module chip quay xuống thì thứ tự chân bị lật gương: INT dính VSYS.** Header phải hàn với phần nhựa ở mặt có chip.
  - VCC = VSYS, AD0 = GND (0x68). Không có điện trở kéo lên I2C0 trên board (module có sẵn).
- 4 cụm motor (pad hàn + AO3400A + PMEG4030ER + R gate) ở 4 góc, pad motor sát mép trái/phải. M1 trước-phải, M2 sau-phải, M3 sau-trái, M4 trước-trái (khớp mixer ESP-Drone).
- **USB-C** ở mép sau, giữa. Pad pin (J1) phía sau-trái. Mạch nguồn (LDO U2, AO3401A Q5, B5819W D5) phía sau-phải.
- **J3** = cổng board cảm biến quang học (SH 1.0, 8P đứng) ở mép trái. **Chân 1 = GND** (cạnh pad giữ), rồi 3V3, MISO, MOSI, SCK, CS0, SDA1, SCL1. **Bấm cáp theo thứ tự này.**
- J4 = cổng WS2812 (SH 3P đứng) ở mép phải. J5–J8 = pad motor M1–M4.
- C1 (100nF) và **C2 (10µF) sát chân 3 (3V3) của U1**.
- Dấu +/− của pad motor nằm phía trong pad (không bị mép board cắt).
- Lụa **Arden** ở góc dưới mặt dưới (B.SilkS, chữ lật).

## Đường nguồn
- **VBAT:** J1.1 → 8 via → mặt phẳng In2 → via trong pad (+) của J5–J8 và via của C100, Q5.
- **GND motor:** source AO3400A → 4 via mỗi con → mặt phẳng In1 → 8 via → J1.2.
- **3V3:** U2 → U1 chân 3 đi vết 0.3mm dài khoảng 52mm (phải vòng qua vùng MPU). Sụt áp ước tính khoảng 40–50mV khi Wi-Fi phát; C1 100nF + C2 10µF ngay chân 3 đỡ xung. Rev B nên dời LDO lên gần U1.
- **MOTn_N** (drain → pad motor → diode): 0.8mm (đoạn vào chân SOT-23 hẹp hơn theo bề rộng pad).
- Pad motor J5–J8 có **via ngay trong pad (+)**: pad này hàn dây bằng tay, footprint không có lớp paste (stencil không có lỗ ở J1, J5–J8), nên via trong pad không gây hút thiếc khi reflow.

## Lưu ý đặt hàng
- **PCBA một mặt** (mọi SMD ở mặt trên). J1, J5–J8, J9 (GY-521), TP1–TP5 đã đánh dấu loại khỏi BOM/CPL.
- Tụ C100 polymer 220µF loại 3528 (case B), chọn polymer, **không dùng tantalum MnO2**.
- CPL dùng **cùng gốc toạ độ với Gerber** (toạ độ tuyệt đối, Y lật lên). Vẫn nên kiểm xoay trên trình xem của JLC, nhất là U1, Q, D và J2.
- BOM mới có mã LCSC cho 7 linh kiện chính. Linh kiện thụ động (R/C 0402/0805) điền bằng BOM Tool của JLC nếu đặt PCBA; tự lắp thì không cần.

## Đặt hàng (giống KD-GW: PCB + stencil thép, tự lắp; hoặc JLC lắp sẵn)
```bash
python3 export_fab.py     # tự chạy DRC trước; còn lỗi hoặc chưa đi dây xong thì dừng, không xuất
```
Kết quả nằm trong `pcb/fab/`: `EduDrone-Cage-revB-gerber.zip`, `-BOM.csv`, `-CPL.csv` và `drc.rpt`.

**Thông số đặt PCB trên JLC**
| Mục | Chọn |
|---|---|
| Base material / Layers | FR-4 / **4** |
| Kích thước | 36 × 44 mm (tự nhận từ Gerber) |
| PCB Thickness | **1.0 mm** |
| Impedance control / Layer stackup | Không cần / để mặc định của JLC (JLC04101H-7628) |
| Outer / inner copper | 1 oz / 0.5 oz (mặc định) |
| Via covering | Tented (mặc định) |
| Surface Finish | **ENIG**: phẳng, dễ hàn pad LGA của ESP32-S3-MINI-1 và 0402. HASL lồi, dễ gây chập/hở |
| Min via | 0.3 mm khoan / 0.6 mm pad |
| Mark on PCB | **Remove Mark**: không in mã đơn JLC lên board (board chỉ có chữ Arden) |

**Stencil (tự lắp như KD-GW)**
- Đặt **SMT-Stencil**, chỉ mặt **Top** (mọi SMD ở mặt trên), thép **0.10 mm**. 0402 và LGA cần lớp paste mỏng.
- Lớp paste lấy từ `F_Paste` trong zip Gerber.
- Thứ tự hàn gợi ý: in paste → đặt U1 trước → linh kiện nhỏ → hot plate/hot air → kiểm 3V3 không chập GND → hàn tay GY-521 (mặt dưới, **chip quay lên vào board**, cắm đúng VCC vào lỗ có chữ VCC; cắt chân sát mặt dưới module, dán Kapton) → hàn J1, J5–J8 (pad dây) → cắm USB.

**Hoặc JLC lắp sẵn (PCBA)**: tải thêm BOM + CPL. Kiểm xoay linh kiện trên trình xem của JLC.

**GY-521:** ESP-Drone chỉ có driver MPU6050, nên module GY-521 chạy với firmware sẵn có. Chip quay lên nên trục Z không đảo; vẫn phải kiểm hướng X/Y so với mũi drone, xem `hardware/HARDWARE.md` mục 7. Kiểm `WHO_AM_I = 0x68` khi lên mạch vì hàng nhái nhiều.
