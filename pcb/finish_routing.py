#!/usr/bin/env python3
"""
Hoàn thiện đi dây sau Freerouting (GND không đi dây mà nối bằng đổ đồng + via khâu).

    python3 finish_routing.py <file.ses>      # nạp SES vào edudrone_cage.kicad_pcb, thêm via GND, đổ đồng, DRC

1. Nạp kết quả Specctra (.ses) vào board (giữ nguyên các vùng đổ đồng có sẵn).
2. Mỗi pad GND mặt trên chưa nối được qua đồng: đặt via 0.6/0.3 sát pad (thử 16 hướng × 4 khoảng cách),
   nối bằng đoạn 0.3mm, kiểm khoảng cách tới mọi đồng khác net, viền board, vùng cấm (anten, dưới MPU).
3. Khâu thêm via GND dọc viền board (bước ~3mm) nơi còn trống.
4. Đổ đồng, ghi board, in tóm tắt DRC.
"""
import os, sys, math, re, collections
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "edudrone_cage.kicad_pcb")
OX = OY = 100.0
W, H = 36.0, 44.0
VIA_D, VIA_DRILL, TRK_W, CLR = 0.6, 0.3, 0.3, 0.2
F = pcbnew.FromMM; T = pcbnew.ToMM

b = pcbnew.LoadBoard(PCB)
gnd = b.FindNet("GND")
# đổ đồng GND sát hơn (vẫn >= luật 0.15): giúp mặt phẳng lớp dưới không bị đường B.Cu cắt vụn
for z in b.Zones():
    if z.GetNetname() == "VBAT" and not z.GetIsRuleArea():
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # bỏ mảnh VBAT không nối
for z in b.Zones():
    if z.GetNetname() == "GND" and not z.GetIsRuleArea():
        z.SetLocalClearance(F(0.15)); z.SetMinThickness(F(0.15)); z.SetThermalReliefGap(F(0.2))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)   # bỏ mảnh GND không nối gì (cả 2 lớp)

def parse_sexpr(txt):
    toks = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', txt); st = [[]]
    for t in toks:
        if t == "(": st.append([])
        elif t == ")": x = st.pop(); st[-1].append(x)
        else: st[-1].append(t.strip('"'))
    return st[0][0]

def import_ses(path):
    """KiCad 7 không nạp SES bằng API (cần giao diện) -> tự đọc: path -> PCB_TRACK, via -> PCB_VIA."""
    ses = parse_sexpr(open(path).read())
    routes = next(x for x in ses if isinstance(x, list) and x[0] == "routes")
    res = next(x for x in routes if isinstance(x, list) and x[0] == "resolution")
    k = {"um": 1e-3, "mm": 1.0, "mil": 0.0254}[res[1]] / float(res[2])     # đơn vị -> mm
    net_out = next(x for x in routes if isinstance(x, list) and x[0] == "network_out")
    LAYER = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    nt = nv = 0
    for n in net_out[1:]:
        net = b.FindNet(n[1])
        for item in n[2:]:
            if item[0] == "wire":
                pth = item[1]; L = LAYER[pth[1]]; w = float(pth[2]) * k
                pts = [(float(pth[i]) * k, -float(pth[i+1]) * k) for i in range(3, len(pth) - 1, 2)]
                for a, c in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(a[0]), F(a[1]))); t.SetEnd(pcbnew.VECTOR2I(F(c[0]), F(c[1])))
                    t.SetWidth(F(w)); t.SetLayer(L); t.SetNet(net); b.Add(t); nt += 1
            elif item[0] == "via":
                m = re.search(r"_(\d+):(\d+)_um", item[1]); d, dr = int(m.group(1)) / 1000, int(m.group(2)) / 1000
                v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(float(item[2]) * k), F(-float(item[3]) * k)))
                v.SetWidth(F(d)); v.SetDrill(F(dr)); v.SetNet(net); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v); nv += 1
    print(f"nạp SES: {nt} đoạn đường, {nv} via")

if len(sys.argv) > 1:
    for t in list(b.GetTracks()): b.Remove(t)     # nạp lại từ đầu
    import_ses(sys.argv[1])

def seg_dist(p, a, c):
    (px, py), (ax, ay), (cx, cy) = p, a, c
    dx, dy = cx - ax, cy - ay; L = dx*dx + dy*dy
    t = 0 if L == 0 else max(0, min(1, ((px-ax)*dx + (py-ay)*dy) / L))
    return math.hypot(px - (ax + t*dx), py - (ay + t*dy))
def seg_seg(a, c, d, e):
    return min(seg_dist(a, d, e), seg_dist(c, d, e), seg_dist(d, a, c), seg_dist(e, a, c)) if not _cross(a, c, d, e) else 0.0
