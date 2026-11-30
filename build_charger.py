"""
Blender 5.2 procedural generator for the CASGS-RV EV DC Fast Charger System.
Run: "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b -P build_charger.py
Exports: charger_system.glb, parts_manifest.json, and 4 verification renders.
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parent


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, base_color, roughness=0.4, metallic=0.0, alpha=1.0, emission=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "OPAQUE"
    if emission is not None:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.8
    return mat


def add_bevel(obj, width=0.012, segments=2):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)


def set_extras(obj, role, explode_dir, explode_dist):
    obj["role"] = role
    obj["explode_dir"] = [float(explode_dir[0]), float(explode_dir[1]), float(explode_dir[2])]
    obj["explode_dist"] = float(explode_dist)


def link_to_collection(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=0.01):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    if bevel and bevel > 0:
        add_bevel(obj, width=bevel, segments=2)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)
    set_extras(obj, role, explode_dir, explode_dist)
    link_to_collection(obj, coll)
    return obj


def create_box(name, size, loc, mat, role, explode_dir, explode_dist, coll, bevel=0.012):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=bevel)


def create_cyl(name, radius, depth, loc, rot, mat, role, explode_dir, explode_dist, coll, segs=24, bevel=0.005):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=bevel)


def create_hollow_shell(name, outer, wall, loc, mat, role, explode_dir, explode_dist, coll):
    """Create a realistic cabinet shell open at the front (-Y in Blender -> +Z in glTF)."""
    ox, oy, oz = outer
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    # Back, Left, Right, Top, Bottom panels combined cleanly into the single shell mesh
    panels = [
        ((ox, wall, oz), (0, oy / 2 - wall / 2, 0)),          # Back (+Y)
        ((wall, oy, oz), (-ox / 2 + wall / 2, 0, 0)),         # Left
        ((wall, oy, oz), (ox / 2 - wall / 2, 0, 0)),          # Right
        ((ox, oy, wall), (0, 0, oz / 2 - wall / 2)),          # Top
        ((ox, oy, wall), (0, 0, -oz / 2 + wall / 2)),         # Bottom
    ]
    for sz, pos in panels:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = v.co.x * sz[0] + pos[0]
            v.co.y = v.co.y * sz[1] + pos[1]
            v.co.z = v.co.z * sz[2] + pos[2]
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=0.015)


def create_heatsink(name, loc, mat, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    # Base plate + 10 cooling fins
    ret = bmesh.ops.create_cube(bm, size=1.0)
    for v in ret["verts"]:
        v.co.x *= 0.42
        v.co.y *= 0.04
        v.co.z *= 0.46
    for i in range(10):
        fx = -0.18 + i * 0.04
        f_ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in f_ret["verts"]:
            v.co.x = v.co.x * 0.012 + fx
            v.co.y = v.co.y * 0.09 + 0.06
            v.co.z = v.co.z * 0.44
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=0.002)


def create_vent_louvers(name, loc, mat, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    for i in range(7):
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x *= 0.015
            v.co.y *= 0.28
            v.co.z = v.co.z * 0.02 + (-0.12 + i * 0.04)
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=0.002)


def create_cable(name, start, end, mat, role, explode_dir, explode_dist, coll):
    curve_data = bpy.data.curves.new(name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.024
    curve_data.bevel_resolution = 4
    spline = curve_data.splines.new("BEZIER")
    pts = [
        Vector(start),
        Vector((start[0] + 0.35, start[1] - 0.35, start[2] - 0.55)),
        Vector((end[0] - 0.35, end[1] - 0.25, end[2] - 0.35)),
        Vector(end),
    ]
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    curve_obj = bpy.data.objects.new(name, curve_data)
    bpy.context.scene.collection.objects.link(curve_obj)
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    mesh_obj = bpy.context.active_object
    mesh_obj.name = name
    return finalize_obj(mesh_obj, mat, role, explode_dir, explode_dist, coll, bevel=0.0)


def create_ccs_connector(name, loc, mat_rubber, mat_copper, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    # Handle + nozzle + DC+/DC- pin cylinders
    parts = [
        ((0.08, 0.18, 0.09), (0, 0, 0)),
        ((0.06, 0.08, 0.14), (0, -0.08, -0.05)),
    ]
    for sz, pos in parts:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = v.co.x * sz[0] + pos[0]
            v.co.y = v.co.y * sz[1] + pos[1]
            v.co.z = v.co.z * sz[2] + pos[2]
    for px in (-0.018, 0.018):
        ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.008, radius2=0.008, depth=0.04)
        for v in ret["verts"]:
            v.co.x += px
            v.co.y, v.co.z = v.co.z + 0.10, v.co.y
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat_rubber, role, explode_dir, explode_dist, coll, bevel=0.006)


def create_ev_wheel(name, loc, mat_rubber, mat_alu, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    # Outer tyre
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28, radius1=0.33, radius2=0.33, depth=0.22)
    for v in ret["verts"]:
        v.co.x, v.co.z = v.co.z, v.co.x
    # Inner aluminium rim
    rim = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=20, radius1=0.20, radius2=0.20, depth=0.24)
    for v in rim["verts"]:
        v.co.x, v.co.z = v.co.z, v.co.x
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat_rubber)
    obj.data.materials.append(mat_alu)
    for poly in obj.data.polygons:
        if poly.normal.length > 0 and max(abs(obj.data.vertices[v].co.y) for v in poly.vertices) < 0.21:
            poly.material_index = 1
    return finalize_obj(obj, mat_rubber, role, explode_dir, explode_dist, coll, bevel=0.01)


def create_ev_body(name, loc, mat, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    # Lower chassis with tapered front hood
    lower = bmesh.ops.create_cube(bm, size=1.0)
    for v in lower["verts"]:
        v.co.x *= 1.82
        v.co.y *= 4.15
        v.co.z = v.co.z * 0.56 + 0.50
        if v.co.y < -1.2 and v.co.z > 0.5:
            v.co.z -= 0.14
            v.co.x *= 0.92
    # Sloped fastback cabin
    cabin = bmesh.ops.create_cube(bm, size=1.0)
    for v in cabin["verts"]:
        v.co.x *= 1.50
        v.co.y = v.co.y * 2.20 + 0.25
        v.co.z = v.co.z * 0.52 + 1.02
        if v.co.z > 1.0:
            v.co.x *= 0.86
            if v.co.y < 0:
                v.co.y += 0.45
            else:
                v.co.y -= 0.30
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat, role, explode_dir, explode_dist, coll, bevel=0.07)


def create_transformer(name, loc, mat_alu, mat_green, role, explode_dir, explode_dist, coll):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    # Main tank
    tank = bmesh.ops.create_cube(bm, size=1.0)
    for v in tank["verts"]:
        v.co.x *= 0.92
        v.co.y *= 0.92
        v.co.z *= 1.12
    # 6 side cooling radiator fins
    for i in range(6):
        fy = -0.32 + i * 0.128
        fin = bmesh.ops.create_cube(bm, size=1.0)
        for v in fin["verts"]:
            v.co.x = v.co.x * 1.08
            v.co.y = v.co.y * 0.03 + fy
            v.co.z = v.co.z * 0.82
    # 3 HV bushings on top
    for bx in (-0.25, 0.0, 0.25):
        bush = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=14, radius1=0.055, radius2=0.038, depth=0.26)
        for v in bush["verts"]:
            v.co.x += bx
            v.co.z += 0.68
    bm.to_mesh(mesh)
    bm.free()
    return finalize_obj(obj, mat_alu, role, explode_dir, explode_dist, coll, bevel=0.015)


def build_all():
    clear_scene()

    # Studio PBR Materials
    m_white = make_mat("WhitePowderCoat", (0.97, 0.98, 0.97), roughness=0.36, metallic=0.05)
    m_green = make_mat("GreenAccent", (0.082, 0.502, 0.239), roughness=0.35, metallic=0.10)  # #15803D
    m_glass = make_mat("SmokedGlass", (0.06, 0.09, 0.08), roughness=0.08, metallic=0.10, alpha=0.88)
    m_alu = make_mat("BrushedAluminium", (0.78, 0.82, 0.85), roughness=0.28, metallic=0.90)
    m_rubber = make_mat("BlackRubber", (0.10, 0.12, 0.11), roughness=0.78, metallic=0.0)
    m_copper = make_mat("CopperBusbar", (0.78, 0.45, 0.20), roughness=0.22, metallic=0.95)
    m_red = make_mat("RedEStop", (0.86, 0.15, 0.15), roughness=0.30, metallic=0.05)
    m_pcb = make_mat("ControllerPCB", (0.06, 0.34, 0.20), roughness=0.42, metallic=0.15)
    m_ev = make_mat("EVBodyCoat", (0.89, 0.93, 0.90), roughness=0.25, metallic=0.30)
    m_batt = make_mat("BatteryModule", (0.09, 0.40, 0.22), roughness=0.45, metallic=0.20)
    m_led = make_mat("StatusLED", (0.13, 0.77, 0.37), roughness=0.2, emission=(0.13, 0.77, 0.37))

    # Clean hierarchy collections
    root_coll = bpy.context.scene.collection
    ext_coll = bpy.data.collections.new("Exterior")
    int_coll = bpy.data.collections.new("Internals")
    ev_coll = bpy.data.collections.new("Vehicle")
    grid_coll = bpy.data.collections.new("Grid")
    for c in (ext_coll, int_coll, ev_coll, grid_coll):
        root_coll.children.link(c)

    # Note on coordinate mapping: Blender (X, Y, Z) -> glTF Y-up (X, Z, -Y)
    # Charger cabinet centered at X=0, Y=0, base Z=0.12 -> top Z=2.02
    create_box("CHG_Plinth", (0.96, 0.76, 0.12), (0, 0, 0.06), m_rubber, "shell", (0, -1, 0), 0.35, ext_coll, bevel=0.01)
    create_hollow_shell("CHG_Shell", (0.88, 0.68, 1.84), 0.04, (0, 0, 1.04), m_white, "shell", (0, 1, 0), 0.75, ext_coll)
    create_box("CHG_Door", (0.80, 0.04, 1.76), (0, -0.34, 1.04), m_white, "shell", (-1, 0, 1), 0.95, ext_coll, bevel=0.012)
    create_box("CHG_Display", (0.44, 0.03, 0.32), (0, -0.37, 1.48), m_glass, "shell", (0, 0, 1), 0.85, ext_coll, bevel=0.008)
    create_box("CHG_StatusLEDBar", (0.64, 0.03, 0.045), (0, -0.37, 1.84), m_led, "shell", (0, 0.5, 1), 0.75, ext_coll, bevel=0.005)
    create_cyl("CHG_EStop", 0.038, 0.045, (0.28, -0.37, 1.24), (math.pi / 2, 0, 0), m_red, "shell", (0.5, 0, 1), 0.75, ext_coll, bevel=0.004)
    create_box("CHG_RFIDReader", (0.14, 0.025, 0.10), (-0.24, -0.37, 1.24), m_green, "shell", (-0.5, 0, 1), 0.75, ext_coll, bevel=0.004)
    create_vent_louvers("CHG_VentLouvers", (0.45, 0.0, 0.68), m_alu, "shell", (1, 0, 0), 0.65, ext_coll)
    create_box("CHG_CableHolster", (0.10, 0.14, 0.22), (0.49, -0.10, 1.15), m_green, "cable", (1, 0, 0), 0.55, ext_coll, bevel=0.01)
    create_cable("CHG_Cable", (0.49, -0.10, 1.05), (1.72, -0.15, 0.85), m_rubber, "cable", (0.5, 0.5, 0.5), 0.40, ext_coll)
    create_ccs_connector("CHG_Connector_CCS", (1.72, -0.15, 0.85), m_rubber, m_copper, "cable", (0, 0.3, 1), 0.55, ext_coll)

    # INTERNALS (inside cabinet X in [-0.36..0.36], Y in [-0.24..0.24], Z in [0.20..1.85])
    create_box("INT_ACInputTerminal", (0.22, 0.16, 0.12), (-0.22, 0.12, 0.28), m_copper, "acdc", (-1, 0, 0), 0.85, int_coll, bevel=0.005)
    create_box("INT_Breaker", (0.16, 0.14, 0.20), (0.14, 0.12, 0.32), m_rubber, "acdc", (1, 0, 0), 0.85, int_coll, bevel=0.006)
    create_box("INT_ACDC_Module", (0.56, 0.36, 0.28), (0, 0.04, 0.62), m_alu, "acdc", (-1, 0, 0.4), 1.05, int_coll, bevel=0.012)

    # DC-Link Capacitor Bank (housing + 6 separate cylinders)
    create_box("INT_DCLink_CapBank", (0.58, 0.34, 0.08), (0, 0.02, 0.88), m_green, "dclink", (0, 0.4, 1), 0.90, int_coll, bevel=0.008)
    for i in range(6):
        cx = -0.20 + (i % 3) * 0.20
        cy = -0.06 if i < 3 else 0.10
        create_cyl(f"INT_DCLink_Cap_{i+1}", 0.058, 0.24, (cx, cy, 1.04), (0, 0, 0), m_alu, "dclink", (0, 0.6, 1), 1.05, int_coll, segs=24, bevel=0.006)

    create_box("INT_DCDC_Module", (0.54, 0.34, 0.24), (0, 0.04, 1.34), m_alu, "dcdc", (1, 0, 0.4), 1.05, int_coll, bevel=0.012)
    create_heatsink("INT_HeatSink", (0, 0.22, 1.02), m_alu, "dcdc", (0, 0, -1), 0.95, int_coll)
    create_cyl("INT_Fan_1", 0.12, 0.05, (-0.18, 0.26, 1.56), (math.pi / 2, 0, 0), m_rubber, "shell", (-0.4, 0.4, -1), 0.95, int_coll, bevel=0.004)
    create_cyl("INT_Fan_2", 0.12, 0.05, (0.18, 0.26, 1.56), (math.pi / 2, 0, 0), m_rubber, "shell", (0.4, 0.4, -1), 0.95, int_coll, bevel=0.004)
    create_box("INT_Contactors", (0.24, 0.14, 0.14), (0.20, -0.10, 0.44), m_copper, "dcdc", (1, -0.2, 0.5), 0.90, int_coll, bevel=0.005)
    create_box("INT_Busbars", (0.06, 0.04, 0.95), (-0.28, -0.12, 0.95), m_copper, "dclink", (-1, 0, 0.5), 0.95, int_coll, bevel=0.004)
    create_box("INT_Controller_PCB", (0.26, 0.04, 0.22), (-0.12, -0.18, 1.64), m_pcb, "controller", (-0.5, 0.5, 1), 1.10, int_coll, bevel=0.004)
    create_box("INT_SensorModule", (0.18, 0.08, 0.14), (0.18, -0.18, 1.62), m_green, "sensor", (0.5, 0.5, 1), 1.10, int_coll, bevel=0.004)

    # VEHICLE (placed at X = 2.65 m)
    ev_x = 2.65
    create_ev_body("EV_Body", (ev_x, 0, 0), m_ev, "battery", (0, 1, 0), 0.70, ev_coll)
    create_ev_wheel("EV_Wheel_FL", (ev_x - 0.88, -1.25, 0.33), m_rubber, m_alu, "battery", (-1, 0, 0), 0.55, ev_coll)
    create_ev_wheel("EV_Wheel_FR", (ev_x + 0.88, -1.25, 0.33), m_rubber, m_alu, "battery", (1, 0, 0), 0.55, ev_coll)
    create_ev_wheel("EV_Wheel_RL", (ev_x - 0.88, 1.25, 0.33), m_rubber, m_alu, "battery", (-1, 0, 0), 0.55, ev_coll)
    create_ev_wheel("EV_Wheel_RR", (ev_x + 0.88, 1.25, 0.33), m_rubber, m_alu, "battery", (1, 0, 0), 0.55, ev_coll)
    create_box("EV_ChargePort", (0.06, 0.18, 0.18), (ev_x - 0.92, -0.15, 0.85), m_green, "battery", (-1, 0, 0), 0.65, ev_coll, bevel=0.006)
    create_box("EV_BatteryPack", (1.35, 2.20, 0.16), (ev_x, 0, 0.24), m_alu, "battery", (0, -1, 0), 0.60, ev_coll, bevel=0.015)
    for i in range(4):
        my = -0.72 + i * 0.48
        create_box(f"EV_BatteryModule_{i+1}", (1.16, 0.38, 0.12), (ev_x, my, 0.32), m_batt, "battery", (0, 0.5, 0), 0.55, ev_coll, bevel=0.008)

    # GRID (placed at X = -2.35 m)
    grid_x = -2.35
    create_transformer("GRID_Transformer", (grid_x, 0.2, 0.58), m_alu, m_green, "grid", (-1, 0, 0), 0.65, grid_coll)
    create_cyl("GRID_Pole", 0.14, 3.4, (grid_x - 0.85, 0.9, 1.7), (0, 0, 0), m_rubber, "grid", (-1, 1, 0), 0.70, grid_coll, segs=16, bevel=0.01)

    # Studio Ground & Lighting for verification renders
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, 0))
    ground = bpy.context.active_object
    ground.name = "_RenderGround"
    ground.data.materials.append(make_mat("StudioFloor", (0.92, 0.97, 0.94), roughness=0.85))

    bpy.ops.object.light_add(type="SUN", location=(5, -6, 8))
    sun = bpy.context.active_object
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(52), 0, math.radians(32))

    bpy.ops.object.light_add(type="AREA", location=(-4, -5, 5))
    area = bpy.context.active_object
    area.data.energy = 180.0
    area.data.size = 4.0

    # Export GLB (exclude _RenderGround and lights)
    bpy.ops.object.select_all(action="DESELECT")
    manifest = []
    total_tris = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH" and not obj.name.startswith("_"):
            obj.select_set(True)
            tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
            total_tris += tris
            manifest.append({
                "name": obj.name,
                "role": obj.get("role", "shell"),
                "explode_dir": list(obj.get("explode_dir", [0, 0, 0])),
                "explode_dist": float(obj.get("explode_dist", 0.0)),
                "triangles": tris,
            })

    glb_path = ROOT / "charger_system.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_extras=True,
        export_apply=True,
        export_materials="EXPORT",
        export_yup=True,
    )

    manifest_path = ROOT / "parts_manifest.json"
    manifest_path.write_text(
        json.dumps({"total_triangles": total_tris, "part_count": len(manifest), "parts": manifest}, indent=2),
        encoding="utf-8",
    )

    # Render 4 verification angles
    renders_dir = ROOT / "renders"
    renders_dir.mkdir(exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in scene.render.bl_rna.properties["engine"].enum_items] else "CYCLES"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 450
    scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.965, 0.985, 0.97, 1.0)

    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    scene.camera = cam
    cam.data.lens = 42

    angles = [
        ("angle1_front34.png", (3.6, -5.8, 2.6), (0.3, 0.0, 0.9)),
        ("angle2_rear34.png", (-3.8, 5.2, 2.8), (0.2, 0.0, 0.9)),
        ("angle3_charger_closeup.png", (1.4, -2.4, 1.4), (0.0, 0.0, 1.0)),
        ("angle4_top_overview.png", (0.0, -5.5, 5.2), (0.2, 0.0, 0.6)),
    ]
    for fname, pos, tgt in angles:
        cam.location = pos
        direction = Vector(tgt) - Vector(pos)
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(renders_dir / fname)
        bpy.ops.render.render(write_still=True)

    # Re-import GLB in a clean scene to verify every node name exists
    expected_names = {m["name"] for m in manifest}
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported_names = {o.name for o in bpy.data.objects if o.type == "MESH"}
    missing = expected_names - imported_names
    print(f"EXPORTED: {glb_path.name} ({glb_path.stat().st_size} bytes), parts={len(manifest)}, tris={total_tris}, missing_on_reimport={missing}")


if __name__ == "__main__":
    build_all()
