#!/usr/bin/env python3
"""
EduDrone Cage, mạch chính rev A. Nguồn sự thật của sơ đồ mạch (SKiDL → netlist KiCad 7).

    export KICAD7_SYMBOL_DIR=/usr/share/kicad/symbols
    python3 edudrone_cage_circuit.py        # -> edudrone_cage.net + ERC

Bám theo hardware/HARDWARE.md v0.2. Bảng chân giữ đúng mặc định ESP-Drone
TARGET_ESP32_S2_DRONE_V1_2 (main/Kconfig.projbuild) cho target esp32s3.
"""
import json, os
from skidl import *

set_default_tool(KICAD7)
HERE = os.path.dirname(os.path.abspath(__file__))

FP_R   = "Resistor_SMD:R_0402_1005Metric"
FP_C   = "Capacitor_SMD:C_0402_1005Metric"
FP_C06 = "Capacitor_SMD:C_0603_1608Metric"
FP_C08 = "Capacitor_SMD:C_0805_2012Metric"
FP_LED = "LED_SMD:LED_0603_1608Metric"

_n = {"R": 0, "C": 0}
def R(v, a, b, fp=FP_R, near=None):
    """near: neo đặt linh kiện cho build_pcb.py ("U1:<pad>" hoặc "NET:<net>")."""
    _n["R"] += 1
    r = Part("Device", "R", value=v, footprint=fp, tag=f"R{_n['R']}"); r[1] += a; r[2] += b; r.near = near; return r
def C(v, a, b, fp=FP_C, near=None):
    """near: ref linh kiện mà tụ phải đặt sát (dùng cho build_pcb.py)."""
    _n["C"] += 1
    c = Part("Device", "C", value=v, footprint=fp, tag=f"C{_n['C']}"); c[1] += a; c[2] += b; c.near = near; return c

# ---------------------------------------------------------------- nets
GND, VBAT, VBUS, VSYS, V3 = Net("GND"), Net("VBAT"), Net("VBUS"), Net("VSYS"), Net("+3V3")
for n in (GND, VBAT, VBUS, VSYS, V3): n.drive = POWER
USB_DP, USB_DN = Net("USB_D+"), Net("USB_D-")

# ---------------------------------------------------------------- ESP32-S3-MINI-1 (pin map từ espressif/kicad-libraries)
pinmap = json.load(open(os.path.join(HERE, "mini1_pins.json")))
mini = Part(tool=SKIDL, name="ESP32-S3-MINI-1", ref_prefix="U", dest=TEMPLATE,
            footprint="Espressif:ESP32-S3-MINI-1",
            pins=[Pin(num=k, name=v.split("/")[0] if not v.startswith(("SPI", "MT", "U0")) else
                      [s for s in v.split("/") if s.startswith("GPIO")][0],
                      func=Pin.types.PASSIVE) for k, v in pinmap.items()])
U1 = mini(value="ESP32-S3-MINI-1-N8", ref="U1", tag="U1")

for p in U1.pins:
    if p.name == "GND": p += GND
U1["3V3"] += V3
C("100n", V3, GND, near="U1:3"); C("10u 16V", V3, GND, FP_C08, near="U1:3")

# EN: RC + nút RST
EN = Net("EN"); U1["EN"] += EN
R("10k", V3, EN, near="U1:45"); C("1u", EN, GND, FP_C06, near="U1:45")
SW_RST = Part("Switch", "SW_Push", value="RST", footprint="Button_Switch_SMD:SW_SPST_B3U-1000P", ref="SW2", tag="SW2"); SW_RST[1, 2] += EN, GND
BOOT = Net("BOOT"); U1[f"GPIO{0}"] += BOOT
SW_BOOT = Part("Switch", "SW_Push", value="BOOT", footprint="Button_Switch_SMD:SW_SPST_B3U-1000P", ref="SW1", tag="SW1")
SW_BOOT[1, 2] += BOOT, GND
R("10k", V3, BOOT, near="U1:4")                       # kéo lên GPIO0 ngoài

U1[f"GPIO{19}"] += USB_DN; U1[f"GPIO{20}"] += USB_DP

