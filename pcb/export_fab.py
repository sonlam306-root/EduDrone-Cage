#!/usr/bin/env python3
"""
Xuất hồ sơ sản xuất JLC cho EduDrone Cage từ board ĐÃ ĐI DÂY.

    python3 export_fab.py            # kiểm tra board rồi xuất vào fab/
    python3 export_fab.py --force    # xuất dù board chưa đi dây xong (chỉ để thử, KHÔNG đặt hàng)

Kết quả trong pcb/fab/:
  gerber/                     Gerber 4 lớp (F.Cu / In1.Cu GND / In2.Cu VBAT / B.Cu) + mask + silk + paste (dùng làm stencil) + viền + khoan Excellon
  EduDrone-Cage-revA-gerber.zip   tải lên JLC (PCB + stencil)
  EduDrone-Cage-revA-BOM.csv      BOM JLC PCBA (Comment, Designator, Footprint, LCSC Part #), đã loại DNP
  EduDrone-Cage-revA-CPL.csv      CPL JLC (Designator, Mid X, Mid Y, Layer, Rotation), đã loại DNP
"""
import os, sys, csv, re, shutil, subprocess, zipfile, collections
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "edudrone_cage.kicad_pcb")
OUT = os.path.join(HERE, "fab"); GER = os.path.join(OUT, "gerber")
NAME = "EduDrone-Cage-revA"
FORCE = "--force" in sys.argv

LCSC = {"ESP32-S3-MINI-1-N8": "C2913206", "ME6211C33M5G-N": "C82942", "AO3400A": "C20917",
        "AO3401A": "C15127", "B5819W": "C8598", "MPU-6050": "C24112", "TYPE-C-31-M-12": "C165948"}

board = pcbnew.LoadBoard(PCB)
FILLED = "/tmp/EduDrone-Cage-revA.kicad_pcb"   # tên file quyết định tên Gerber

# ---- 1. board phải đi dây xong + DRC sạch
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
rpt = os.path.join(OUT, "drc.rpt"); os.makedirs(OUT, exist_ok=True)
pcbnew.WriteDRCReport(board, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
cnt = collections.Counter(re.findall(r"^\[(\w+)\]", open(rpt).read(), re.M))
WARN = ("silk", "text_height", "lib_footprint")   # cảnh báo, không chặn. starved_thermal LÀ lỗi chặn (pad nguồn nối yếu)
blocking = {k: v for k, v in cnt.items() if not k.startswith(WARN)}

print("DRC:", dict(cnt))
if blocking and not FORCE:
    sys.exit(f"DỪNG: board còn lỗi DRC/chưa đi dây xong {blocking}. Đi dây trong KiCad rồi chạy lại.")
board.Save(FILLED)       # bản đã đổ đồng để vẽ Gerber

# ---- 2. Gerber + khoan
shutil.rmtree(GER, ignore_errors=True); os.makedirs(GER)
layers = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True)
run("kicad-cli", "pcb", "export", "gerbers", "-o", GER + "/", "-l", layers, "--subtract-soldermask", FILLED)
run("kicad-cli", "pcb", "export", "drill", "-o", GER + "/", "--format", "excellon", "--drill-origin", "absolute",
    "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", FILLED)
os.remove(FILLED)
zp = os.path.join(OUT, f"{NAME}-gerber.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(GER)): z.write(os.path.join(GER, f), f)

# ---- 3. BOM + CPL theo định dạng JLC (bỏ DNP và lỗ M2)
def key(r): m = re.match(r"([A-Z]+)(\d+)", r); return (m.group(1), int(m.group(2)))
def comment(f):
    r, v = f.GetReference(), f.GetValue()
    return {"Q5": "AO3401A", "U3": "MPU-6050"}.get(r, "AO3400A" if r[0] == "Q" else v)
fps = [f for f in board.GetFootprints()
       if not f.GetReference().startswith("H") and not (f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM)]
fps.sort(key=lambda f: key(f.GetReference()))
groups = collections.OrderedDict()
for f in fps:
    groups.setdefault((comment(f), str(f.GetFPID().GetLibItemName())), []).append(f.GetReference())
with open(os.path.join(OUT, f"{NAME}-BOM.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (c, fp), refs in groups.items(): w.writerow([c, ",".join(refs), fp, LCSC.get(c, "")])
# gốc CPL = gốc toạ độ của Gerber (toạ độ tuyệt đối của trang, trục Y lật lên) -> JLC khớp CPL với Gerber không lệch
with open(os.path.join(OUT, f"{NAME}-CPL.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for f in fps:
        p = f.GetPosition()
        w.writerow([f.GetReference(), f"{pcbnew.ToMM(p.x):.3f}mm", f"{-pcbnew.ToMM(p.y):.3f}mm",
                    "Bottom" if f.IsFlipped() else "Top", f"{f.GetOrientationDegrees() % 360:.0f}"])
print("Xong:", OUT, "| gerber:", len(os.listdir(GER)), "file | BOM:", len(groups), "dòng | CPL:", len(fps), "linh kiện")
if FORCE and blocking: print("CẢNH BÁO: xuất với --force trên board chưa đạt DRC, KHÔNG dùng để đặt hàng.")
