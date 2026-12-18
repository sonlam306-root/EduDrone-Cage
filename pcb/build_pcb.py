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

W, H = 36.0, 44.0            # PCB (rev A nới từ 34x40 để đi dây thoáng; lỗ M2 giữ 28x34)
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
board.SetCopperLayerCount(4)          # 4 lớp: F.Cu tín hiệu | In1 GND | In2 VBAT | B.Cu tín hiệu
ds.SetCopperLayerCount(4)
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
    lib_, name_ = p.footprint.split(":"); f.SetFPID(pcbnew.LIB_ID(lib_, name_))
    if getattr(p, "dnp", False):
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    for pin in p.pins:
        if not pin.nets: continue
        n = pin.nets[0].name
        if n.startswith(("NC", "__NOCONNECT")) or n == "": continue   # chân bỏ trống: KHÔNG gán net
        for pad in f.Pads():
            if pad.GetNumber() == str(pin.num): pad.SetNet(net(n))
    # pad MP / EP không có trong symbol -> GND
    for pad in f.Pads():
        if pad.GetNumber() in ("MP", "") and pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and pad.GetNetCode() == 0 and "Conn" in p.name:
            pad.SetNet(net("GND"))
    board.Add(f); fps[p.ref] = (p, f)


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

# ---- linh kiện chính (ref cố định trong mạch SKiDL)
place("U1", 0, -13.7)                 # anten (rule-area) thò ra mép trước
IMU_Y = 4.0                           # hàng chân GY-521; module nằm MẶT DƯỚI, mặt chip quay LÊN (vào board), thân chìa về phía trước -> chip MPU ~ (0, -2.7)
# (nếu lật chip quay xuống thì thứ tự chân bị lật gương: INT dính VSYS!)
place("J9", -8.89, IMU_Y, 90)         # header 1x8 2.54: chân 1 (VCC) bên trái, chân 8 (INT) bên phải
place("J2", 0, 18.4)                  # USB-C, miệng ra mép sau
place("J1", -8.8, 17.0, 90)           # pad pin
place("J3", -15.4, -0.6, 90)          # cảm biến quang học
place("J4", 15.4, 0.5, 270)           # WS2812
place("U2", 5.6, 7.7)                 # LDO
place("Q5", 8.6, 19.2)                # ideal-diode
place("D5", 7.6, 13.4, 90)            # VBUS -> VSYS
place("C100", -6.2, 7.8)              # 220u polymer
place("SW1", 5.4, -3.8)               # BOOT
place("C2", -9.7, -20.5)              # 10u 3V3: sát chân 3 (3V3) của U1, cạnh C1 100n
place("SW2", -5.4, -3.8, 180)          # RST (xoay: pad GND quay về U1.63)

# 4 cụm motor: pad J(4+i), Q(i), D(i)
MOT = {1: ((16.2, -12.0, 90), (12.2, -12.5), (12.2, -9.1, 0)),     # trước-phải
       2: ((16.2, 10.5, 90),  (12.4, 8.2),   (12.2, 11.6, 0)),     # sau-phải
       3: ((-16.2, 10.5, 270), (-12.4, 8.2), (-12.2, 11.6, 180)),  # sau-trái
       4: ((-16.2, -12.0, 270), (-12.2, -12.5), (-12.2, -9.1, 180))}  # trước-trái
for i, ((px, py, pr), (qx, qy), (dx, dy, dr)) in MOT.items():
    place(f"J{4+i}", px, py, pr)
    place(f"Q{i}", qx, qy, 90 if px > 0 else 270)
    place(f"D{i}", dx, dy, dr)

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
def pad_xy(ref, pad_num=None, netname=None):
    for pd in fps[ref][1].Pads():
        if (pad_num and pd.GetNumber() == pad_num) or (netname and pd.GetNetname() == netname):
            pos = pd.GetPosition(); return (pcbnew.ToMM(pos.x) - OX, pcbnew.ToMM(pos.y) - OY)
    return None

