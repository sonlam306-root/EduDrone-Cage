// =====================================================================
//  EduDrone Cage v0.1  —  khung + lồng cầu tham số cho drone 8520 / 65mm
//  Arden · THCS Kim Đồng
//
//  Gốc toạ độ = tâm cầu = mặt phẳng giữa của tay khung (z = 0).
//  Lồng: 12 gân nửa vòng (in phẳng) + vòng xích đạo (liền khung)
//        + hub trên + vòng đế dưới (hở cho cảm biến quang học / ToF).
//
//  Xuất từng chi tiết:
//    openscad -D 'part="frame"'      -o frame.stl      edudrone_cage.scad
//    openscad -D 'part="rib"'        -o rib.stl        edudrone_cage.scad   (in 12 cái)
//    openscad -D 'part="hub_top"'    -o hub_top.stl    edudrone_cage.scad
//    openscad -D 'part="hub_bottom"' -o hub_bottom.stl edudrone_cage.scad
//    part="assembly" / "exploded" / "plate" để xem
// =====================================================================

part = "assembly";

/* ---------- Động cơ & cánh ---------- */
prop_d        = 65;      // đường kính cánh
motor_d       = 8.5;     // motor coreless 8520
motor_len     = 20;
motor_pitch   = 72;      // cạnh hình vuông giữa 4 motor (cánh cách nhau 7mm)
prop_z        = 12;      // mặt phẳng cánh so với tâm cầu

/* ---------- Lồng cầu ---------- */
R             = 93;      // bán kính ngoài lồng (Ø186)
rib_t         = 1.8;     // bề dày gân theo phương bán kính (in trong mặt phẳng)
rib_w         = 1.4;     // bề rộng gân theo phương tiếp tuyến (= chiều cao in)
n_ribs        = 12;
rib_phase     = 15;      // gân ở 15°,45°,...: trục pin (y) nằm giữa khe 30°, rút pin không vướng gân

hub_h         = 2.6;      // bề dày hub
top_hub_ro    = 18;      // hub trên: bán kính ngoài
top_hub_ri    = 11;      //            bán kính trong (lỗ thoát gió)
bot_hub_ro    = 32;      // vòng đế: bán kính ngoài
bot_hub_ri    = 27;      //           bán kính trong -> lỗ Ø54 cho PMW3901/VL53L1X (không thu nhỏ: nón nhìn 42° chỉ dư ~1mm)
band          = 2.0;     // vành liền còn lại phía trong hub

ring_w        = 2.0;     // vòng xích đạo (liền khung): bề rộng bán kính
ring_h        = 2.5;
clr           = 0.2;     // khe lắp ghép
hub_skin      = 0.8;     // nắp (hub trên) / sàn (vòng đế) che kín rãnh -> rãnh mù

/* ---------- Khung ---------- */
arm_w         = 3.0;
arm_h         = 4;
spoke_w       = 2.4;     // đoạn từ motor ra vòng xích đạo
spoke_h       = 2.6;
tube_wall     = 1.2;
tube_h        = 10;      // đỉnh ống z=8, thấp hơn đỉnh motor -> hub cánh không cọ
tube_z0       = -2;      // đáy ống kẹp motor = mặt bàn in
motor_fit     = -0.1;    // ép chặt (âm = chặt hơn)

plate_sz      = 40;
plate_t       = 1.6;
pcb_w         = 36;  pcb_l = 44;  pcb_t = 1.0;   // PCB rev A
pcb_hole_dx   = 28;  pcb_hole_dy = 34;   // lỗ M2 ở 4 góc PCB (cách mép 3mm)
standoff_h    = 4;
standoff_od   = 4.6;
m2_tap        = 1.8;

batt_w        = 17.5;  batt_l = 60;  batt_h = 8.5;    // LiPo 1S 550mAh
cradle_wall   = 1.0;
cradle_bar_w  = 4;
cradle_bar_t  = 1.2;

