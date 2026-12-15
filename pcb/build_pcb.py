#!/usr/bin/env python3
"""
Dựng edudrone_cage.kicad_pcb từ mạch SKiDL: viền 34x40, 4 lỗ M2 (28x34), đặt linh kiện theo khối,
gán net (ratsnest), đổ GND 2 lớp, luật JLC, lụa Arden mặt dưới. CHƯA đi dây: đi dây trong KiCad.

    export KICAD7_SYMBOL_DIR=/usr/share/kicad/symbols
    python3 build_pcb.py
Toạ độ trong file này: mm, gốc = tâm PCB, +y = phía SAU drone (USB), -y = phía TRƯỚC (anten).
"""
import os, sys, math, importlib.util
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "edudrone_cage.kicad_pcb")
SYS_FP = "/usr/share/kicad/footprints"
LIBS = {"Espressif": os.path.join(HERE, "lib/Espressif.pretty"), "Arden": os.path.join(HERE, "lib/Arden.pretty")}

W, H = 34.0, 40.0            # PCB
HOLE_DX, HOLE_DY = 28.0, 34.0
OX, OY = 100.0, 100.0        # gốc trên trang KiCad

# ---- nạp mạch SKiDL
spec = importlib.util.spec_from_file_location("circ", os.path.join(HERE, "edudrone_cage_circuit.py"))
circ = importlib.util.module_from_spec(spec); spec.loader.exec_module(circ)
import builtins; default_circuit = builtins.default_circuit
parts = default_circuit.parts

def mm(x, y): return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))

board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth = pcbnew.FromMM(0.127)
ds.m_MinClearance = pcbnew.FromMM(0.127)
ds.m_ViasMinSize = pcbnew.FromMM(0.45)
ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
ds.SetBoardThickness(pcbnew.FromMM(1.0))
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetTrackWidth(pcbnew.FromMM(0.2)); nc.SetClearance(pcbnew.FromMM(0.15))
nc.SetViaDiameter(pcbnew.FromMM(0.6)); nc.SetViaDrill(pcbnew.FromMM(0.3))
pwr = pcbnew.NETCLASS("POWER"); pwr.SetTrackWidth(pcbnew.FromMM(0.8)); pwr.SetClearance(pcbnew.FromMM(0.2))
pwr.SetViaDiameter(pcbnew.FromMM(0.8)); pwr.SetViaDrill(pcbnew.FromMM(0.4))
ds.m_NetSettings.m_NetClasses["POWER"] = pwr

# ---- viền
def edge_line(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(mm(x1, y1)); s.SetEnd(mm(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)
r = 2.0   # bo góc
for (x1, y1, x2, y2) in [(-W/2+r, -H/2, W/2-r, -H/2), (W/2, -H/2+r, W/2, H/2-r), (W/2-r, H/2, -W/2+r, H/2), (-W/2, H/2-r, -W/2, -H/2+r)]:
    edge_line(x1, y1, x2, y2)
for cx, cy, a0 in [(W/2-r, -H/2+r, 0), (W/2-r, H/2-r, 90), (-W/2+r, H/2-r, 180), (-W/2+r, -H/2+r, 270)]:
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1))
    a = math.radians(a0 - 90)
    s.SetCenter(mm(cx, cy)); s.SetStart(mm(cx + r*math.cos(a), cy + r*math.sin(a))); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    board.Add(s)

# ---- nets
netcodes = {}
def net(name):
    if name not in netcodes:
        ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); netcodes[name] = ni
    return netcodes[name]
POWER_NETS = {"VBAT", "GND", "VSYS", "VBUS", "+3V3"} | {f"MOT{i}_N" for i in range(1, 5)}

# ---- footprint
fps, boxes = {}, []
def load(fpname):
    lib, name = fpname.split(":")
    return pcbnew.FootprintLoad(LIBS.get(lib, os.path.join(SYS_FP, lib + ".pretty")), name)

for p in parts:
    f = load(p.footprint); f.SetReference(p.ref); f.SetValue(str(p.value))
    for pin in p.pins:
        if not pin.nets: continue
        n = pin.nets[0].name
        if n.startswith("NC") or n == "": continue
        for pad in f.Pads():
            if pad.GetNumber() == str(pin.num): pad.SetNet(net(n))
    # pad MP / EP không có trong symbol -> GND
    for pad in f.Pads():
        if pad.GetNumber() in ("MP", "") and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and pad.GetNetCode() == 0 and "Conn" in p.name:
            pad.SetNet(net("GND"))
    board.Add(f); fps[p.ref] = (p, f)

