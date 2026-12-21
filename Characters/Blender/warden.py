"""Warden preset: adult, fully clothed, rigged and independent of any character database."""

import math
import bmesh
import bpy
from mathutils import Euler, Vector

PALETTES = {
    "tide": ("152F47", "175461", "62E4E7", "D59749", "62322A", "09192C"),
    "ember": ("51223D", "AA3B35", "FFD98A", "F2BC75", "693543", "17152C"),
    "frost": ("364863", "8CAFB2", "8BDBFF", "DFCCAC", "544665", "182438"),
}


def material(name, hexcode, metal=0.0, rough=0.55, glow=0.0):
    def linear(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    color = tuple(linear(u) for u in bytes.fromhex(hexcode)) + (1.0,)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    mat.diffuse_color = bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    mat.use_backface_culling = False
    if glow:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = glow
    return mat


def palette(key):
    main, trim, eye, metal, leather, dark = PALETTES[key]
    return [
        material("Deep wool", main),
        material("Mantle", trim, 0.05),
        material("Enamel", eye, 0.05, 0.24, 2.15),
        material("Antique brass", metal, 0.48, 0.29),
        material("Oxblood", leather, 0.1, 0.56),
        material("Midnight", dark, 0.05),
        material("Bronze", "906039", 0.57, 0.29),
        material("Shadow", "080F19", 0.0, 0.92),
        material("Brushed steel", "456079", 0.56, 0.38),
        material("Ivory", "F4DCA6", 0.22, 0.4),
    ]


def coat(rig, mats):
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    clothes = []
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            continue
        mesh = bpy.data.meshes.new_from_object(
            obj.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph
        )
        obj.modifiers.clear()
        obj.data = mesh
        mesh.materials.clear()
        for m in mats:
            mesh.materials.append(m)
        hood = obj.name.endswith("robe_hood")
        robe = obj.name.endswith("monk_robe")
        if obj.name == "Human":
            # The body is completely covered. Retain only the gloves and a short covered collar.
            bm = bmesh.new()
            bm.from_mesh(mesh)
            gone = [
                v
                for v in bm.verts
                if not (abs(v.co.x) > 0.38 and 0.78 < v.co.z < 1.15 or v.co.z > 1.39 and v.co.z < 1.49)
            ]
            bmesh.ops.delete(bm, geom=gone, context="VERTS")
            bm.to_mesh(mesh)
            bm.free()
            for v in mesh.vertices:
                if v.co.x < -0.455 and v.co.y < -0.237:
                    f = min(1, (-0.237 - v.co.y) * 13)
                    v.co.x += f * (-0.49 - v.co.x) * 0.87
                    v.co.z += f * (1.01 - v.co.z) * 0.72
                    v.co.y += f * (-0.30 - v.co.y) * 0.85
        elif robe:
            # Short fighting coat. A continuous ankle-length skirt would require a separate cloth rig.
            bm = bmesh.new()
            bm.from_mesh(mesh)
            for z in (0.865, 0.874, 0.902, 0.906):
                bmesh.ops.bisect_plane(
                    bm,
                    geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
                    dist=0.00001,
                    plane_co=(0, 0, z),
                    plane_no=(0, 0, 1),
                    clear_inner=(z == 0.865),
                )
            bm.to_mesh(mesh)
            bm.free()
        elif "pants" in obj.name:
            for v in mesh.vertices:
                x, y, z = v.co
                # Taper the underlayers towards their respective calves and belt.
                f = min(1, max(0, (0.42 - z) * 8)) + min(1, max(0, (z - 0.68) * 8))
                cx = (0.188 - 0.10 * z) * (1 if x > 0 else -1)
                v.co.x += f * 0.27 * (cx - x)
                v.co.y += f * 0.24 * (-0.007 - y)
        for poly in mesh.polygons:
            x, y, z = poly.center
            idx = 5
            if hood:
                idx = 1
            elif robe:
                idx = 0
                if z < 0.874 or 0.902 < z < 0.906:
                    idx = 3
                elif z < 0.902:
                    idx = 1
            elif "boots" in obj.name:
                idx = 4 if z > 0.033 else 5
            elif obj.name == "Human":
                idx = 7
            poly.material_index = idx
            poly.use_smooth = True
        mesh.update()
        mod = obj.modifiers.new("Skin", "ARMATURE")
        mod.object = rig
        clothes.append(obj)
    return clothes


class Fittings:
    """Small low-poly hard-surface fittings with explicit rigid joint weights."""

    def __init__(self, rig, mats):
        self.rig, self.mats = rig, mats
        self.parts = []

    def add(self, name, verts, faces, bone, slot, smooth=False, bevel=0.0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if bevel:
            bmesh.ops.bevel(
                bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True
            )
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(self.mats[slot])
        if smooth:
            for p in mesh.polygons:
                p.use_smooth = True
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = self.rig
        group = obj.vertex_groups.new(name=self.rig.data.bones["mixamorig:" + bone].name)
        group.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
        self.parts.append(obj)

    def stack(
        self,
        name,
        bone,
        slot,
        levels,
        n=12,
        smooth=False,
        rot=(0.0, 0.0, 0.0),
        origin=(0.0, 0.0, 0.0),
        bevel=0.0,
        phase=0.0,
    ):
        vs = []
        fs = []
        mat = Euler(rot).to_matrix()
        for i, (cx, cy, z, rx, ry) in enumerate(levels):
            for j in range(n):
                angle = (j + phase) * math.tau / n
                vs.append(
                    Vector(origin)
                    + mat @ Vector((cx + rx * math.sin(angle), cy - ry * math.cos(angle), z))
                )
                b = i * n
                k = (j + 1) % n
                if i:
                    fs.append((b - n + j, b - n + k, b + k, b + j))
        fs.append(tuple(reversed(range(n))))
        fs.append(tuple(range(len(vs) - n, len(vs))))
        self.add(name, vs, fs, bone, slot, smooth, bevel)

    def gem(self, name, bone, slot, loc, r, ry=0.0, rz=0.0, bevel=0.001):
        w, d, h = r
        self.stack(
            name,
            bone,
            slot,
            [(0, 0, -h, w * 0.07, d * 0.1), (0, 0, 0, w, d), (0, 0, h, w * 0.09, d * 0.1)],
            n=6,
            rot=(0.0, ry, rz),
            origin=loc,
            bevel=bevel,
        )

    def ball(self, name, bone, slot, loc, r, rot=(0, 0, 0), n=12):
        w, d, h = r
        rings = [
            (0, 0, h * math.sin(k * 0.38), w * math.cos(k * 0.38), d * math.cos(k * 0.38))
            for k in range(-4, 5)
        ]
        self.stack(name, bone, slot, rings, n=n, smooth=True, rot=rot, origin=loc)

    def strip(self, name, bone, slot, a, b, r):
        axis = Vector(b) - Vector(a)
        orient = axis.to_track_quat("Z", "Y").to_euler()
        self.stack(
            name,
            bone,
            slot,
            [(0, 0, 0, r, r), (0, 0, axis.length, r, r)],
            n=8,
            rot=orient,
            origin=a,
            smooth=True,
        )

    def insignia(self):
        # Deep cowl, luminous slit eyes, angular brass brow and a heraldic sun.
        self.ball("Visor", "Head", 7, (0, -0.083, 1.585), (0.088, 0.109, 0.127), n=20)
        self.stack(
            "Gorget",
            "Neck",
            6,
            [
                (0, -0.027, 1.426, 0.090, 0.108),
                (0, -0.034, 1.445, 0.107, 0.115),
                (0, -0.044, 1.47, 0.098, 0.107),
            ],
            n=16,
            bevel=0.003,
        )
        self.gem("Keystone", "Head", 3, (0, -0.205, 1.609), (0.014, 0.013, 0.075))
        self.gem("Sapphire", "Head", 2, (0, -0.221, 1.651), (0.006, 0.005, 0.011))
        for sign, side in ((1, "Left"), (-1, "Right")):
            self.ball(
                "Eye",
                "Head",
                2,
                (sign * 0.032, -0.185, 1.581),
                (0.022, 0.012, 0.0058),
                (0.0, -sign * 0.3, sign * 0.37),
                n=10,
            )
            self.strip("Brow", "Head", 3, (0, -0.205, 1.59), (sign * 0.076, -0.16, 1.625), 0.007)
            self.strip(
                "Cheek", "Head", 6, (sign * 0.012, -0.189, 1.508), (sign * 0.074, -0.153, 1.586), 0.005
            )
            self.gem(
                "Vane", "Head", 3, (sign * 0.083, -0.094, 1.67), (0.016, 0.029, 0.101), sign * 0.36
            )
            self.gem("Vane", "Head", 6, (sign * 0.098, -0.072, 1.65), (0.012, 0.018, 0.066), sign * 0.5)
            # Segmented spaulders with a bright lip and separate rivets.
            for i in range(2):
                origin = (sign * (0.186 + 0.058 * i), -0.011, 1.387 - 0.063 * i)
                r = 0.134 - 0.015 * i
                bone = side + ("Shoulder" if i == 0 else "Arm")
                rot = (0.01, sign * (0.20 + 0.17 * i), 0.0)
                self.stack(
                    "Mantle",
                    bone,
                    8 if i == 0 else 0,
                    [
                        (0, 0, -0.026, r * 0.86, r),
                        (0, 0, 0.014, r * 0.82, r * 0.96),
                        (0, 0, 0.072, r * 0.53, r * 0.58),
                        (0, 0, 0.082, r * 0.31, r * 0.34),
                    ],
                    n=14,
                    origin=origin,
                    rot=rot,
                    bevel=0.006,
                )
                self.stack(
                    "Lip",
                    bone,
                    3 if i == 0 else 6,
                    [(0, 0, -0.037, r * 0.88, r * 1.02), (0, 0, -0.019, r * 0.89, r * 1.03)],
                    n=14,
                    origin=origin,
                    rot=rot,
                    bevel=0.003,
                )
                self.ball(
                    "Rivet",
                    bone,
                    3,
                    (origin[0], origin[1] - r, origin[2] + 0.008),
                    (0.012, 0.007, 0.012),
                )
            self.gem(
                "Finial",
                side + "Shoulder",
                3,
                (sign * 0.19, -0.014, 1.475),
                (0.02, 0.026, 0.055),
                sign * 0.47,
            )
            self.strip(
                "Chain",
                "Spine2",
                3,
                (sign * 0.139, -0.117, 1.422),
                (sign * 0.034, -0.182, 1.341),
                0.007,
            )
            self.strip(
                "Chain", "Spine2", 6, (sign * 0.146, -0.113, 1.401), (sign * 0.03, -0.18, 1.308), 0.003
            )
            self.stack(
                "Cuff",
                side + "Leg",
                6,
                [
                    (sign * 0.165, -0.006, 0.292, 0.074, 0.08),
                    (sign * 0.164, -0.006, 0.309, 0.076, 0.083),
                ],
                n=14,
                bevel=0.002,
            )
            self.gem("Knee", side + "Leg", 8, (sign * 0.165, -0.084, 0.327), (0.035, 0.012, 0.064))
        self.stack(
            "Baldric",
            "Hips",
            4,
            [(0, -0.031, 0.916, 0.182, 0.139), (0, -0.034, 0.997, 0.176, 0.145)],
            n=24,
            bevel=0.004,
        )
        for h in (0.918, 0.989):
            self.stack(
                "Welt",
                "Hips",
                6,
                [(0, -0.034, h, 0.183, 0.146), (0, -0.034, h + 0.007, 0.183, 0.146)],
                n=24,
            )
        for bone, y, z, size in [("Spine2", -0.182, 1.338, 0.048), ("Hips", -0.186, 0.956, 0.039)]:
            self.ball("Clasp", bone, 3, (0, y, z), (size, 0.016, size), n=14)
            self.ball("Enamel", bone, 5, (0, y - 0.009, z), (0.79 * size, 0.016, 0.79 * size), n=14)
            self.gem("North", bone, 3, (0, y - 0.019, z), (0.45 * size, 0.012, size * 1.54))
            self.gem("Core", bone, 2, (0, y - 0.027, z), (0.25 * size, 0.011, size * 0.6))
        for i in range(3):
            z = 0.851 - i * 0.048
            self.gem("Tassel", "Hips", 3, (0, -0.179, z), (0.019 - i * 0.003, 0.01, 0.025))
        # A short, jewel-tipped beacon in the right hand gives scale to spell gestures.
        hand = "RightHand"
        pivot = Vector((-0.514, -0.268, 1.017))
        axis = Vector((-0.194, 0.014, 1.0)).normalized()
        tilt = axis.to_track_quat("Z", "Y").to_euler()

        def lathe(name, slot, levels, n=12):
            self.stack(
                name,
                hand,
                slot,
                [(0, 0, h, r, r) for h, r in levels],
                n,
                origin=pivot,
                rot=tilt,
                bevel=0.0013,
            )

        lathe("Beacon", 4, [(-0.164, 0.016), (-0.08, 0.019), (0.35, 0.016), (0.54, 0.023)])
        lathe("Heel", 3, [(-0.194, 0.004), (-0.163, 0.023), (-0.139, 0.019)])
        lathe("Handle", 5, [(-0.105, 0.022), (0.102, 0.022)])
        for h in (-0.112, 0.107, 0.375, 0.418):
            lathe("Band", 3, [(h - 0.01, 0.022), (h + 0.01, 0.022)])
        lathe("Cage", 3, [(0.465, 0.026), (0.549, 0.077), (0.574, 0.045)], 8)
        lathe("Crystal", 2, [(0.545, 0.009), (0.648, 0.052), (0.79, 0.004)], 6)
        for sign in (1, -1):
            base = pivot + axis * 0.55
            j = base + Vector((sign * 0.094, 0, 0.088))
            self.strip("Prong", hand, 3, base + Vector((sign * 0.056, 0, 0)), j, 0.014)
            self.gem(
                "Prong",
                hand,
                3,
                j + Vector((-sign * 0.006, 0, 0.046)),
                (0.022, 0.021, 0.107),
                -sign * 0.32,
            )
            self.ball("Knot", hand, 6, j, (0.02, 0.02, 0.02))
        self.ball("Grasp", hand, 7, pivot, (0.044, 0.039, 0.054), (0.0, -0.1, 0))
        for i in range(4):
            loc = pivot + axis * (0.026 - 0.017 * i) + Vector((-0.018, -0.018, 0.0))
            self.ball("Grip", hand, 5, loc, (0.029, 0.019, 0.011), (0.0, -0.14, -0.53), n=8)


def clean_generated_mesh(mesh):
    """Operates on the reproducible preset only. No cleanup is ever applied to a user's GLB."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0000075)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=0.000002)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    degenerate = [f for f in bm.faces if f.calc_area() < 1.1e-11]
    if degenerate:
        bmesh.ops.delete(bm, geom=degenerate, context="FACES_ONLY")
    loose = [e for e in bm.edges if not e.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="EDGES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(clean_customdata=False)
    mesh.update()
    mesh.calc_loop_triangles()
    if any(t.area < 1.0e-11 for t in mesh.loop_triangles):
        raise RuntimeError("Degenerate face in generated geometry")
    print("MAYAK cleaned", before, len(mesh.vertices), len(mesh.loop_triangles), flush=True)


def finish(rig, folder, palette_key):
    folder.mkdir(exist_ok=True, parents=True)
    glb = folder / "Warden.glb"
    blend = folder / "Warden.blend"
    if glb.exists() or blend.exists():
        raise FileExistsError("Choose a new output folder")
    mats = palette(palette_key)
    clothes = coat(rig, mats)
    pieces = Fittings(rig, mats)
    pieces.insignia()
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in clothes + pieces.parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = body = clothes[0]
    bpy.ops.object.join()
    clean_generated_mesh(body.data)
    bpy.ops.object.material_slot_remove_unused()
    for group in list(body.vertex_groups):
        if not rig.data.bones.get(group.name):
            body.vertex_groups.remove(group)
    for bone in rig.data.bones:
        bone.name = bone.name.replace("mixamorig:", "mixamorig")
    rig.name = "Warden"
    rig.data.name = "Warden / Mixamo 52"
    body.name = "Beacon Keeper"
    body.data.name = "Woven coat and fittings"
    for group in body.vertex_groups:
        group.name = group.name.replace("mixamorig:", "mixamorig")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    missing = [v.index for v in body.data.vertices if not any(g.weight > 0.00001 for g in v.groups)]
    if missing:
        raise ValueError(f"Unweighted vertices: {len(missing)}")
    # Drop unused datablocks and extension data before publication.
    body.animation_data_clear()
    rig.animation_data_clear()
    pose_matrix = body.matrix_world.copy()
    body.parent = None
    body.matrix_world = pose_matrix
    rig.select_set(True)
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(glb),
        export_format="GLB",
        export_apply=True,
        use_selection=True,
        export_texcoords=False,
        export_extras=False,
        export_skins=True,
        export_all_influences=False,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
        export_yup=True,
        export_copyright="Warden / MPFB and MakeHuman CC0 garments by Donitz and Rehman Polanski. Mayak original fittings.",
    )
    if not glb.is_file():
        raise RuntimeError("GLB exporter produced no file")
    print(
        "MAYAK",
        glb.name,
        len(rig.data.bones),
        len(body.data.vertices),
        len(body.data.polygons),
        flush=True,
    )
