"""Fanout trước khi autoroute: với các pad GND/VBAT ở vùng chật, đặt sẵn via + vết ngắn xuống mặt
phẳng trong (In1 GND / In2 VBAT) để Freerouting đi dây tránh chúng thay vì bít đường.
Tìm vị trí tự động: chỉ cần tránh pad khác net, via đã đặt, lỗ bắt vít, vùng anten (và vùng dưới U3 nếu còn chip MPU)."""
import sys, math, pcbnew
PCB = sys.argv[1] if len(sys.argv) > 1 else "edudrone_cage.kicad_pcb"
b = pcbnew.LoadBoard(PCB)
F, T = pcbnew.FromMM, pcbnew.ToMM
bb = b.GetBoardEdgesBoundingBox(); W, H = T(bb.GetWidth()), T(bb.GetHeight())
OX, OY = T(bb.GetCenter().x), T(bb.GetCenter().y)
VIA_D, CLR, TW = 0.6, 0.2, 0.3          # khe hở 0.2 (rộng hơn luật 0.15) chừa chỗ cho router
# pad cần fanout trước (các pad mà bước fanout sau-route hay thất bại)
# -> mọi pad GND/VBAT của R, C, LED, nút bấm (linh kiện nhỏ), cộng vài pad GND rời của module U1
PADS = [(f.GetReference(), p.GetNumber()) for f in b.GetFootprints()
        if f.GetReference().rstrip("0123456789") in ("R", "C", "LED", "SW", "D")
        for p in f.Pads() if p.GetNetname() in ("GND", "VBAT")]
PADS = sorted(set(PADS), key=lambda x: (x[0] not in ("R6", "R7", "C12"), x)) + [("U1", "1"), ("U1", "63"), ("U1", "64"), ("J3", "1"), ("U2", "2")]
def box(p):
    q = p.GetBoundingBox(); return (T(q.GetLeft())-OX, T(q.GetTop())-OY, T(q.GetRight())-OX, T(q.GetBottom())-OY)
def bdist(p, k):
    dx = max(k[0]-p[0], 0, p[0]-k[2]); dy = max(k[1]-p[1], 0, p[1]-k[3]); return math.hypot(dx, dy)
def sdist(p, a, c):
    dx, dy = c[0]-a[0], c[1]-a[1]; L = dx*dx+dy*dy
    t = 0 if L == 0 else max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L))
    return math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)
pads = [(pd, box(pd)) for f in b.GetFootprints() for pd in f.Pads()]
holes = [(T(f.GetPosition().x)-OX, T(f.GetPosition().y)-OY) for f in b.GetFootprints() if f.GetReference().startswith("H")]
keep = []
_u3 = b.FindFootprintByReference("U3")          # rev A (chip MPU): cấm via dưới chip; rev B dùng module GY-521
if _u3:
    u3 = _u3.GetBoundingBox(); keep.append((T(u3.GetLeft())-OX-0.3, T(u3.GetTop())-OY-0.3, T(u3.GetRight())-OX+0.3, T(u3.GetBottom())-OY+0.3))
for f in b.GetFootprints():
    for z in f.Zones():
        q = z.GetBoundingBox(); keep.append((T(q.GetLeft())-OX, T(q.GetTop())-OY, T(q.GetRight())-OX, T(q.GetBottom())-OY))
for i in range(b.GetAreaCount()):
    z = b.GetArea(i)
    if z.GetIsRuleArea():
        q = z.GetBoundingBox(); keep.append((T(q.GetLeft())-OX, T(q.GetTop())-OY, T(q.GetRight())-OX, T(q.GetBottom())-OY))
vias, segs, out, fail = [], [], [], []
def ok(c, q, own, nc):
    if abs(q[0]) > W/2-1.0 or abs(q[1]) > H/2-1.0: return False
    if any(bdist(q, k) < VIA_D/2 for k in keep): return False
    if any(math.hypot(q[0]-h[0], q[1]-h[1]) < 2.5+VIA_D/2 for h in holes): return False
    for pd, k in pads:
        if bdist(q, k) < VIA_D/2+CLR: return False                       # không via-trên-pad
        if pd.GetNetCode() != nc and k != own:
            n = 10
            if min(bdist((c[0]+(q[0]-c[0])*i/n, c[1]+(q[1]-c[1])*i/n), k) for i in range(n+1)) < TW/2+CLR: return False
    for v, vn in vias:
        if math.hypot(q[0]-v[0], q[1]-v[1]) < VIA_D+0.25: return False
        if vn != nc and sdist(v, c, q) < VIA_D/2+TW/2+CLR: return False
    for (a, e), sn in segs:
        if sn != nc and (sdist(q, a, e) < VIA_D/2+TW/2+CLR or sdist(a, c, q) < TW+CLR or sdist(e, c, q) < TW+CLR): return False
    return True