for nm in netcodes:
    if nm in POWER_NETS: netcodes[nm].SetNetClass(pwr) if hasattr(netcodes[nm], "SetNetClass") else None

def nets_of(p): return {pin.nets[0].name for pin in p.pins if pin.nets}
def find(pred):
    return [ref for ref, (p, f) in fps.items() if pred(p)]

def place(ref, x, y, rot=0, back=False):
    p, f = fps[ref]
    f.SetPosition(mm(x, y)); f.SetOrientationDegrees(rot)
    if back: f.Flip(f.GetPosition(), False)
    fps[ref] = (p, f); placed.add(ref)

placed = set()
def by_value(v): return find(lambda p: str(p.value) == v)[0]
def by_net_pin(cls_name, netname):
    return find(lambda p: p.name == cls_name and netname in nets_of(p))[0]

# ---- linh kiện chính
place("U1", 0, -11.7)                                   # anten (rule-area) thò ra mép trước
place(find(lambda p: p.name == "MPU-6050")[0], 0, 2.6)  # tâm khối lượng
place(find(lambda p: "USB_C" in p.name)[0], 0, 16.4)    # miệng cổng ra mép sau
place(by_value("BATT 1S (BT2.0)"), -9.2, 15.0, 90)
place(by_value("FLOW (PMW3901+VL53L1X)"), -13.6, -1.3, 90)
place(by_value("WS2812"), 13.6, 0.5, 270)
place(by_value("ME6211C33M5G-N"), 3.2, 8.4, 0)
place(find(lambda p: p.name == "AO3401A")[0], 8.6, 17.4, 0)
place(find(lambda p: str(p.value) == "B5819W")[0], 7.4, 13.0, 90)
place(find(lambda p: p.name == "C_Polarized")[0], -4.8, 8.4, 0)
place(by_value("BOOT"), 5.4, -1.4, 0)
place(by_value("RST"), -5.4, -1.4, 0)

# 4 cụm motor: (pad x,y,rot), (Q x,y), (D x,y,rot)
MOT = {1: ((15.2, -11.0, 90), (11.4, -12.4), (11.4, -9.0, 0)),     # trước-phải
       2: ((15.2, 9.0, 90),   (11.6, 7.0),   (11.4, 10.2, 0)),     # sau-phải
       3: ((-15.2, 9.0, 270), (-11.6, 7.0),  (-11.4, 10.2, 180)),  # sau-trái
       4: ((-15.2, -11.0, 270), (-11.4, -12.4), (-11.4, -9.0, 180))}  # trước-trái
for i, ((px, py, pr), (qx, qy), (dx, dy, dr)) in MOT.items():
    place(by_value(f"M{i}"), px, py, pr)
    place(find(lambda p, i=i: p.name == "AO3400A" and f"MOT{i}_N" in nets_of(p))[0], qx, qy, 90 if px > 0 else 270)
    place(find(lambda p, i=i: p.name == "D_Schottky" and f"MOT{i}_N" in nets_of(p))[0], dx, dy, dr)

# lỗ M2
for sx in (-1, 1):
    for sy in (-1, 1):
        h = load("MountingHole:MountingHole_2.2mm_M2"); h.SetReference(f"H{len([x for x in fps if x.startswith('H')])+1}")
        h.SetPosition(mm(sx*HOLE_DX/2, sy*HOLE_DY/2)); board.Add(h); fps[h.GetReference()] = (None, h); placed.add(h.GetReference())

# ---- tự xếp linh kiện nhỏ quanh "neo" có chung net tín hiệu
def bbox(f, clr=0.25):
    b = f.GetCourtyard(pcbnew.F_CrtYd if not f.IsFlipped() else pcbnew.B_CrtYd).BBox() if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else f.GetBoundingBox(False, False)
    return (pcbnew.ToMM(b.GetLeft()) - OX - clr, pcbnew.ToMM(b.GetTop()) - OY - clr,
            pcbnew.ToMM(b.GetRight()) - OX + clr, pcbnew.ToMM(b.GetBottom()) - OY + clr)
def overlap(a, b): return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])
def free(f):
    bb = bbox(f)
    if bb[0] < -W/2 + 0.4 or bb[2] > W/2 - 0.4 or bb[1] < -H/2 + 0.4 or bb[3] > H/2 - 0.4: return False
    # không đặt dưới module (trừ khi là tụ 3V3 sát chân) và vùng anten
    for ref in placed:
        if overlap(bb, bbox(fps[ref][1], 0.0)): return False
    return True

