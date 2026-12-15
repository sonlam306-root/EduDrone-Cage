# PCB rev A: mạch chính EduDrone Cage (34 × 40mm, 2 lớp, dày 1.0mm)

![Bố trí rev A](../docs/images/pcb_rev_a_placement.png)
*Trái: bố trí (Fab/courtyard). Giữa: mặt trên, vành ngoài là VBAT, lõi là GND. Phải: mặt dưới GND kín (nhìn lật).*

## Trạng thái
| Bước | Trạng thái |
|---|---|
| Sơ đồ mạch (SKiDL) → netlist, ERC | ✅ ERC sạch |
| Viền, 4 lỗ M2 (28×34), luật JLC, lụa Arden mặt dưới | ✅ |
| Đổ đồng: B.Cu = GND kín; F.Cu = **VBAT vành ngoài** (pad pin → 4 cụm motor, ưu tiên 1) + GND lõi giữa | ✅ |
| Netclass `POWER` 0.8mm gán theo mẫu tên net: `VBAT`, `VSYS`, `VBUS`, `MOT*_N` | ✅ |
| Đặt 70 footprint (60 JLC lắp, 10 hàn tay/test pad DNP) | ✅ DRC: không chồng courtyard, không vi phạm khoảng cách đồng–mép |
| Reviewer vòng 2 | ✅ đối chiếu 65 chân U1, symbol↔footprint, mạch nguồn: không có lỗi chặn |
| **Đi dây** | 🟡 **gần xong**: Freerouting 1.9.0 + `finish_routing.py`. 776 đoạn, 131 via, GND đổ đồng 2 lớp. DRC còn **1 chỗ hở: pad 2 (GND) của C2** (khoanh tím trong `docs/images/pcb_rev_a_routed.png`) |
| Gerber + CPL cho JLC | ⏳ sau khi đi dây |

## File
| File | Vai trò |
|---|---|
| `edudrone_cage_circuit.py` | **Nguồn sự thật của mạch** (SKiDL). Sửa mạch thì sửa ở đây |
| `edudrone_cage.net` | Netlist KiCad sinh từ file trên |
| `build_pcb.py` | Dựng lại `edudrone_cage.kicad_pcb`: viền, lỗ, đặt linh kiện, gán net, vùng GND |
| `edudrone_cage.kicad_pcb` / `.kicad_pro` | Board KiCad 7, mở để đi dây |
| `fp-lib-table` + `lib/` | Thư viện footprint của dự án: `Espressif` (ESP32-S3-MINI-1, lấy từ espressif/kicad-libraries, CC-BY-SA 4.0) và `Arden` (pad hàn motor/pin) |
| `mini1_pins.json` | Bảng 65 chân MINI-1 rút từ symbol chính hãng |
| `bom.csv` | BOM cho JLC, đã loại phần DNP. Mã LCSC của 7 linh kiện chính đã kiểm; linh kiện thụ động và PMEG4030ER điền bằng BOM Tool của JLC |

```bash
export KICAD7_SYMBOL_DIR=/usr/share/kicad/symbols
python3 edudrone_cage_circuit.py   # ERC + netlist
python3 build_pcb.py               # CHÚ Ý: ghi đè edudrone_cage.kicad_pcb, mất phần đi dây
```
> Đã bắt đầu đi dây trong KiCad thì **đừng chạy lại `build_pcb.py`**. Sửa mạch xong thì dùng *Tools → Update PCB from Netlist* (nhập `edudrone_cage.net`).

## Bố trí (gốc = tâm PCB, −y = phía trước)
- **U1 ESP32-S3-MINI-1** ở mép trước, **vùng anten thò ra ngoài mép PCB**. Rule-area của footprint cấm đồng ở phần còn lại trên board.
- **U3 MPU-6050** ở tâm (0, 0), trùng tâm khung.
- 4 cụm motor (pad hàn + AO3400A + PMEG4030ER + R gate) ở 4 góc, pad motor sát mép trái/phải. M1 trước-phải, M2 sau-phải, M3 sau-trái, M4 trước-trái (khớp mixer ESP-Drone).
- **USB-C** ở mép sau, giữa. Pad pin (J2) ở góc sau-trái. Mạch nguồn (LDO, AO3401A, B5819W) ở giữa phía sau.
- J3 = cổng board cảm biến quang học (SH 8P đứng) ở mép trái. J4 = cổng WS2812 (SH 3P đứng) ở mép phải. J5–J8 = pad motor M1–M4.
- Ref khớp `hardware/HARDWARE.md`: Q1–Q4 MOSFET motor, Q5 AO3401A, D1–D4 PMEG4030ER, D5 B5819W, J1 pin, J2 USB-C, C100 polymer 220µF.
- Các linh kiện nhỏ do script tự đặt quanh "neo" của chúng (tụ 3V3 sát chân 3, RC của EN sát chân 45, cầu chia áp pin sát GPIO2, R gate sát MOSFET). **Đây là vị trí gợi ý**, cứ xê dịch khi đi dây.
- Lụa **Arden** ở góc dưới mặt dưới (B.SilkS, chữ lật).

