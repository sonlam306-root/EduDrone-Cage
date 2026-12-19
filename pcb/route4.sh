#!/bin/bash
# Đi dây board 4 lớp: DSN (In1/In2 = power) -> Freerouting 1.9.0 -> finish_routing.py -> DRC
# Cách dùng: python3 build_pcb.py && FREEROUTING_JAR=/đường/dẫn/freerouting-1.9.0.jar ./route4.sh
# Freerouting cần màn hình ảo (xvfb-run). Kết quả mỗi lần chạy khác nhau đôi chút: chạy lại nếu DRC còn chỗ chưa nối.
set -e
PCB="$(cd "$(dirname "$0")" && pwd)"
export W=${WORK:-/tmp/route}; mkdir -p $W
JAR=${FREEROUTING_JAR:-freerouting-1.9.0.jar}   # Freerouting 1.9.0 từ GitHub releases
cp $PCB/edudrone_cage.kicad_pcb $W/r4.kicad_pcb; cp $PCB/edudrone_cage.kicad_pro $W/r4.kicad_pro
cp $PCB/edudrone_cage.kicad_pcb $W/r4_placed.kicad_pcb
[ -z "$NOPRE" ] && (cd $PCB && python3 prefanout.py $W/r4.kicad_pcb 2>&1 | grep prefanout) || true
python3 - <<'PY' 2>&1 | grep -v "memory leak"
import pcbnew, re, os; W=os.environ['W']
b=pcbnew.LoadBoard(W+'/r4.kicad_pcb')
for z in [b.GetArea(i) for i in range(b.GetAreaCount())]:
    if z.GetIsRuleArea(): continue
    if not (z.IsOnLayer(pcbnew.In1_Cu) or z.IsOnLayer(pcbnew.In2_Cu)): b.Remove(z)
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.ExportSpecctraDSN(b,W+'/r4.dsn')
s=open(W+'/r4.dsn').read()
s=re.sub(r'(\(layer In[12]\.Cu\s*\n\s*\(type )signal\)', r'\1power)', s)
def xd(x): return int(round((100+x)*1000))
def yd(y): return -int(round((100+y)*1000))
def rect(kind,layer,x0,y0,x1,y1): return f'    ({kind} "" (rect {layer} {xd(x0)} {yd(y1)} {xd(x1)} {yd(y0)}))\n'
W2,H2,e=18,22,0.5
ko=rect('keepout','signal',-W2,-H2,W2,-H2+e)+rect('keepout','signal',-W2,H2-e,W2,H2)+rect('keepout','signal',-W2,-H2,-W2+e,H2)+rect('keepout','signal',W2-e,-H2,W2,H2)
ko+=rect('via_keepout','signal',-2.2,-2.2,2.2,2.2) if b.FindFootprintByReference('U3') else ''
i=s.index('    (via "Via[0-3]'); s=s[:i]+ko+s[i:]
# USB-C: chân B4/B9/B1/B12 trùng toạ độ chân A9/A4/A12/A1 -> bỏ khỏi DSN (KiCad vẫn nối vì pad chồng nhau)
a=s.index('(image "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12"'); e=min(x for x in (s.find('\n    (image', a+10), s.find('\n    (padstack', a+10)) if x > 0)
img=s[a:e]; img=re.sub(r'\n\s*\(pin [^\n]* (B4|B9|B1|B12) -?\d+ -?\d+\)', '', img); s=s[:a]+img+s[e:]
s=re.sub(r' J2-(B4|B9|B1|B12)(?=[\s)])', '', s)
# VBUS: tách khỏi POWER (0.8mm không thoát được khỏi pad USB-C 0.6mm) -> nhóm USBPWR 0.4mm
s=s.replace('(class POWER MOT1_N MOT2_N MOT3_N MOT4_N VBAT VBUS VSYS', '(class POWER MOT1_N MOT2_N MOT3_N MOT4_N VBAT VSYS')
cls='''    (class USBPWR VBUS
      (circuit
        (use_via Via[0-3]_600:300_um)
      )
      (rule
        (width 400)
        (clearance 150.1)
      )
    )
'''
if '(class PWR04' not in s and '(class USBPWR' not in s:
    i=s.index('    (class POWER'); s=s[:i]+cls+s[i:]
open(W+'/r4.dsn','w').write(s); print('DSN ok; PWR04:', re.findall(r'\(class PWR04[^\n]*', s), '; J2 B-pins còn:', len(re.findall(r'J2-B(4|9|1|12)\b', s)))
PY
rm -f $W/r4.ses
timeout ${TMO:-540} xvfb-run -a java -jar $JAR -de $W/r4.dsn -do $W/r4.ses -mp ${MP:-100} -mt 1 -oit 0.9 -dct 0 > $W/r4.log 2>&1 || true
grep -v "JAVA_TOOL\|_JAVA_OPTIONS\|FRAnalytics\|ERROR null\|CalcFromSide\|segment" $W/r4.log | grep -iE "auto-routing was|Saving|can't improve" | tail -2
ls -la $W/r4.ses
cd $PCB && cp $W/r4_placed.kicad_pcb edudrone_cage.kicad_pcb
timeout 560 python3 finish_routing.py $W/r4.ses 2>&1 | grep -v "memory leak" | grep -E "fanout|gia cố|^DRC"
python3 - <<'PY'
import re
t=open('/tmp/drc_finish.rpt').read()
for bl in re.split(r'\n(?=\[)',t):
    if bl.startswith('[') and not bl.startswith(('[silk','[text','[lib_footprint')):
        print(bl.splitlines()[0][:30],'|',' || '.join(l.strip() for l in bl.splitlines()[2:4])[:200])
PY