def _cross(a, b_, c, d):
    def o(p, q, r): return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    return (o(a, b_, c) * o(a, b_, d) < 0) and (o(c, d, a) * o(c, d, b_) < 0)
def mmxy(v): return (T(v.x) - OX, T(v.y) - OY)

# ---- vật cản khác net GND, theo lớp
def obstacles():
    obs = {pcbnew.F_Cu: [], pcbnew.B_Cu: []}   # (loại, dữ liệu, bán kính/nửa bề rộng)
    for t in b.GetTracks():
        if t.GetNetCode() == gnd.GetNetCode():
            if t.GetClass() == "PCB_VIA":      # tránh lỗ khoan quá gần lỗ GND sẵn có
                for L in obs: obs[L].append(("pt", mmxy(t.GetPosition()), T(t.GetWidth())/2))
            continue
        if t.GetClass() == "PCB_VIA":
            for L in obs: obs[L].append(("pt", mmxy(t.GetPosition()), T(t.GetWidth())/2))
        else:
            L = t.GetLayer()
            if L in obs: obs[L].append(("seg", (mmxy(t.GetStart()), mmxy(t.GetEnd())), T(t.GetWidth())/2))
    for fp in b.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetCode() == gnd.GetNetCode(): continue
            bb = pd.GetBoundingBox()
            box = (T(bb.GetLeft()) - OX, T(bb.GetTop()) - OY, T(bb.GetRight()) - OX, T(bb.GetBottom()) - OY)
            for L in obs:
                if pd.IsOnLayer(L) or pd.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                    obs[L].append(("box", box, 0.0))
        if fp.GetReference().startswith("H"):   # lỗ M2: chừa vòng Ø4.6 (cột khung)
            for L in obs: obs[L].append(("pt", mmxy(fp.GetPosition()), 2.3))
    return obs

def box_dist(p, box):
    x0, y0, x1, y1 = box
    dx = max(x0 - p[0], 0, p[0] - x1); dy = max(y0 - p[1], 0, p[1] - y1)
    return math.hypot(dx, dy)
def box_seg(a, c, box):
    n = 8
    return min(box_dist((a[0] + (c[0]-a[0])*k/n, a[1] + (c[1]-a[1])*k/n), box) for k in range(n+1))

# vùng cấm via: rule-area của footprint (anten U1, dưới U3)
keep = []
for fp in b.GetFootprints():
    for z in fp.Zones():
        if z.GetIsRuleArea() and (z.GetDoNotAllowVias() or z.GetDoNotAllowCopperPour()):
            bb = z.GetBoundingBox(); keep.append((T(bb.GetLeft())-OX, T(bb.GetTop())-OY, T(bb.GetRight())-OX, T(bb.GetBottom())-OY))
u3 = b.FindFootprintByReference("U3").GetBoundingBox()
keep.append((T(u3.GetLeft())-OX-0.3, T(u3.GetTop())-OY-0.3, T(u3.GetRight())-OX+0.3, T(u3.GetBottom())-OY+0.3))

def via_ok(p, obs):
    if abs(p[0]) > W/2 - 1.0 or abs(p[1]) > H/2 - 1.0: return False
    if any(box_dist(p, k) == 0 for k in keep): return False
    r = VIA_D/2 + CLR
    for L in obs:
        for kind, d, w in obs[L]:
            if kind == "pt" and math.hypot(p[0]-d[0], p[1]-d[1]) < r + w: return False
            if kind == "seg" and seg_dist(p, *d) < r + w: return False
            if kind == "box" and box_dist(p, d) < r: return False
    return True
def trk_ok(a, c, L, obs, own_box):
    r = TRK_W/2 + CLR
    for kind, d, w in obs[L]:
        if kind == "pt" and seg_dist(d, a, c) < r + w: return False
        if kind == "seg" and seg_seg(a, c, *d) < r + w: return False
        if kind == "box" and d != own_box and box_seg(a, c, d) < r: return False
    return True

def add_via(p):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(p[0]+OX), F(p[1]+OY)))
    v.SetWidth(F(VIA_D)); v.SetDrill(F(VIA_DRILL)); v.SetNet(gnd); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v)
def add_trk(a, c, L):
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(F(a[0]+OX), F(a[1]+OY))); t.SetEnd(pcbnew.VECTOR2I(F(c[0]+OX), F(c[1]+OY)))
    t.SetWidth(F(TRK_W)); t.SetLayer(L); t.SetNet(gnd); b.Add(t)

def fill():
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())

