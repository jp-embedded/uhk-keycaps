// Original flat-face, face-down-printable UHK caps. Load generated/keymap.scad,
// which supplies settings and font-independent glyph polygons before this file.
// Coordinates in raw_cap(): readable glyph XY, face Z=0, cap extends into +Z.
// Printed caps mirror Y, so the finished face reads correctly after flipping.

scene = is_undef(scene) ? "test" : scene;          // test, key, plate, layout, homing
part = is_undef(part) ? "assembly" : part;        // assembly, body, legends
orientation = is_undef(orientation) ? "print" : orientation; // print, readable
key_id = is_undef(key_id) ? "R00" : key_id;
socket_adjustment = is_undef(socket_adjustment) ? 0 : socket_adjustment;
allow_unverified_mounts = is_undef(allow_unverified_mounts) ? false : allow_unverified_mounts;
skip_unresolved = is_undef(skip_unresolved) ? false : skip_unresolved;
_homing_keys = is_undef(homing_keys) ? [] : homing_keys;
_homing_groove_length = is_undef(homing_groove_length) ? 3.5 : homing_groove_length;
_homing_groove_width = is_undef(homing_groove_width) ? 0.7 : homing_groove_width;
_homing_groove_depth = is_undef(homing_groove_depth) ? 0.3 : homing_groove_depth;
_homing_groove_front_inset = is_undef(homing_groove_front_inset) ? 1.6 : homing_groove_front_inset;
_homing_groove_position = is_undef(homing_groove_position) ? "front" : homing_groove_position;
_face_chamfer = is_undef(face_chamfer) ? 1.0 : face_chamfer;

$fn = 48;
eps = 0.02;
backing = is_undef(legend_backing) ? 0 : legend_backing;
// Record: [id, width_u, layout_x, layout_y, plate_x, plate_y,
//          switch_xy, stabilizer_xy_list, mount_ready, legend_shapes].
// Shape: [points, paths, [xmin,ymin,xmax,ymax]].
function cap_width(cap, top=false) = (top ? top_width_1u : bottom_width_1u) + (cap[1]-1)*pitch;
function width_at_z(cap, z) = cap_width(cap, true) + (cap_width(cap)-cap_width(cap,true))*z/height;
function typing_face_depth() = top_width_1u+(bottom_width_1u-top_width_1u)*_face_chamfer/height-2*_face_chamfer;
function selected_caps() = [for (cap=cap_data) if (!skip_unresolved || cap[8]) cap];
homing_caps = [for (id=_homing_keys) for (cap=cap_data) if (cap[0]==id) cap];
unique_homing_keys = [for (id=_homing_keys)
    if (len([for (other=_homing_keys) if (other==id) other])==1) id];

assert(!is_undef(cap_data), "Open generated/keymap.scad, not keycaps.scad directly");
assert(scene=="test" || scene=="key" || scene=="plate" || scene=="layout" || scene=="homing", "Unknown scene");
assert(scene!="homing" || len(_homing_keys)>0, "Homing scene requires at least one configured homing key");
assert(scene!="homing" || len(unique_homing_keys)==len(_homing_keys), "Homing scene has duplicate physical key IDs");
assert(scene!="homing" || len(homing_caps)==len(_homing_keys), "Homing scene contains an unknown physical key ID");
assert(_homing_groove_position=="center" || _homing_groove_position=="front",
       "Homing groove position must be center or front");
assert(part=="assembly" || part=="body" || part=="legends", "Unknown part");
assert(orientation=="print" || orientation=="readable", "Unknown orientation");
assert(legend_depth>0 && backing>=0 && legend_depth+backing<=roof, "Invalid inlay thickness");
assert(roof+rib_height < height-stem_socket_depth, "Ribs intersect socket floor");

module rounded_rect(w, d, r) {
    assert(w>2*r && d>2*r, "Corner radius too large");
    offset(r=r) square([w-2*r,d-2*r], center=true);
}

module loft(w0, d0, w1, d1, h, r) {
    hull() {
        linear_extrude(eps) rounded_rect(w0,d0,r);
        translate([0,0,h-eps]) linear_extrude(eps) rounded_rect(w1,d1,r);
    }
}

module glyphs(cap) {
    for (shape=cap[9]) polygon(points=shape[0], paths=shape[1], convexity=10);
}

// Recessed horizontal homing groove. The raw front is -Y; cap_at() mirrors Y
// for print orientation, putting front-positioned grooves at +Y on the face.
module homing_groove_cut(cap) {
    if (len([for (id=_homing_keys) if (id==cap[0]) id])>0) {
        assert(_homing_groove_width>0 && _homing_groove_length>=_homing_groove_width,
               "Invalid homing groove width/length");
        assert(_homing_groove_depth>0 && _homing_groove_depth<roof,
               "Homing groove must remain shallower than the roof");
        groove_y = _homing_groove_position=="center"
            ? 0
            : -typing_face_depth()/2 + _homing_groove_front_inset;
        groove_offset = (_homing_groove_length-_homing_groove_width)/2;
        translate([0,groove_y,-eps])
            linear_extrude(_homing_groove_depth+eps)
                hull() {
                    translate([-groove_offset,0])
                        circle(d=_homing_groove_width);
                    translate([groove_offset,0])
                        circle(d=_homing_groove_width);
                }
    }
}

// Remove a local backing pocket from the end of the translucent inlay to the
// hollow interior. Black outside these pockets retains the full roof thickness.
// Cut through ribs in the light path, but keep the full round section of
// each mount boss all the way up to the underside of the inlay.
module light_pockets(cap, depth, cut_height) {
    difference() {
        union() for (shape=cap[9]) {
            b=shape[2];
            translate([b[0]-light_pocket_margin,b[1]-light_pocket_margin,depth])
                cube([b[2]-b[0]+2*light_pocket_margin,b[3]-b[1]+2*light_pocket_margin,cut_height]);
        }
        mount_points(cap) cylinder(h=height+depth+2*eps,d=stem_outer_diameter);
    }
}