# USB-C: nối sẵn 2 cụm chân VBUS (A4/B9 và A9/B4) qua lớp dưới, router hay bỏ sót 1 cụm
j2 = b.FindFootprintByReference("J2")
vb = sorted({(p.GetPosition().x, p.GetPosition().y) for p in j2.Pads() if p.GetNetname() == "VBUS" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD})
if len(vb) == 2:
    net = b.FindNet("VBUS"); vp = []
    for k, (x, y) in enumerate(vb):
        m = pcbnew.VECTOR2I(x, y - F(1.0))                                     # lên thẳng trước (khỏi hàng pad)
        q = pcbnew.VECTOR2I(x + F(-0.45 if k == 0 else 0.45), y - F(1.35))   # rồi lệch ra ngoài, tránh R3/R4 (CC)
        v = pcbnew.PCB_VIA(b); v.SetPosition(q); v.SetWidth(F(VIA_D)); v.SetDrill(F(0.3)); v.SetNet(net); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v)
        for s0, s1 in ((pcbnew.VECTOR2I(x, y), m), (m, q)):
            t = pcbnew.PCB_TRACK(b); t.SetStart(s0); t.SetEnd(s1); t.SetWidth(F(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net); b.Add(t)
        vp.append(q)
    t = pcbnew.PCB_TRACK(b); t.SetStart(vp[0]); t.SetEnd(vp[1]); t.SetWidth(F(0.4)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net); b.Add(t)
    nc = net.GetNetCode()
    P = [(T(v.x)-OX, T(v.y)-OY) for v in vp]
    vias.extend((p, nc) for p in P); segs.append(((P[0], P[1]), nc))
    for (x, y), p in zip(vb, P): segs.append((((T(x)-OX, T(y)-OY), p), nc))
    out.append("VBUS A4<->A9 (B.Cu)")
# pad hàn dây motor J5–J8 (1.4x2.4, hàn tay, không qua stencil): 2 via ngay trong pad (+) xuống In2 VBAT
for ref in ("J5", "J6", "J7", "J8"):
    fp = b.FindFootprintByReference(ref)
    if fp is None: continue
    pd = [p for p in fp.Pads() if p.GetNumber() == "1"][0]
    bx = box(pd); longy = (bx[3]-bx[1]) > (bx[2]-bx[0]); c = (T(pd.GetPosition().x)-OX, T(pd.GetPosition().y)-OY)
    for off in (-0.55, 0.55):
        q = (c[0], c[1]+off) if longy else (c[0]+off, c[1])
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(q[0]+OX), F(q[1]+OY))); v.SetWidth(F(VIA_D)); v.SetDrill(F(0.3))
        v.SetNet(pd.GetNet()); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v); vias.append((q, pd.GetNetCode()))
    out.append(f"{ref}.1 x2 (trong pad)")
# pad dòng lớn: nhiều via, vết 0.6 (pin vào, source MOSFET về GND, tụ khối)
HEAVY = [("J1", "1", 8), ("J1", "2", 8), ("D1", "1", 2), ("D2", "1", 2), ("D3", "1", 2), ("D4", "1", 2), ("Q1", "2", 4), ("Q2", "2", 4), ("Q3", "2", 4), ("Q4", "2", 4),
         ("C100", "1", 2), ("C100", "2", 2)]
heavy_out = {}
for ref, num, n in HEAVY:
    fp = b.FindFootprintByReference(ref)
    if fp is None: continue
    pd = [p for p in fp.Pads() if p.GetNumber() == num][0]; own = box(pd); nc = pd.GetNetCode()
    c = (T(pd.GetPosition().x)-OX, T(pd.GetPosition().y)-OY); half = max(own[2]-own[0], own[3]-own[1])/2
    k = 0; TW0 = TW; TW = 0.6
    for d in [half + x for x in (0.55, 0.8, 1.1, 1.5)]:
        for kk in range(24):
            if k >= n: break
            a = 2*math.pi*kk/24; q = (c[0]+d*math.cos(a), c[1]+d*math.sin(a))
            if ok(c, q, own, nc):
                v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(q[0]+OX), F(q[1]+OY))); v.SetWidth(F(VIA_D)); v.SetDrill(F(0.3))
                v.SetNet(pd.GetNet()); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v)
                t = pcbnew.PCB_TRACK(b); t.SetStart(pd.GetPosition()); t.SetEnd(v.GetPosition()); t.SetWidth(F(TW))
                t.SetLayer(pcbnew.F_Cu); t.SetNet(pd.GetNet()); b.Add(t)
                vias.append((q, nc)); segs.append(((c, q), nc)); k += 1
        if k >= n: break
    TW = TW0; heavy_out[f"{ref}.{num}"] = f"{k}/{n}"
print("via dòng lớn:", heavy_out)
for ref, num in PADS:
    fp = b.FindFootprintByReference(ref)
    if fp is None: continue
    pd = [p for p in fp.Pads() if p.GetNumber() == num][0]; own = box(pd); nc = pd.GetNetCode()
    c = (T(pd.GetPosition().x)-OX, T(pd.GetPosition().y)-OY); half = max(own[2]-own[0], own[3]-own[1])/2
    done = False
    for d in [half + x for x in (0.55, 0.7, 0.9, 1.1, 1.4, 1.8, 2.2, 2.6)]:
        for kk in range(36):
            a = 2*math.pi*kk/36; q = (c[0]+d*math.cos(a), c[1]+d*math.sin(a))
            if ok(c, q, own, nc):
                v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(F(q[0]+OX), F(q[1]+OY))); v.SetWidth(F(VIA_D)); v.SetDrill(F(0.3))
                v.SetNet(pd.GetNet()); v.SetViaType(pcbnew.VIATYPE_THROUGH); b.Add(v)
                t = pcbnew.PCB_TRACK(b); t.SetStart(pd.GetPosition()); t.SetEnd(v.GetPosition()); t.SetWidth(F(TW))
                t.SetLayer(pcbnew.F_Cu); t.SetNet(pd.GetNet()); b.Add(t)
                vias.append((q, nc)); segs.append(((c, q), nc)); out.append(f"{ref}.{num}"); done = True; break
        if done: break
    if not done: fail.append(f"{ref}.{num}")
b.Save(PCB); print("prefanout:", out, "không được:", fail)