# ---- 2. via cho pad GND (chỉ khi chạy với --pad-vias; Freerouting có mặt phẳng GND đã tự làm)
PAD_VIAS = "--pad-vias" in sys.argv
fill()
added = 0; missing = []
obs = obstacles()
for fp in (b.GetFootprints() if PAD_VIAS else []):
    for pd in fp.Pads():
        if pd.GetNetCode() != gnd.GetNetCode() or not pd.IsOnLayer(pcbnew.F_Cu): continue
        if pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: continue
        c = mmxy(pd.GetPosition())
        bb = pd.GetBoundingBox(); own = (T(bb.GetLeft())-OX, T(bb.GetTop())-OY, T(bb.GetRight())-OX, T(bb.GetBottom())-OY)
        half = max(own[2]-own[0], own[3]-own[1]) / 2
        done = False
        for dist in [half + x for x in (0.55, 0.8, 1.1, 1.5, 2.0, 2.5, 3.0, 3.6)]:
            for k in range(24):
                a = 2*math.pi*k/24; p = (c[0] + dist*math.cos(a), c[1] + dist*math.sin(a))
                if via_ok(p, obs) and trk_ok(c, p, pcbnew.F_Cu, obs, own):
                    add_via(p); add_trk(c, p, pcbnew.F_Cu); added += 1; done = True
                    obs[pcbnew.F_Cu].append(("pt", p, VIA_D/2)); obs[pcbnew.B_Cu].append(("pt", p, VIA_D/2))
                    break
            if done: break
        if not done: missing.append(f"{fp.GetReference()}.{pd.GetNumber()}")

# ---- 3. khâu via dọc viền
stitch = 0
for s in [x*3.0 for x in range(-6, 7)]:
    for p in [(s, -H/2 + 1.5), (s, H/2 - 1.5), (-W/2 + 1.5, s), (W/2 - 1.5, s)]:
        if abs(p[0]) <= W/2 - 0.8 and abs(p[1]) <= H/2 - 0.8 and via_ok(p, obs):
            add_via(p); stitch += 1
            obs[pcbnew.F_Cu].append(("pt", p, VIA_D/2)); obs[pcbnew.B_Cu].append(("pt", p, VIA_D/2))