def anchor_xy(p):
    near = getattr(p, "near", None)
    if near and near.startswith("U1:"):
        x, y = pad_xy("U1", near[3:]); return (x - 1.8 if x < 0 else x + 1.8, y)
    if near and near.startswith("NET:"):
        n = near[4:]
        for ref in sorted(placed):
            q = fps[ref][0]
            if q is not None and q.name not in ("R", "C") and n in nets_of(q):
                xy = pad_xy(ref, netname=n)
                if xy: return xy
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
    if near == "LDO": return (5.6, 7.7)
    if near == "MOT_F": return (13.0, -15.5)     # giữa 2 cụm motor phải-trước
    if near == "MOT_R": return (-13.0, 13.5)     # cụm sau-trái
    ns = nets_of(p)
    if "VSYS" in ns: return (5.6, 7.7)
    if "VBAT" in ns: return (-6.2, 7.8)
    if "+3V3" in ns: return (0.0, 0.0)
    return (0, 5)

todo = [ref for ref in fps if ref not in placed]
# ưu tiên: linh kiện có net chung với neo trước
todo.sort(key=lambda r: (0 if str(getattr(fps[r][0], "near", "") or "").startswith("U1:3") else
                         1 if str(getattr(fps[r][0], "near", "") or "").startswith("U1:") else
                         2 if nets_of(fps[r][0]) - SIGNAL_SKIP else 3, r))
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
    if not ok:   # dự phòng: quét lưới toàn board, gần neo nhất trước
        grid = sorted(((x*0.5, y*0.5) for x in range(-34, 35) for y in range(-40, 41)),
                      key=lambda q: (q[0]-ax)**2 + (q[1]-ay)**2)
        for x, y in grid:
            for rot in (0, 90):
                f.SetPosition(mm(x, y)); f.SetOrientationDegrees(rot)
                if free(f): ok = True; break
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

# ---- vùng đổ (4 lớp): In1 = GND, In2 = VBAT, F/B = GND lấp chỗ trống
def zone(layer, netname, poly, prio, hole=None):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net(netname)); z.SetAssignedPriority(prio)
    o = z.Outline(); o.NewOutline()
    for (x, y) in poly: o.Append(mm(x, y))
    if hole:
        o.NewHole()
        for (x, y) in hole: o.Append(mm(x, y), 0, 0)
    z.SetMinThickness(pcbnew.FromMM(0.2)); z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5)); z.SetLocalClearance(pcbnew.FromMM(0.25))
    board.Add(z); return z
FULL = [(-W/2, -H/2), (W/2, -H/2), (W/2, H/2), (-W/2, H/2)]
zone(pcbnew.In1_Cu, "GND", FULL, 0)                  # mặt phẳng GND liền (không đi dây)
zone(pcbnew.In2_Cu, "VBAT", FULL, 0)                 # mặt phẳng VBAT liền (không đi dây)
for L in (pcbnew.F_Cu, pcbnew.B_Cu):                 # lớp ngoài: đổ GND lấp chỗ trống
    zone(L, "GND", FULL, 0).SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)