module shell(cap) {
    // The typing face is at Z=0. Inset its outline, then blend out to the
    // existing skirt taper at the chamfer shoulder.
    shoulder_z = _face_chamfer;
    shoulder_depth = top_width_1u+(bottom_width_1u-top_width_1u)*shoulder_z/height;
    difference() {
        hull() {
            linear_extrude(eps)
                rounded_rect(width_at_z(cap,shoulder_z)-2*_face_chamfer,
                             shoulder_depth-2*_face_chamfer,corner_radius-_face_chamfer);
            translate([0,0,shoulder_z-eps]) linear_extrude(eps)
                rounded_rect(width_at_z(cap,shoulder_z),shoulder_depth,corner_radius);
            translate([0,0,height-eps]) linear_extrude(eps)
                rounded_rect(cap_width(cap),bottom_width_1u,corner_radius);
        }
        translate([0,0,roof])
            loft(width_at_z(cap,roof)-2*wall,
                 top_width_1u+(bottom_width_1u-top_width_1u)*roof/height-2*wall,
                 cap_width(cap)-2*wall,bottom_width_1u-2*wall,
                 height-roof+eps,max(0.25,corner_radius-wall));
    }
}

module cross_2d(span, bar) {
    union() {
        square([span,bar],center=true);
        square([bar,span],center=true);
    }
}

module socket_cut(adjustment) {
    span=stem_socket_span+adjustment;
    bar=stem_socket_bar+adjustment;
    assert(bar>0 && span>bar && span+2*stem_leadin<stem_outer_diameter,
           "Socket adjustment invalid or leaves no stem wall");
    translate([0,0,height-stem_socket_depth])
        linear_extrude(stem_socket_depth+eps) cross_2d(span,bar);
    // Slightly wider mouth, not a sharp force-fit edge.
    hull() {
        translate([0,0,height-0.3]) linear_extrude(eps) cross_2d(span,bar);
        translate([0,0,height]) linear_extrude(eps) cross_2d(span+2*stem_leadin,bar+2*stem_leadin);
    }
}

module mount_points(cap) {
    translate([cap[6][0],cap[6][1],0]) children();
    for (point=cap[7]) translate([point[0],point[1],0]) children();
}

module supports(cap) {
    mount_points(cap) translate([0,0,roof-eps]) cylinder(h=height-roof+eps,d=stem_outer_diameter);
    // Continuous along X between mount bosses; transverse ribs at each boss.
    translate([0,0,roof-eps])
        linear_extrude(rib_height+eps) square([width_at_z(cap,roof)-wall,rib_width],center=true);
    mount_points(cap) translate([0,0,roof-eps])
        linear_extrude(rib_height+eps)
            square([rib_width,top_width_1u+(bottom_width_1u-top_width_1u)*roof/height-wall],center=true);
}

module body(cap, depth, adjustment) {
    difference() {
        union() { shell(cap); supports(cap); }
        // End flush with the inlay so stem-backed glyphs have no air gap.
        translate([0,0,-eps]) linear_extrude(depth+eps) glyphs(cap);
        light_pockets(cap,depth,height+eps);
        mount_points(cap) socket_cut(adjustment);
        homing_groove_cut(cap);
    }
}

module raw_cap(cap, depth, adjustment) {
    assert(depth>0 && depth+backing<=roof, "Test inlay and backing thicker than roof");
    assert($preview || cap[8] || allow_unverified_mounts,
           str(cap[0], ": unresolved mount. Measure and update uhk60_layout.json first; preview is allowed."));
    if (part=="body" || part=="assembly") color([0.07,0.075,0.08]) body(cap,depth,adjustment);
    if (part=="legends" || part=="assembly") color([0.75,0.91,0.92]) union() {
        linear_extrude(depth) glyphs(cap);
        if (backing>0) light_pockets(cap,depth,backing);
    }
}

module cap_at(cap, xy, depth=legend_depth, adjustment=socket_adjustment) {
    translate([xy[0],xy[1],0]) {
        if (orientation=="print") mirror([0,1,0]) raw_cap(cap,depth,adjustment);
        else mirror([0,0,1]) raw_cap(cap,depth,adjustment);
    }
}

if (scene=="key") {
    chosen=[for (cap=cap_data) if (cap[0]==key_id) cap];
    assert(len(chosen)==1,str("Unknown physical key ID: ",key_id));
    cap_at(chosen[0],[0,0]);
} else if (scene=="layout" || scene=="plate") {
    for (cap=selected_caps()) cap_at(cap, scene=="layout" ? [cap[2],cap[3]] : [cap[4],cap[5]]);
} else if (scene=="homing") {
    if (len(homing_caps)>0) {
        spacing=max([for (cap=homing_caps) cap_width(cap)])+6.9;
        for (i=[0:len(homing_caps)-1]) cap_at(homing_caps[i],[i*spacing,0]);
    }
} else {
    // Test plate, viewed from +Z in the slicer, not from the finished typing face:
    // y=0: bicycle icon on a 1U cap.
    // y=25: font-weight comparisons, all with the same socket and inlay depth.
    // y=50: actual L30 1.75U cap (centered mount assumption).
    for (cap=test_caps) cap_at(cap,[cap[4],cap[5]]);
    wider=[for (cap=cap_data) if (cap[0]=="L30") cap];
    if (len(wider)==1) cap_at(wider[0],[25,50]);
}