# ---------------------------------------------------------------- USB-C
J2 = Part("Connector", "USB_C_Receptacle_USB2.0_16P", value="TYPE-C-31-M-12", ref="J2", tag="J2", footprint="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12")
J2["A4", "A9", "B4", "B9"] += VBUS
J2["A1", "A12", "B1", "B12", "S1"] += GND
J2["A6", "B6"] += USB_DP          # nối A6-B6 / A7-B7: cắm xoay chiều nào cũng nhận
J2["A7", "B7"] += USB_DN
CC1, CC2 = Net("CC1"), Net("CC2"); J2["A5"] += CC1; J2["B5"] += CC2
R("5.1k", CC1, GND); R("5.1k", CC2, GND)
C("4.7u 10V", VBUS, GND, FP_C06, near="NET:VBUS")
J2["A8"] += NC; J2["B8"] += NC

# ---------------------------------------------------------------- Nguồn
J1 = Part("Connector_Generic", "Conn_01x02", value="BATT 1S (BT2.0)", footprint="Arden:Pad_Battery_1x02_P4.0mm", ref="J1", tag="J1")
J1.dnp = True
J1[1, 2] += VBAT, GND
Cb = Part("Device", "C_Polarized", value="220u 6.3V polymer", footprint="Capacitor_Tantalum_SMD:CP_EIA-3528-21_Kemet-B", ref="C100", tag="C100")
Cb[1, 2] += VBAT, GND
C("10u 16V", VBAT, GND, FP_C08, near="MOT_F"); C("10u 16V", VBAT, GND, FP_C08, near="MOT_R")

# Ideal-diode AO3401A: D=VBAT, S=VSYS, G=VBUS (nối thẳng) + 100k kéo xuống
Q5 = Part("Transistor_FET", "AO3401A", footprint="Package_TO_SOT_SMD:SOT-23", ref="Q5", tag="Q5")
Q5["D"] += VBAT; Q5["S"] += VSYS; Q5["G"] += VBUS
R("100k", VBUS, GND)
D5 = Part("Device", "D_Schottky", value="B5819W", footprint="Diode_SMD:D_SOD-123", ref="D5", tag="D5")
D5["A"] += VBUS; D5["K"] += VSYS

U2 = Part("Regulator_Linear", "AP2112K-3.3", value="ME6211C33M5G-N", footprint="Package_TO_SOT_SMD:SOT-23-5", ref="U2", tag="U2")
U2["VIN", "EN"] += VSYS; U2["GND"] += GND; U2["VOUT"] += V3; U2["NC"] += NC
C("10u 16V", VSYS, GND, FP_C08, near="LDO"); C("22u 10V", VSYS, GND, FP_C08, near="LDO")
C("10u 16V", V3, GND, FP_C08, near="LDO"); C("100n", V3, GND, near="LDO")

VSENSE = Net("VBAT_SENSE"); U1[f"GPIO{2}"] += VSENSE           # ADC1_CH1, cố định trong adc_esp32.c
R("100k", VBAT, VSENSE, near="U1:6"); R("100k", VSENSE, GND, near="U1:6"); C("100n", VSENSE, GND, near="U1:6")

# ---------------------------------------------------------------- IMU MPU-6050 (I2C0: SDA11 SCL10, INT12)
SDA0, SCL0, MPU_INT = Net("I2C0_SDA"), Net("I2C0_SCL"), Net("MPU_INT")
U1[f"GPIO{11}"] += SDA0; U1[f"GPIO{10}"] += SCL0; U1[f"GPIO{12}"] += MPU_INT
# Rev B: IMU là module GY-521 (MPU-6050) hàn rời. Module gắn ở MẶT DƯỚI board, mặt linh kiện (chip) quay LÊN
# vào board, nhựa header 2.5mm nằm giữa; 8 chân header xuyên lên mặt trên. GY-521 có LDO 3.3V và điện trở kéo lên I2C riêng.
J9 = Part("Connector_Generic", "Conn_01x08", value="GY-521 (MPU-6050)", ref="J9", tag="J9",
          footprint="Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical")
J9[1:8] += VSYS, GND, SCL0, SDA0, NC, NC, GND, MPU_INT   # VCC GND SCL SDA XDA XCL AD0 INT
# XDA/XCL (I2C phụ) không dùng: lỗ vẫn có để hàn giữ chân module.
J9.dnp = True     # chân header đi theo module, tự hàn tay -> không nằm trong BOM/CPL
# VCC lấy VSYS (3.5–4.7V) cho LDO riêng của module -> nguồn IMU tách khỏi nhiễu Wi-Fi của 3V3.
# AD0 buộc GND -> địa chỉ 0x68 (mặc định của ESP-Drone). Không gắn pull-up I2C0 trên mạch chính (module đã có).