## Hướng dẫn đi dây (bắt buộc)
1. **VBAT và GND motor:** VBAT đã đổ sẵn trên F.Cu thành vành ngoài, nối J1 → 4 cụm motor. Giữ vành liền, rộng ≥ 3mm, đừng để đường tín hiệu cắt ngang. Nối C100 vào vành bằng đường ngắn. Đường về GND motor (source AO3400A) đi bằng via xuống mặt B (GND kín). Netclass `POWER` = 0.8mm là mức tối thiểu cho nhánh từng motor.
2. **Đường MOTn_N** (drain → pad motor → diode): ngắn, ≥ 0.8mm.
3. **MPU-6050:** không đặt via dưới chip, không cho đường VBAT/motor chạy dưới hoặc sát U3. Tụ REGOUT/CPOUT/VDD sát chân.
4. **USB D+/D−:** chạy cặp song song, ngắn, cùng lớp.
5. **3V3:** từ U2 đi đường 0.4–0.5mm tới chân 3 của U1. Tụ 10µF + 100nF (C1/C2) sát chân 3.
6. **Anten:** không đi dây và không đổ đồng trong rule-area. Board đã cắt đúng mép.
7. Khâu via GND (stitching) quanh mép board và quanh các cụm motor, bước khoảng 3mm.
8. Xong thì chạy DRC trong KiCad, *Edit → Fill All Zones*, rồi xuất Gerber + CPL (plugin JLC hoặc *Fabrication Outputs*).

## Lưu ý đặt hàng
- **PCBA một mặt** (mọi SMD ở mặt trên). J1, J5–J8, TP1–TP5 đã đánh dấu loại khỏi BOM/CPL.
- Tụ C4 polymer 220µF loại 3528 (case B), chọn polymer, **không dùng tantalum MnO2**.
- **MPU-6050 (C24112) đang hết hàng trên LCSC, giá khoảng 12.7 USD.** Kiểm tồn kho trước khi đặt, hoặc cân nhắc đổi IMU (nhớ đổi driver firmware).
- File CPL xuất sau khi đi dây, bằng plugin JLC hoặc *Fabrication Outputs → Component Placement*, rồi kiểm xoay trong trình xem của JLC.

## Việc còn lại trước khi đặt: nối pad GND của C2 (mở KiCad, khoảng 5 phút)
1. Mở `edudrone_cage.kicad_pcb` bằng KiCad 7 trở lên, nhấn **B** để đổ lại đồng.
2. Chọn công cụ đi dây (**X**), bật chế độ *Shove* (Route → Interactive Router Settings → Mode: Shove).
3. Kéo một đoạn GND 0.25mm từ pad 2 của **C2** (góc trên-trái, cạnh M4) sang pad GND **63 của U1** (góc dưới-trái module), hoặc tới via GND gần nhất. Router sẽ tự đẩy các đường +3V3/MOT4/I2C bên cạnh.
4. Nhấn **B** lần nữa, chạy *Inspect → Design Rules Checker*: `unconnected_items` phải về 0.
5. `git push` lên nhánh `pcb-rev-a`. Sau đó chạy `python3 export_fab.py` (hoặc nhắn Claude chạy + Reviewer soát).

## Đặt hàng (giống KD-GW: PCB + stencil thép, tự lắp; hoặc JLC lắp sẵn)
Sau khi đi dây xong và DRC sạch:
```bash
python3 export_fab.py     # tự chạy DRC trước; còn lỗi hoặc chưa đi dây xong thì dừng, không xuất
```
Kết quả nằm trong `pcb/fab/`: `EduDrone-Cage-revA-gerber.zip`, `-BOM.csv`, `-CPL.csv` và `drc.rpt`.

**Thông số đặt PCB trên JLC**
| Mục | Chọn |
|---|---|
| Base material / Layers | FR-4 / 2 |
| Kích thước | 34 × 40 mm (tự nhận từ Gerber) |
| PCB Thickness | **1.0 mm** |
| Surface Finish | **ENIG**: phẳng, dễ hàn QFN-24 0.5mm (MPU) và pad LGA của ESP32-S3-MINI-1. HASL lồi, dễ gây chập/hở |
| Min via | 0.3 mm khoan / 0.6 mm pad (POWER 0.4/0.8) |
| Mark on PCB | **Remove Mark**: không in mã đơn JLC lên board (board chỉ có chữ Arden) |

**Stencil (tự lắp như KD-GW)**
- Đặt **SMT-Stencil**, chỉ mặt **Top** (mọi SMD ở mặt trên), thép **0.10 mm**. 0402, QFN 0.5mm và LGA cần lớp paste mỏng; 0.12mm dễ chập chân MPU.
- Lớp paste lấy từ `F_Paste` trong zip Gerber.
- Thứ tự hàn gợi ý: in paste → đặt U1, U3 trước → linh kiện nhỏ → hot plate/hot air → hàn tay J1, J5–J8 (pad dây) → kiểm 3V3 không chập GND trước khi cắm USB.

**Hoặc JLC lắp sẵn (PCBA)**: tải thêm BOM + CPL. Kiểm xoay linh kiện trên trình xem của JLC, nhất là U1, U3, Q, D và J2.

**MPU-6050:** ESP-Drone chỉ có driver MPU6050 (`components/drivers/i2c_devices/mpu6050`), nên giữ nguyên chip để khỏi sửa firmware. LCSC đang hết hàng (C24112): mua chip QFN-24 rời ở nhà cung cấp tin cậy và kiểm `WHO_AM_I = 0x68` khi lên mạch, vì hàng nhái rất nhiều.