SIGNAL_SKIP = {"GND", "VBAT", "+3V3", "VSYS"}
def anchor_xy(p):
    best = None
    for n in nets_of(p) - SIGNAL_SKIP:
        for ref in sorted(placed):
            q, f = fps[ref]
            if q is not None and n in nets_of(q):
                # với U1: neo vào đúng pad của net đó
                for pad in f.Pads():
                    if pad.GetNetname() == n:
                        pos = pad.GetPosition(); return (pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY)
                pos = f.GetPosition(); best = (pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY)
    if best: return best
    # tụ nguồn có gắn "near" trong mạch
    near = getattr(p, "near", None)
    if near == "U1:3":
        pos = [pd.GetPosition() for pd in fps["U1"][1].Pads() if pd.GetNumber() == "3"][0]
        return (pcbnew.ToMM(pos.x) - OX - 2.0, pcbnew.ToMM(pos.y) - OY)
    if near == "MPU": return (0.0, 2.6)
    if near == "LDO": return (3.2, 8.4)
    if near == "MOT_F": return (0.0, -1.0)
    if near == "MOT_R": return (0.0, 6.5)
    ns = nets_of(p)
    if "VSYS" in ns: return (3.2, 8.4)
    if "VBAT" in ns: return (-4.8, 8.4)
    if "+3V3" in ns: return (0.0, 2.0) if "MPU" in str(p.value) else (0.0, -3.0)
    return (0, 5)

todo = [ref for ref in fps if ref not in placed]
# ưu tiên: linh kiện có net chung với neo trước
todo.sort(key=lambda r: (0 if nets_of(fps[r][0]) - SIGNAL_SKIP else 1, r))
fails = []
for ref in todo:
    p, f = fps[ref]
    ax, ay = anchor_xy(p)
    ok = False
    for rad in [0] + [x*0.4 for x in range(1, 60)]:
        n = max(1, int(2*math.pi*rad/0.8))
        for k in range(n):
            a = 2*math.pi*k/n
            x, y = round(ax + rad*math.cos(a), 2), round(ay + rad*math.sin(a), 2)
            for rot in (0, 90, 180, 270):
                f.SetPosition(mm(x, y)); f.SetOrientationDegrees(rot)
                if free(f): ok = True; break
            if ok: break
        if ok: break
    if ok: placed.add(ref)
    else: fails.append(ref)

# ---- lụa gọn: ref của linh kiện nhỏ (R/C/LED/TP) chuyển sang F.Fab; value luôn ở Fab
for ref, (p, f) in fps.items():
    f.Value().SetLayer(pcbnew.F_Fab if not f.IsFlipped() else pcbnew.B_Fab); f.Value().SetVisible(False)
    small = p is None or ref[0] in "RCH" or ref.startswith(("TP", "D")) and "LED" in str(p.name)
    if p is not None and (ref[0] in "RC" or p.name in ("LED", "TestPoint")) or ref.startswith("H"):
        f.Reference().SetLayer(pcbnew.F_Fab)
    else:
        f.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.8), pcbnew.FromMM(0.8)))
        f.Reference().SetTextThickness(pcbnew.FromMM(0.12))

# ---- vùng đổ GND 2 lớp
gnd = net("GND")
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(gnd)
    o = z.Outline(); o.NewOutline()
    for (x, y) in [(-W/2, -H/2), (W/2, -H/2), (W/2, H/2), (-W/2, H/2)]: o.Append(mm(x, y))
    z.SetMinThickness(pcbnew.FromMM(0.2)); z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4)); z.SetLocalClearance(pcbnew.FromMM(0.25))
    board.Add(z)

# ---- lụa
def text(s, x, y, layer, size=1.0, mirror=False):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(mm(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size))); t.SetTextThickness(pcbnew.FromMM(size*0.15))
    if mirror: t.SetMirrored(True)
    board.Add(t)
text("Arden", -8.6, 18.7, pcbnew.B_SilkS, 1.0, mirror=True)       # góc mặt dưới
text("▲ FRONT", 0, -3.6, pcbnew.F_SilkS, 0.7)
for i, (pad, _, _) in MOT.items():
    text(f"M{i}", pad[0] - (2.8 if pad[0] > 0 else -2.8), pad[1] + (3.6 if pad[1] < 0 else -3.6), pcbnew.F_SilkS, 0.8)

board.Save(OUT)
print("saved", OUT, "parts", len(parts), "unplaced", fails)