cradle_screw_x= 14;
imu_w = 21; imu_l = 16; imu_t = 1.6;          // module GY-521 (rev B), gắn mặt dưới PCB, mặt chip quay LÊN (vào PCB)
imu_header = 2.5;                              // nhựa header 2.54 giữa PCB và mặt linh kiện module (linh kiện cao ~1.1mm lọt trong khe)
imu_y0 = -5.4;                                 // mép sau module (CAD: +y = phía trước) -> chip MPU ~ y +2.7
arm_r0 = 16.5;                                 // tay bắt đầu từ khung chữ nhật, chừa trống tâm cho module IMU
flow_sz       = 20;     // board cảm biến quang học + ToF 20x20
flow_hole     = 15;     // 2 lỗ M2 cách nhau 15mm

$fn = 64;

/* ======== tiện ích ======== */
r_m      = motor_pitch / sqrt(2);
rin      = R - rib_t;
function rho_in(z)  = sqrt(rin*rin - z*z);
function z_at(rho)  = sqrt(rin*rin - rho*rho);

z_top    = z_at(top_hub_ro + 0.3);           // mặt trên hub trên
z_bot    = -z_at(bot_hub_ro + 0.3);          // mặt đáy vòng đế (chạm sàn)

module arm_bar(a, r0, r1, w, h) {
    rotate([0,0,a]) translate([r0, -w/2, -h/2]) cube([r1-r0, w, h]);
}

/* ======== GÂN (2D trong mặt phẳng rho-z) ======== */
module rib2d() {
    // cung tròn
    intersection() {
        difference() { circle(r=R, $fn=360); circle(r=rin, $fn=360); }
        translate([0, z_bot]) square([R+1, z_top - z_bot]);
    }
    // tab trên: nằm trong rãnh hub trên
    translate([top_hub_ri + band, z_top - hub_h])
        square([rho_in(z_top - hub_h) + 0.6 - (top_hub_ri + band), hub_h - hub_skin]);
    // tab dưới: nằm trong rãnh vòng đế
    translate([bot_hub_ri + band, z_bot + hub_skin])
        square([rho_in(z_bot + hub_h) + 0.6 - (bot_hub_ri + band), hub_h - hub_skin]);
}
module rib_flat()   { linear_extrude(rib_w) rib2d(); }               // để in
module rib_placed(a){ rotate([0,0,a]) rotate([90,0,0])
                        linear_extrude(rib_w, center=true) rib2d(); }
module rib_cut(a)   { rotate([0,0,a]) rotate([90,0,0])
                        linear_extrude(rib_w + 2*clr, center=true)
                        offset(delta=clr) rib2d(); }
module all_rib_cuts(){ for (i=[0:n_ribs-1]) rib_cut(rib_phase + i*360/n_ribs); }

/* ======== HUB ======== */
module hub_top() {
    difference() {
        translate([0,0,z_top-hub_h])
            difference() { cylinder(r=top_hub_ro, h=hub_h);
                           translate([0,0,-1]) cylinder(r=top_hub_ri, h=hub_h+2); }
        all_rib_cuts();
    }
}
module hub_bottom() {
    difference() {
        translate([0,0,z_bot])
            difference() { cylinder(r=bot_hub_ro, h=hub_h);
                           translate([0,0,-1]) cylinder(r=bot_hub_ri, h=hub_h+2); }
        all_rib_cuts();
    }
}

/* ======== KHUNG ======== */
module motor_tube_solid() { cylinder(d=motor_d + motor_fit + 2*tube_wall, h=tube_h); }
module motor_tube_hole() {
    translate([0,0,-1]) cylinder(d=motor_d + motor_fit, h=tube_h+2);
    // khe kẹp đàn hồi + đường dây
    translate([-0.6, 0, -1]) cube([1.2, motor_d, tube_h+2]);
}