# ---------------------------------------------------------------- 4 driver motor (AO3400A + PMEG4030ER)
for i, gpio in enumerate([5, 6, 3, 4], start=1):
    pwm, gate, mneg = Net(f"MOT{i}_PWM"), Net(f"MOT{i}_G"), Net(f"MOT{i}_N")
    U1[f"GPIO{gpio}"] += pwm
    R("100", pwm, gate, near=f"NET:MOT{i}_G"); R("10k", gate, GND, near=f"NET:MOT{i}_G")
    q = Part("Transistor_FET", "AO3400A", footprint="Package_TO_SOT_SMD:SOT-23", ref=f"Q{i}", tag=f"Q{i}")
    q["G"] += gate; q["S"] += GND; q["D"] += mneg
    d = Part("Device", "D_Schottky", value="PMEG4030ER", footprint="Diode_SMD:Nexperia_CFP3_SOD-123W", ref=f"D{i}", tag=f"D{i}")
    d["A"] += mneg; d["K"] += VBAT
    m = Part("Connector_Generic", "Conn_01x02", value=f"M{i}", footprint="Arden:Pad_Motor_1x02_P2.2mm", ref=f"J{4+i}", tag=f"JM{i}")
    m.dnp = True
    m[1] += VBAT; m[2] += mneg

# ---------------------------------------------------------------- LED trạng thái (cực dương, active-high)
for k, (gpio, col) in enumerate([(7, "BLUE"), (8, "RED"), (9, "GREEN")], start=1):
    n, a = Net(f"LED_{col}"), Net(f"LED_{col}_A")
    U1[f"GPIO{gpio}"] += n
    R("1k", n, a)
    l = Part("Device", "LED", value=col, footprint=FP_LED, ref=f"LED{k}", tag=f"LED{k}"); l["A"] += a; l["K"] += GND

# ---------------------------------------------------------------- Board cảm biến quang học PMW3901 + VL53L1X
MISO, MOSI, SCK, CS0 = Net("SPI_MISO"), Net("SPI_MOSI"), Net("SPI_CLK"), Net("SPI_CS0")
SDA1, SCL1 = Net("I2C1_SDA"), Net("I2C1_SCL")
U1[f"GPIO{37}"] += MISO; U1[f"GPIO{35}"] += MOSI; U1[f"GPIO{36}"] += SCK; U1[f"GPIO{34}"] += CS0; U1[f"GPIO{40}"] += SDA1; U1[f"GPIO{41}"] += SCL1
J3 = Part("Connector_Generic", "Conn_01x08", value="FLOW (PMW3901+VL53L1X)", ref="J3", tag="J3",
          footprint="Connector_JST:JST_SH_BM08B-SRSS-TB_1x08-1MP_P1.00mm_Vertical")
J3[1:8] += GND, V3, MISO, MOSI, SCK, CS0, SDA1, SCL1     # GND ở chân 1, sát pad MP (GND)
if "MP" in [p.num for p in J3.pins]: J3["MP"] += GND
R("4.7k", V3, SDA1); R("4.7k", V3, SCL1)

# ---------------------------------------------------------------- LED show WS2812 (ngoài ESP-Drone)
DIN, DIN_R = Net("WS2812_DIN"), Net("WS2812_DIN_R")
U1[f"GPIO{13}"] += DIN_R; R("33", DIN_R, DIN)
J4 = Part("Connector_Generic", "Conn_01x03", value="WS2812", ref="J4", tag="J4",
          footprint="Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical")
J4[1:3] += VBAT, GND, DIN
if "MP" in [p.num for p in J4.pins]: J4["MP"] += GND

# ---------------------------------------------------------------- Test pad dự phòng
for k, (name, gpio) in enumerate([("EXT_IO1", 1), ("U0TXD", 43), ("U0RXD", 44), ("BUZ+", 39), ("BUZ-", 38)], start=1):
    n = Net(name.replace("+", "_P").replace("-", "_N")); U1[f"GPIO{gpio}"] += n
    tp = Part("Connector", "TestPoint", value=name, footprint="TestPoint:TestPoint_Pad_1.0x1.0mm", ref=f"TP{k}", tag=f"TP{k}"); tp[1] += n
    tp.dnp = True

# Chân không dùng của module -> NC
for p in U1.pins:
    if not p.nets: p += NC

if __name__ == "__main__":
    ERC()
    generate_netlist(file_=os.path.join(HERE, "edudrone_cage.net"))