# ---- vùng cấm (mọi lớp đồng): Ø5.0 quanh 4 lỗ vít M2 (đầu vít/cột khung) + dải anten trên board
def keepout(poly):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu): ls.AddLayer(L)
    z.SetLayerSet(ls)
    z.SetDoNotAllowCopperPour(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for (x, y) in poly: o.Append(mm(x, y))
    board.Add(z)
for sx in (-1, 1):
    for sy in (-1, 1):
        cx, cy = sx*HOLE_DX/2, sy*HOLE_DY/2
        keepout([(cx + 2.5*math.cos(k*math.pi/16), cy + 2.5*math.sin(k*math.pi/16)) for k in range(32)])
keepout([(-8.0, -H/2), (8.0, -H/2), (8.0, -H/2 + 1.0), (-8.0, -H/2 + 1.0)])

# ---- lụa
def text(s, x, y, layer, size=1.0, mirror=False, width=None):
    t = pcbnew.PCB_TEXT(board); t.SetText(s); t.SetPosition(mm(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(width or size), pcbnew.FromMM(size))); t.SetTextThickness(pcbnew.FromMM(size*0.15))
    if mirror: t.SetMirrored(True)
    board.Add(t)
text("Arden", -9.6, 20.7, pcbnew.B_SilkS, 1.0, mirror=True)       # góc mặt dưới
text("▲ FRONT", 0, -4.8, pcbnew.F_SilkS, 0.7)
# GY-521: tên chân ở cả 2 mặt (mặt dưới lật gương) + khung thân module ở mặt dưới
IMU_PINS = ["VCC", "GND", "SCL", "SDA", "XDA", "XCL", "AD0", "INT"]
for k, nm in enumerate(IMU_PINS):
    text(nm, -8.89 + 2.54*k, IMU_Y - 1.75, pcbnew.F_SilkS, 0.8, width=0.6)
    text(nm, -8.89 + 2.54*k, IMU_Y + 1.75, pcbnew.B_SilkS, 0.8, mirror=True, width=0.6)
GY_W, GY_H, GY_EDGE = 21.0, 16.0, 1.4      # kích thước GY-521 (khoảng 21x16), mép tới tâm hàng chân ~1.4
box = [(-GY_W/2, IMU_Y + GY_EDGE), (GY_W/2, IMU_Y + GY_EDGE), (GY_W/2, IMU_Y + GY_EDGE - GY_H), (-GY_W/2, IMU_Y + GY_EDGE - GY_H)]
for a, c in zip(box, box[1:] + box[:1]):
    sh = pcbnew.PCB_SHAPE(board); sh.SetShape(pcbnew.SHAPE_T_SEGMENT); sh.SetStart(mm(*a)); sh.SetEnd(mm(*c))
    sh.SetLayer(pcbnew.B_SilkS); sh.SetWidth(pcbnew.FromMM(0.15)); board.Add(sh)
text("GY-521: chip quay LÊN", 0, IMU_Y + GY_EDGE - GY_H + 1.5, pcbnew.B_SilkS, 0.8, mirror=True)
for i, (pad, _, _) in MOT.items():
    text(f"M{i}", pad[0] - (2.8 if pad[0] > 0 else -2.8), pad[1] + (3.6 if pad[1] < 0 else -3.6), pcbnew.F_SilkS, 0.8)

board.Save(OUT)

# ---- netclass POWER theo mẫu tên net (KiCad 7 lưu trong .kicad_pro)
import json
pro = OUT.replace(".kicad_pcb", ".kicad_pro")
try: J = json.load(open(pro))
except Exception: J = {}
ns = J.setdefault("net_settings", {})
classes = ns.setdefault("classes", [])
if not any(c.get("name") == "POWER" for c in classes):
    classes.append({"name": "POWER", "track_width": 0.8, "clearance": 0.2, "via_diameter": 0.8, "via_drill": 0.4,
                    "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "line_style": 0,
                    "microvia_diameter": 0.3, "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6, "bus_width": 12})
# PWR04: nguồn dòng nhỏ (VBUS ~0.5 A, VSYS nuôi LDO) -> 0.4 mm, thoát được khỏi pad USB-C / SOT-23
classes[:] = [c for c in classes if c.get("name") not in ("USBPWR", "PWR04", "V3")]
classes.append(dict(next(c for c in classes if c.get("name") == "POWER"), name="PWR04", track_width=0.4, clearance=0.15, via_diameter=0.6, via_drill=0.3))
classes.append(dict(next(c for c in classes if c.get("name") == "POWER"), name="V3", track_width=0.3, clearance=0.15, via_diameter=0.6, via_drill=0.3))   # +3V3: rộng hơn tín hiệu
ns["netclass_patterns"] = [{"netclass": "POWER", "pattern": p} for p in ("VBAT", "MOT*_N")] + [{"netclass": "PWR04", "pattern": p} for p in ("VBUS", "VSYS")] + [{"netclass": "V3", "pattern": "+3V3"}]
json.dump(J, open(pro, "w"), indent=2)
print("saved", OUT, "parts", len(parts), "unplaced", fails)