module equator_ring() {
    difference() {
        union() {
            translate([0,0,-arm_h/2]) difference() {
                cylinder(r=rin, h=ring_h, $fn=240);
                translate([0,0,-1]) cylinder(r=rin-ring_w, h=ring_h+2, $fn=240);
            }
            // khối chữ U giữ gân
            for (i=[0:n_ribs-1]) rotate([0,0,rib_phase + i*360/n_ribs])
                translate([rin-ring_w, -(rib_w/2 + clr + 1.2), -arm_h/2])
                    cube([ring_w + rib_t, rib_w + 2*clr + 2.4, ring_h]);
        }
        all_rib_cuts();
    }
}

module battery_cradle() { difference() { battery_cradle_body();
    for (s=[-1,1], y=[-batt_l/2 + 12, batt_l/2 - 12])
        translate([s*(batt_w/2 + 0.3 + cradle_wall/2), y, -arm_h/2 - (batt_h+0.4)/2]) cube([cradle_wall+2, 11, 2.2], center=true);
} }
module battery_cradle_body() {
    z0 = -arm_h/2;                      // mặt dưới tấm
    in_w = batt_w + 0.6;
    depth = batt_h + 0.4;
    // 2 tai bắt vít M2 lên tấm giữa
    for (s=[-1,1]) translate([s*cradle_screw_x, 0, z0 - 2.5]) difference() {
        hull() { cylinder(d=5, h=2.5); translate([-s*(cradle_screw_x - in_w/2 - cradle_wall/2),0,0]) cylinder(d=5, h=2.5); }
        translate([0,0,-1]) cylinder(d=m2_tap, h=5);
    }
    // 2 thành dọc
    for (s=[-1,1]) translate([s*(in_w/2 + cradle_wall/2) - cradle_wall/2, -batt_l/2, z0 - depth])
        cube([cradle_wall, batt_l, depth]);
    // cửa sổ luồn dây velcro 10mm (2 đầu khay)
    // (cắt trong module cradle_cut)
    // 3 thanh đỡ đáy
    for (y=[-batt_l/2 + cradle_bar_w/2, batt_l/2 - cradle_bar_w/2])
        translate([-(in_w/2+cradle_wall), y - cradle_bar_w/2, z0 - depth - cradle_bar_t])
            cube([in_w + 2*cradle_wall, cradle_bar_w, cradle_bar_t]);
    // đế gắn board cảm biến (giữa)
    difference() {
        translate([-(flow_sz+2)/2, -(flow_sz+2)/2, z0 - depth - cradle_bar_t])
            cube([flow_sz+2, flow_sz+2, cradle_bar_t]);
        translate([-(flow_sz-6)/2, -(flow_sz-6)/2, z0 - depth - cradle_bar_t - 1])
            cube([flow_sz-6, flow_sz-6, cradle_bar_t+2]);
    }
    for (s=[-1,1]) translate([s*flow_hole/2, 0, z0 - depth - cradle_bar_t - 2])
        difference() { cylinder(d=4, h=2); translate([0,0,-1]) cylinder(d=m2_tap, h=4); }
}

module frame() {
    difference() {
        union() {
            // khung giữa rỗng nối 4 cột PCB (thay tấm đặc)
            // khung chữ nhật cao bằng tay (arm_h) -> cứng, tay nối vào khung; tâm trống cho module GY-521
            translate([0,0,-arm_h/2]) linear_extrude(arm_h) difference() {
                square([pcb_hole_dx + 3, pcb_hole_dy + 3], center=true);
                square([pcb_hole_dx - 3, pcb_hole_dy - 3], center=true);
            }
            // tay + nan ra vòng
            for (k=[0:3]) {
                a = 45 + k*90;
                arm_bar(a, arm_r0, r_m, arm_w, arm_h);
                translate([0,0,-arm_h/2 + spoke_h/2])
                    arm_bar(a, r_m, rin - ring_w/2, spoke_w, spoke_h);
                rotate([0,0,a]) translate([r_m, 0, tube_z0]) motor_tube_solid();
            }
            // cột PCB
            for (sx=[-1,1], sy=[-1,1])
                translate([sx*pcb_hole_dx/2, sy*pcb_hole_dy/2, -arm_h/2 + plate_t])
                    cylinder(d=standoff_od, h=standoff_h);
            equator_ring();
            // boss Ø5 quanh lỗ vít khay pin
            for (s=[-1,1]) translate([s*cradle_screw_x, 0, -arm_h/2]) cylinder(d=5, h=plate_t);   // Ø5: chừa 1mm cho module GY-521 rộng tới 21.5mm
        }
        // lỗ motor
        for (k=[0:3]) rotate([0,0,45 + k*90]) translate([r_m, 0, tube_z0]) motor_tube_hole();
        // lỗ M2 cột PCB
        for (sx=[-1,1], sy=[-1,1])
            translate([sx*pcb_hole_dx/2, sy*pcb_hole_dy/2, -10]) cylinder(d=m2_tap, h=30);
        // 2 lỗ M2 bắt khay pin (vít từ trên xuống, nằm dưới PCB)
        for (s=[-1,1]) translate([s*cradle_screw_x, 0, -10]) cylinder(d=2.3, h=20);
    }
}