# ---- 4. khâu via cho mỗi đảo GND đổ đồng mặt trên chưa có via/lỗ GND
def island_stitch():
    fill(); n = 0
    gz = [z for z in b.Zones() if z.GetNetCode() == gnd.GetNetCode() and z.IsOnLayer(pcbnew.F_Cu) and not z.GetIsRuleArea()]
    gvias = [mmxy(t.GetPosition()) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd.GetNetCode()]
    gvias += [mmxy(pd.GetPosition()) for fp in b.GetFootprints() for pd in fp.Pads()
              if pd.GetNetCode() == gnd.GetNetCode() and pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    obs = obstacles()
    for z in gz:
        polys = z.GetFilledPolysList(pcbnew.F_Cu)
        for i in range(polys.OutlineCount()):
            ol = polys.Outline(i)
            inside = lambda p: ol.PointInside(pcbnew.VECTOR2I(F(p[0]+OX), F(p[1]+OY)))
            if any(inside(v) for v in gvias): continue
            bb = ol.BBox(); x0, y0 = T(bb.GetLeft())-OX, T(bb.GetTop())-OY; x1, y1 = T(bb.GetRight())-OX, T(bb.GetBottom())-OY
            if (x1-x0) < 1.0 or (y1-y0) < 1.0: continue
            cands = [(x0 + a*0.25, y0 + c*0.25) for a in range(int((x1-x0)/0.25)+1) for c in range(int((y1-y0)/0.25)+1)]
            cx, cy = (x0+x1)/2, (y0+y1)/2; cands.sort(key=lambda p: (p[0]-cx)**2 + (p[1]-cy)**2)
            for p in cands:
                r = VIA_D/2 + 0.1
                if all(inside((p[0] + r*math.cos(k*math.pi/4), p[1] + r*math.sin(k*math.pi/4))) for k in range(8)) and inside(p) and via_ok(p, obs):
                    add_via(p); gvias.append(p); n += 1
                    obs[pcbnew.F_Cu].append(("pt", p, VIA_D/2)); obs[pcbnew.B_Cu].append(("pt", p, VIA_D/2))
                    break
    return n
s1 = island_stitch(); s2 = island_stitch()
print(f"via khâu đảo GND: {s1} + {s2}")

# ---- 5. tự dựng kết nối GND (union-find hình học) và thêm via cho từng cụm tách khỏi mặt phẳng lớp dưới
def gnd_clusters():
    fill()
    items = []   # (kind, layers, data)
    G = gnd.GetNetCode()
    for z in b.Zones():
        if z.GetNetCode() != G or z.GetIsRuleArea(): continue
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not z.IsOnLayer(L): continue
            P = z.GetFilledPolysList(L)
            for i in range(P.OutlineCount()):
                items.append(("poly", {L}, P.Outline(i)))
    for t in b.GetTracks():
        if t.GetNetCode() != G: continue
        if t.GetClass() == "PCB_VIA": items.append(("via", {pcbnew.F_Cu, pcbnew.B_Cu}, (t.GetPosition(), t.GetWidth()/2)))
        else: items.append(("trk", {t.GetLayer()}, (t.GetStart(), t.GetEnd(), t.GetWidth()/2)))
    pads = []
    for fp in b.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetCode() != G: continue
            Ls = {L for L in (pcbnew.F_Cu, pcbnew.B_Cu) if pd.IsOnLayer(L)}
            items.append(("pad", Ls, pd)); pads.append(len(items) - 1)
    par = list(range(len(items)))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    def u(i, j): par[f(i)] = f(j)
    def pts(it):        # điểm đại diện của một vật để thử nằm trong đa giác
        k, _, d = it
        if k == "via": return [d[0]]
        if k == "trk": return [d[0], d[1]]
        if k == "pad":
            bb = d.GetBoundingBox(); x0, y0, x1, y1 = bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()
            return [pcbnew.VECTOR2I(int(x0 + (x1-x0)*a/6), int(y0 + (y1-y0)*c/6)) for a in range(7) for c in range(7)]
        return []
    def touches(a, b_):
        ka, La, da = a; kb, Lb, db = b_
        if not (La & Lb): return False
        if kb == "poly": a, b_ = b_, a; ka, La, da, kb, Lb, db = kb, Lb, db, ka, La, da
        if ka == "poly":
            if kb == "poly": return False
            return any(da.PointInside(p) for p in pts(b_))
        def near(p, q, r): return (p.x-q.x)**2 + (p.y-q.y)**2 <= r*r
        def in_pad(p, pd): return pd.HitTest(p)
        if ka == "pad" and kb == "pad": return False
        if ka == "pad": a, b_ = b_, a; ka, La, da, kb, Lb, db = kb, Lb, db, ka, La, da
        # ka in via/trk
        ends_a = [da[0]] if ka == "via" else [da[0], da[1]]
        if kb == "pad": return any(in_pad(p, db) for p in ends_a)
        ends_b = [db[0]] if kb == "via" else [db[0], db[1]]
        tol = F(0.01) + (da[1] if ka == "via" else 0) + (db[1] if kb == "via" else 0)
        return any(near(p, q, tol) for p in ends_a for q in ends_b)
    n = len(items)
    for i in range(n):
        for j in range(i+1, n):
            if f(i) != f(j) and touches(items[i], items[j]): u(i, j)
    # cụm chính = cụm chứa mảnh đồng lớn nhất lớp dưới
    big = max((i for i, it in enumerate(items) if it[0] == "poly" and pcbnew.B_Cu in it[1]), key=lambda i: abs(items[i][2].Area()))
    root = f(big)
    out = collections.defaultdict(list)
    for i, it in enumerate(items):
        if f(i) != root and it[0] in ("pad", "poly"): out[f(i)].append(it)
    return out

def fix_cluster(members, obs):
    for k, Ls, d in members:            # 1) via sát một pad của cụm
        if k != "pad" or pcbnew.F_Cu not in Ls: continue
        c = mmxy(d.GetPosition()); bb = d.GetBoundingBox()
        own = (T(bb.GetLeft())-OX, T(bb.GetTop())-OY, T(bb.GetRight())-OX, T(bb.GetBottom())-OY)
        half = max(own[2]-own[0], own[3]-own[1]) / 2
        for dist in [half + x for x in (0.5, 0.7, 0.9, 1.2, 1.6, 2.0, 2.5, 3.0, 3.5, 4.0)]:
            for kk in range(48):
                a = 2*math.pi*kk/48; p = (c[0] + dist*math.cos(a), c[1] + dist*math.sin(a))
                if via_ok(p, obs) and trk_ok(c, p, pcbnew.F_Cu, obs, own):
                    add_via(p); add_trk(c, p, pcbnew.F_Cu)
                    obs[pcbnew.F_Cu].append(("pt", p, VIA_D/2)); obs[pcbnew.B_Cu].append(("pt", p, VIA_D/2))
                    obs[pcbnew.F_Cu].append(("seg", (c, p), TRK_W/2))
                    return f"{d.GetParent().GetReference()}.{d.GetNumber()}"
    for k, Ls, d in members:            # 2) via trong mảnh đồng của cụm
        if k != "poly": continue
        bb = d.BBox(); x0, y0, x1, y1 = T(bb.GetLeft())-OX, T(bb.GetTop())-OY, T(bb.GetRight())-OX, T(bb.GetBottom())-OY
        inside = lambda p: d.PointInside(pcbnew.VECTOR2I(F(p[0]+OX), F(p[1]+OY)))
        for a in range(int((x1-x0)/0.2)+1):
            for c_ in range(int((y1-y0)/0.2)+1):
                p = (x0 + a*0.2, y0 + c_*0.2); r = VIA_D/2 + 0.05
                if inside(p) and all(inside((p[0]+r*math.cos(q*math.pi/4), p[1]+r*math.sin(q*math.pi/4))) for q in range(8)) and via_ok(p, obs):
                    add_via(p); obs[pcbnew.F_Cu].append(("pt", p, VIA_D/2)); obs[pcbnew.B_Cu].append(("pt", p, VIA_D/2))
                    return "đảo"
    return None

for rnd in range(6):
    if rnd >= 2:       # vòng sau: đường nối mảnh hơn (0.25mm), khe hở giữ 0.2mm (đủ cho net POWER)
        TRK_W = 0.25
    cl = gnd_clusters()
    if not cl: print(f"GND: mọi cụm đã nối mặt phẳng (vòng {rnd})"); break
    obs = obstacles(); fixed, failed = [], []
    for members in cl.values():
        r = fix_cluster(members, obs)
        (fixed if r else failed).append(r or [f"{m[2].GetParent().GetReference()}.{m[2].GetNumber()}" for m in members if m[0] == "pad"] or "đảo")
    print(f"vòng {rnd}: {len(cl)} cụm tách; nối thêm {fixed}; chưa nối được {failed}")

# ---- 6. pad GND còn tách: kéo đường mặt trên (thẳng / L / Z) tới via GND thuộc cụm chính
def connect_to_main(members, width):
    global TRK_W
    bad_vias = {(round(T(d[0].x), 3), round(T(d[0].y), 3)) for k, Ls, d in members if k == "via"}
    vias = [mmxy(t.GetPosition()) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd.GetNetCode()
            and (round(T(t.GetPosition().x), 3), round(T(t.GetPosition().y), 3)) not in bad_vias]
    obs = obstacles(); old = TRK_W; TRK_W = width
    try:
        for k, Ls, pd in members:
            if k != "pad" or pcbnew.F_Cu not in Ls: continue
            a = mmxy(pd.GetPosition()); bb = pd.GetBoundingBox()
            own = (T(bb.GetLeft())-OX, T(bb.GetTop())-OY, T(bb.GetRight())-OX, T(bb.GetBottom())-OY)
            for v in sorted(vias, key=lambda q: math.hypot(q[0]-a[0], q[1]-a[1])):
                if math.hypot(v[0]-a[0], v[1]-a[1]) > 7: break
                paths = [[a, v], [a, (a[0], v[1]), v], [a, (v[0], a[1]), v]]
                for dd in [x*0.25 for x in range(-12, 13)]:
                    paths += [[a, (a[0]+dd, a[1]), (a[0]+dd, v[1]), v], [a, (a[0], a[1]+dd), (v[0], a[1]+dd), v]]
                for P in paths:
                    if all(trk_ok(P[i], P[i+1], pcbnew.F_Cu, obs, own) for i in range(len(P)-1)):
                        for i in range(len(P)-1): add_trk(P[i], P[i+1], pcbnew.F_Cu)
                        return f"{pd.GetParent().GetReference()}.{pd.GetNumber()} -> via {tuple(round(x,2) for x in v)}"
    finally:
        TRK_W = old
    return None

for rnd in range(3):
    cl = gnd_clusters()
    if not cl: break
    res = []
    for members in cl.values():
        if not any(k == "pad" for k, _, _ in members): continue
        heavy = any(k == "pad" and d.GetParent().GetReference().startswith("Q") for k, _, d in members)
        res.append(connect_to_main(members, 0.4 if heavy else 0.25))
    print(f"bước 6 vòng {rnd}:", res)
    if not any(res): break

fill()
b.Save(PCB)
rpt = "/tmp/drc_finish.rpt"
pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
cnt = collections.Counter(re.findall(r"^\[(\w+)\]", open(rpt).read(), re.M))
print(f"via pad GND (--pad-vias={PAD_VIAS}): {added}, không đặt được: {missing}, via khâu viền: {stitch}")
print("DRC:", dict(cnt))