/* ======== DUMMY để xem lắp ráp ======== */
module dummies() {
    for (k=[0:3]) rotate([0,0,45 + k*90]) translate([r_m, 0, 0]) {
        color("silver") translate([0,0,prop_z - 3 - motor_len]) cylinder(d=motor_d, h=motor_len);
        color("gray")   translate([0,0,prop_z - 3]) cylinder(d=1, h=5);
        color([1,0.4,0.1,0.35]) translate([0,0,prop_z]) cylinder(d=prop_d, h=0.8);
    }
    color("darkgreen") translate([-pcb_w/2, -pcb_l/2, -arm_h/2 + plate_t + standoff_h]) cube([pcb_w, pcb_l, pcb_t]);
    color("lightgray") translate([-15.4/2, pcb_l/2 - 20.5 - 2, -arm_h/2 + plate_t + standoff_h + pcb_t])
        cube([15.4, 20.5, 2.4]);                                  // ESP32-S3-MINI-1
    color("teal") translate([-imu_w/2, imu_y0, -arm_h/2 + plate_t + standoff_h - imu_header - imu_t])
        cube([imu_w, imu_l, imu_t]);                              // GY-521 (rev B) dưới PCB
    color("royalblue") translate([-batt_w/2, -batt_l/2, -arm_h/2 - batt_h - 0.2]) cube([batt_w, batt_l, batt_h]);
    color("purple") translate([-flow_sz/2, -flow_sz/2, -arm_h/2 - batt_h - 0.4 - cradle_bar_t - 2 - 1.2])
        cube([flow_sz, flow_sz, 1.2]);
}

module cage_assembly(explode=0) {
    color("tomato") frame();
    color("tomato") translate([0,0,-explode/3]) battery_cradle();
    color("gold") for (i=[0:n_ribs-1]) rib_placed(rib_phase + i*360/n_ribs);
    color("orange") translate([0,0, explode]) hub_top();
    color("orange") translate([0,0,-explode]) hub_bottom();
    dummies();
}

/* ======== chọn chi tiết ======== */
if (part == "assembly")   cage_assembly();
if (part == "exploded")   cage_assembly(25);
if (part == "frame")      translate([0,0,arm_h/2]) frame();     // mặt đáy tay/vòng nằm trên bàn in
if (part == "cradle")     rotate([180,0,0]) translate([0,0,arm_h/2]) battery_cradle();   // in lật ngược, tai nằm trên bàn
if (part == "rib")        rib_flat();
if (part == "hub_top")    translate([0,0,-(z_top-hub_h)]) hub_top();
if (part == "hub_bottom") translate([0,0,-z_bot]) hub_bottom();
if (part == "inner")      { color("tomato") frame(); color("tomato") battery_cradle(); dummies(); }
if (part == "plate")      { rib_flat(); }

echo(str("Ø lồng = ", 2*R, " mm; z_top=", z_top, " z_bot=", z_bot,
         "; khe cánh-lồng (mặt trong) = ", rho_in(prop_z) - (r_m + prop_d/2), " mm"));
