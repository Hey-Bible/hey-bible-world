"""Builds the cast and the props in Blender from the shapes in geometry.py.

Every actor has update(frame), which sets its state directly; there are no Blender keyframes, so a
single frame renders the same alone as in the clip.
"""

import math
import random

import bpy
from mathutils import Vector

from . import geometry as g
from . import layout
from .timeline import bearing, flicker, lerp, turn

LINE = 0.011  # outline width in metres for people and animals


class Kit:
    """Puts meshes into the scene with the style's materials."""

    def __init__(self, scene, style, ground):
        self.scene, self.style, self.ground = scene, style, ground

    def link(self, obj, parent=None):
        self.scene.collection.objects.link(obj)
        obj.parent = parent
        return obj

    def empty(self, name, location=(0, 0, 0), parent=None):
        obj = self.link(bpy.data.objects.new(name, None), parent)
        obj.location = location
        return obj

    def mesh(self, name, mesh, material, parent=None, line=LINE, smooth=True, shadow=True, normals=None):
        data = bpy.data.meshes.new(name)
        data.from_pydata(mesh[0], [], mesh[1])
        data.polygons.foreach_set("use_smooth", [smooth] * len(data.polygons))
        data.materials.append(material)
        if normals:
            data.normals_split_custom_set_from_vertices(normals)
        obj = self.link(bpy.data.objects.new(name, data), parent)
        obj.visible_shadow = shadow
        if line:
            self.style.outline(obj, line)
        return obj

    def copy(self, source, name, parent=None):
        return self.link(bpy.data.objects.new(name, source.data), parent)

    def blend(self, obj, mesh):
        """Adds a second shape for the same topology. Returns a function that blends to it."""
        obj.shape_key_add(name="rest")
        key = obj.shape_key_add(name="other")
        key.data.foreach_set("co", [c for p in mesh[0] for c in p])

        def set_level(level):
            key.value = level

        return set_level


# People. A figure is about 1.65 m tall, faces +y and stands on z = 0.

HEAD = (0, 0, 0)
HEAD_R = (0.15, 0.148, 0.172)

LOOKS = {
    "shepherd-elder": {
        "robe": "sage", "fold": "sage-deep", "under": "cream", "sash": "terracotta", "cloth": "cream", "band": "brown",
        "hair": "grey-hair", "beard": 1.55, "height": 1.0,
    },
    "shepherd-adult": {
        "robe": "terracotta", "fold": "terracotta-deep", "under": "cream", "sash": "wheat", "cloth": "wheat", "band": "brown",
        "hair": "hair", "beard": 1.15, "height": 1.04,
    },
    "shepherd-youth": {
        "robe": "wheat", "fold": "wheat-deep", "under": "cream", "sash": "brown", "cloth": None, "band": None,
        "hair": "hair", "beard": None, "height": 0.9,
    },
}

# Elbow position, hand position and hand angle for each arm, at rest and when the light comes. The
# angle tips the fingers forward from straight up, in degrees; a second one tips them to the +x side. "east" is the +x side, which is the
# figure's right hand.
FIST = None
POSES = {
    "leaning-on-staff": {
        "east": [((0.30, 0.10, 0.98), (0.37, 0.30, 1.06), FIST), ((0.30, 0.10, 0.98), (0.37, 0.30, 1.06), FIST)],
        "west": [((-0.29, 0.02, 0.92), (-0.27, 0.13, 0.74), 190), ((-0.30, 0.16, 0.98), (-0.2, 0.36, 1.2), 10)],
        "staff": True,
    },
    "standing": {
        "east": [((0.28, 0.10, 0.94), (0.16, 0.33, 0.98), 80), ((0.30, 0.12, 0.96), (0.2, 0.34, 1.12), 15)],
        "west": [((-0.28, 0.10, 0.94), (-0.16, 0.33, 0.98), 80), ((-0.33, 0.16, 1.30), (-0.13, 0.27, 1.53), 20, 62)],
    },
    "seated": {
        "east": [((0.28, 0.14, 0.45), (0.15, 0.40, 0.46), 80), ((0.33, -0.02, 0.40), (0.38, -0.06, 0.12), 170)],
        "west": [((-0.28, 0.14, 0.45), (-0.15, 0.40, 0.46), 80), ((-0.32, 0.18, 0.64), (-0.22, 0.31, 0.95), 20)],
        "seated": True,
    },
}


class Figure:
    def __init__(self, kit, member, light_at):
        look, pose = LOOKS[member["look"]], POSES[member["pose"]]
        s = kit.style.surface
        x, y = member["at"]
        self.member, self.light_at = member, light_at
        self.phase = random.Random(member["id"]).uniform(0, 6)
        self.seated = pose.get("seated", False)
        self.root = kit.empty(member["id"], (x, y, kit.ground(x, y) - 0.015))
        self.root.scale = (look["height"],) * 3
        self.body = kit.empty(member["id"] + "-body", parent=self.root)
        drop = -0.49 if self.seated else 0.0
        name = member["id"]

        if self.seated:
            robe = [(0.30, 0.0), (0.335, 0.05), (0.33, 0.16), (0.27, 0.32), (0.215, 0.46), (0.2, 0.60), (0.165, 0.71), (0.075, 0.775)]
            kit.mesh(name + "-robe", g.lathe(robe, 48, 0.9, 7, 0.05), s(look["robe"]), self.body)
            knees = [(-0.27, 0.10, 0.12, 0.13), (-0.2, 0.33, 0.2, 0.125), (0, 0.39, 0.2, 0.12), (0.2, 0.33, 0.2, 0.125), (0.27, 0.10, 0.12, 0.13)]
            kit.mesh(name + "-knees", g.tube(knees, 18), s(look["robe"]), self.body)
            for k, (deg, top, foot) in enumerate(((60, 0.62, 0.42), (88, 0.6, 0.36), (118, 0.63, 0.44), (200, 0.5, 0.12), (232, 0.56, 0.08), (268, 0.52, 0.12), (305, 0.56, 0.08), (340, 0.5, 0.12))):
                path = [(*g.lathe_point(robe, math.radians(deg), top + (foot - top) * i / 4, 0.9, 7, 0.05, 0.001), 0.006 * math.sin(math.pi * (0.12 + 0.2 * i))) for i in range(5)]
                kit.mesh(f"{name}-fold{k}", g.tube(path, 6, 4), s(look["fold"]), self.body, line=0, shadow=False)
            for side in (-1, 1):
                kit.mesh(f"{name}-foot{side}", g.ellipsoid((side * 0.1, 0.5, 0.06), (0.11, 0.055, 0.045), 16, 10), s("skin"), self.body, line=0.008)
        else:
            under = [(0.255, 0.05), (0.262, 0.07), (0.235, 0.3)]
            kit.mesh(name + "-under", g.lathe(under, 72, 0.82, 9, 0.085), s(look["under"]), self.body)
            robe = [(0.285, 0.16), (0.29, 0.18), (0.25, 0.5), (0.205, 0.86), (0.215, 0.98), (0.21, 1.1), (0.17, 1.2), (0.075, 1.265)]
            kit.mesh(name + "-robe", g.lathe(robe, 72, 0.82, 9, 0.085), s(look["robe"]), self.body)
            # Drawn folds, falling from the sash to different heights.
            for k, (deg, top, foot) in enumerate(((52, 0.74, 0.3), (72, 0.8, 0.44), (99, 0.7, 0.22), (121, 0.79, 0.36), (142, 0.66, 0.26))):
                path = []
                for step in range(6):
                    z = top + (foot - top) * step / 5
                    path.append((*g.lathe_point(robe, math.radians(deg + 3 * step / 5), z, 0.82, 9, 0.085, 0.001), 0.0065 * math.sin(math.pi * (0.12 + 0.8 * step / 5))))
                kit.mesh(f"{name}-fold{k}", g.tube(path, 6, 4), s(look["fold"]), self.body, line=0, shadow=False)
            for side in (-1, 1):
                foot = g.ellipsoid((side * 0.1, 0.17, 0.045), (0.062, 0.125, 0.045), 16, 10)
                kit.mesh(f"{name}-foot{side}", foot, s("skin"), self.body)
                strap = g.tube([(side * 0.1 - 0.062, 0.17, 0.03, 0.013), (side * 0.1, 0.18, 0.1, 0.013), (side * 0.1 + 0.062, 0.17, 0.03, 0.013)], 8)
                kit.mesh(f"{name}-strap{side}", strap, s("brown"), self.body, line=0)
        waist = 0.86 + drop
        wide = 0.232 if self.seated else 0.214
        kit.mesh(name + "-sash", g.lathe([(wide, waist - 0.035), (wide + 0.012, waist), (wide, waist + 0.035)], 48, 0.85), s(look["sash"]), self.body, line=0.008)
        if not self.seated:
            for k, x0 in enumerate((0.05, 0.09)):
                end = g.tube([(x0, 0.175, waist, 0.02), (x0 + 0.01, 0.205, waist - 0.12, 0.022), (x0 + 0.015, 0.215, waist - 0.2 - 0.04 * k, 0.026)], 8)
                kit.mesh(f"{name}-sash-end{k}", end, s(look["sash"]), self.body, line=0.007)

        # The neckline: a V of the under-tunic.
        chest = 1.2 + drop
        collar = [(-0.062, 0.128, chest + 0.03, 0.013), (-0.03, 0.158, chest - 0.045, 0.013), (0.0, 0.17, chest - 0.09, 0.012), (0.03, 0.158, chest - 0.045, 0.013), (0.062, 0.128, chest + 0.03, 0.013)]
        kit.mesh(name + "-collar", g.tube(collar, 8), s(look["fold"]), self.body, line=0)

        self.blends = []
        self.hands = []
        for side, sign in (("east", 1), ("west", -1)):
            shoulder = (sign * 0.135, 0.0, 1.135 + drop)
            shapes, arms = [], []
            for elbow, hand, *_ in pose[side]:
                wrist = lerp(elbow, hand, 0.86)
                shapes.append(g.tube([(*shoulder, 0.088), (*lerp(shoulder, elbow, 0.55), 0.078), (*elbow, 0.066), (*lerp(elbow, hand, 0.68), 0.098)], 20))
                arms.append(g.tube([(*lerp(elbow, hand, 0.3), 0.04), (*lerp(elbow, hand, 0.66), 0.036), (*wrist, 0.031), (*lerp(elbow, hand, 0.98), 0.03)], 14))
            sleeve = kit.mesh(f"{name}-sleeve-{side}", shapes[0], s(look["robe"]), self.body)
            self.blends.append(kit.blend(sleeve, shapes[1]))
            arm = kit.mesh(f"{name}-arm-{side}", arms[0], s("skin"), self.body, line=0.008)
            self.blends.append(kit.blend(arm, arms[1]))
            angles = [(-(tips[0] or 0), tips[1] if len(tips) > 1 else 0, 0) for _, _, *tips in pose[side]]
            shape = g.fist() if pose[side][0][2] is FIST else g.hand(sign)
            hand = kit.mesh(f"{name}-hand-{side}", shape, s("skin"), self.body, line=0.006)
            self.hands.append((hand, pose[side][0][1], pose[side][1][1], angles))
        if pose.get("staff"):
            staff = [(0.41, 0.33, -0.02, 0.017), (0.385, 0.33, 0.7, 0.018), (0.375, 0.335, 1.5, 0.019), (0.375, 0.36, 1.72, 0.019),
                     (0.375, 0.46, 1.8, 0.018), (0.375, 0.54, 1.71, 0.017), (0.375, 0.52, 1.62, 0.015)]
            kit.mesh(name + "-staff", g.tube(staff, 10), s("brown"), self.body, line=0.008)

        self.neck = kit.empty(name + "-neck", (0, 0.015, 1.4 + drop), self.body)
        self._head(kit, name, look)

    def _head(self, kit, name, look):
        s, neck = kit.style.surface, self.neck
        kit.mesh(name + "-head", g.ellipsoid(HEAD, HEAD_R, 32, 20), s("skin"), neck)
        kit.mesh(name + "-throat", g.lathe([(0.07, -0.24), (0.065, -0.1)], 16), s("skin"), neck, line=0)
        kit.mesh(name + "-nose", g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, 0, -0.02), (0.024, 0.032, 0.025), 16, 10), s("skin"), neck, line=0)
        under_nose = [(-0.021, -0.03), (-0.008, -0.045), (0.01, -0.045), (0.022, -0.031)]
        path = [(px, g.on_ellipsoid(HEAD, HEAD_R, px, pz)[1] + 0.019, pz, 0.0045) for px, pz in under_nose]
        kit.mesh(name + "-nostrils", g.tube(path, 6, 4), s("skin-deep"), neck, line=0)

        def stroke(points, radius):
            path = [(*g.on_ellipsoid(HEAD, HEAD_R, px, pz, 0.002), radius) for px, pz in points]
            return g.tube(path, 8, 4)

        self.calm, self.awed = [], []
        for side in (-1, 1):
            ex = side * 0.06
            kit.mesh(f"{name}-cheek{side}", self._cheek(side), s("blush"), neck, line=0)
            closed = stroke([(ex - 0.028, 0.008), (ex - 0.014, 0.027), (ex + 0.014, 0.027), (ex + 0.028, 0.008)], 0.0068)
            self.calm.append(kit.mesh(f"{name}-closed{side}", closed, s("ink"), neck, line=0))
            spot = g.on_ellipsoid(HEAD, HEAD_R, ex, 0.018, -0.003)
            self.awed.append(kit.mesh(f"{name}-open{side}", g.ellipsoid(spot, (0.0165, 0.011, 0.0235), 14, 10), s("ink"), neck, line=0))
            glint = g.on_ellipsoid(HEAD, HEAD_R, ex + 0.004, 0.026, 0.0045)
            self.awed.append(kit.mesh(f"{name}-glint{side}", g.ellipsoid(glint, (0.005, 0.0038, 0.006), 8, 6), kit.style.emissive("white"), neck, line=0))
            brow = [(ex - 0.03, 0.062 + side * 0.003), (ex, 0.074), (ex + 0.03, 0.062 - side * 0.003)]
            obj = kit.mesh(f"{name}-brow{side}", stroke(brow, 0.0105), s(look["hair"]), neck, line=0)
            self.awed.append(None)
            setattr(self, f"brow{side}", obj)
        smile = stroke([(-0.036, -0.07), (-0.015, -0.087), (0.015, -0.087), (0.036, -0.07)], 0.0062)
        self.calm.append(kit.mesh(name + "-smile", smile, s("ink"), neck, line=0))
        mouth = g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, 0, -0.078, -0.002), (0.015, 0.01, 0.019), 12, 8)
        self.awed.append(kit.mesh(name + "-gasp", mouth, s("ink"), neck, line=0))
        self.awed = [o for o in self.awed if o]

        if look["beard"]:
            r = tuple(k * 1.09 for k in HEAD_R)
            shape = g.beard(HEAD, r, side_top=0.18, front_top=-0.60, length=look["beard"])
            kit.mesh(name + "-beard", shape, s(look["hair"]), neck, line=0.008)
            for side in (-1, 1):
                half = stroke([(side * 0.004, -0.047), (side * 0.035, -0.054), (side * 0.066, -0.076)], 0.013)
                kit.mesh(f"{name}-moustache{side}", half, s(look["hair"]), neck, line=0)
        if look["cloth"]:
            k = 1.13
            rx, ry = HEAD_R[0] * k, HEAD_R[1] * k
            rows = []
            for phi, opening in ((88, 0), (70, 0), (52, 0), (38, 0), (29, 30), (22, 44)):
                a = math.radians(phi)
                rows.append((rx * math.cos(a), ry * math.cos(a), 0, 0.172 * 1.16 * math.sin(a), opening))
            rows += [(rx, ry, -0.004, 0.0, 50), (rx * 1.0, ry * 1.02, -0.01, -0.1, 52), (rx * 1.12, ry * 1.1, -0.02, -0.19, 56), (rx * 1.42, ry * 1.28, -0.035, -0.28, 66)]
            cloth = kit.mesh(name + "-cloth", g.arc_sheet(rows, 36), s(look["cloth"]), neck, line=0)
            thick = cloth.modifiers.new("cloth", "SOLIDIFY")
            thick.thickness, thick.offset = 0.014, 1
            kit.style.outline(cloth, 0.009)
            ring = g.lathe([(0.158, 0.068), (0.168, 0.082), (0.158, 0.096)], 40, HEAD_R[1] / HEAD_R[0])
            band = kit.mesh(name + "-band", ring, s(look["band"]), neck, line=0.006)
            band.rotation_euler = (math.radians(6), 0, 0)
        else:
            hair = g.puff((0, -0.04, 0.074), (0.166, 0.15, 0.134), 34, 0.22, 5, 72, 44)
            kit.mesh(name + "-hair", hair, s(look["hair"]), neck, line=0.009)
            for side in (-1, 1):
                kit.mesh(f"{name}-ear{side}", g.ellipsoid((side * 0.152, 0.01, -0.01), (0.022, 0.03, 0.038), 12, 8), s("skin"), neck, line=0.006)

    @staticmethod
    def _cheek(side):
        return g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, side * 0.094, -0.03, -0.004), (0.03, 0.012, 0.024), 18, 10)

    def update(self, f):
        facing = turn(self.member["facing_deg"], bearing(self.member["at"], self.light_at), f.awe * (0.6 if self.seated else 0.92))
        self.root.rotation_euler = (0, 0, -math.radians(facing))
        breath = math.sin(f.time * 1.7 + self.phase)
        self.body.rotation_euler = (math.radians(9 * f.awe), 0, 0)  # leans away from the light
        self.body.scale = (1, 1, 1 + 0.004 * breath)
        rest = turn(0, bearing(self.member["at"], self.light_at) - facing, f.awe)
        calm = 1 - f.awe
        self.neck.rotation_euler = (
            math.radians(-9 * calm + 4 * f.awe + 1.2 * breath), 0, -math.radians(rest + 7 * calm * math.sin(f.time * 0.6 + self.phase)),
        )
        for blend in self.blends:
            blend(f.awe)
        for hand, start, end, angles in self.hands:
            hand.location = lerp(start, end, f.awe)
            hand.rotation_euler = [math.radians(a) for a in lerp(*angles, f.awe)]
        startled = f.awe > 0.35
        for obj in self.calm:
            obj.hide_render = startled
        for obj in self.awed:
            obj.hide_render = not startled
        for side in (-1, 1):
            getattr(self, f"brow{side}").location = (0, 0, 0.012 * f.awe)


class Flock:
    """Sheep, sharing one fleece and one head mesh."""

    def __init__(self, kit, prop, light_at):
        self.sheep = []
        self.light_at = light_at
        s = kit.style.surface
        fleece = head = None
        for i, p in enumerate(prop["placements"]):
            name, pose, (x, y) = f"{prop['id']}-{i}", p.get("pose", "standing"), p["at"]
            lying = pose == "lying"
            root = kit.empty(name, (x, y, kit.ground(x, y) - (0.035 if lying else 0.02)))
            root.scale = (p.get("scale", 1.0),) * 3
            root.rotation_euler = (0, 0, -math.radians(p.get("facing_deg", 0)))
            height = 0.2 if lying else 0.5
            if fleece is None:
                wool = g.puff((0, 0, 0), (0.295, 0.41, 0.28), 52, 0.22, 3, 110, 72)
                fleece = kit.mesh(name + "-fleece", wool, s("wool"), root, normals=g.soft_normals(wool, (0, 0, 0), (0.295, 0.41, 0.28), 0.38))
                body = fleece
            else:
                body = kit.copy(fleece, name + "-fleece", root)
                kit.style.outline_copy(fleece, body)
            body.location = (0, 0, height)
            body.rotation_euler = (0, 0, 0.0 if i % 2 else math.pi)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    if lying:
                        if sy < 0:
                            continue
                        leg = g.tube([(sx * 0.13, 0.25, 0.07, 0.05), (sx * 0.14, 0.42, 0.055, 0.045), (sx * 0.14, 0.5, 0.05, 0.04)], 12)
                        kit.mesh(f"{name}-leg{sx}", leg, s("face-wool"), root, line=0.009)
                    else:
                        kit.mesh(f"{name}-leg{sx}{sy}", g.tube([(sx * 0.14, sy * 0.21, 0.34, 0.05), (sx * 0.14, sy * 0.21, 0.04, 0.042)], 12), s("face-wool"), root, line=0.009)
                        kit.mesh(f"{name}-hoof{sx}{sy}", g.tube([(sx * 0.14, sy * 0.21, 0.065, 0.046), (sx * 0.14, sy * 0.21, 0.0, 0.05)], 12), s("brown"), root, line=0.006)
            tail = kit.mesh(name + "-tail", g.ellipsoid((0, -0.43, height - 0.03), (0.06, 0.08, 0.1), 14, 10), s("wool"), root)
            neck = kit.empty(name + "-neck", (0, 0.36, height + 0.13), root)
            self._head(kit, name, neck)
            self.sheep.append((p, neck, i * 1.9, pose, tail))

    @staticmethod
    def _head(kit, name, neck):
        s = kit.style.surface
        centre, r = (0, 0.12, 0.05), (0.112, 0.155, 0.125)
        kit.mesh(name + "-face", g.ellipsoid(centre, r, 24, 16), s("face-wool"), neck)
        kit.mesh(name + "-cap", g.puff((0, 0.02, 0.135), (0.142, 0.13, 0.09), 20, 0.26, 8, 60, 36), s("wool"), neck, line=0.009)
        for side in (-1, 1):
            ear = kit.mesh(f"{name}-ear{side}", g.ellipsoid((side * 0.075, 0, 0), (0.085, 0.028, 0.04), 14, 8), s("face-wool"), neck, line=0.008)
            ear.location = (side * 0.085, 0.04, 0.075)
            ear.rotation_euler = (0, math.radians(side * 24), 0)

            def spot(px, pz, lift=0.0, sign=side):
                return g.on_ellipsoid(centre, r, sign * px, pz, lift)

            lid = [(*spot(px, pz, 0.001), 0.006) for px, pz in ((0.042, 0.062), (0.053, 0.075), (0.068, 0.075), (0.08, 0.06))]
            kit.mesh(f"{name}-eye{side}", g.tube(lid, 8, 4), s("ink"), neck, line=0)
            kit.mesh(f"{name}-cheek{side}", g.ellipsoid(spot(0.07, 0.025, -0.006), (0.024, 0.012, 0.019), 14, 8), s("blush"), neck, line=0)
        kit.mesh(name + "-nose", g.ellipsoid(g.on_ellipsoid(centre, r, 0, 0.035), (0.022, 0.014, 0.014), 12, 8), s("hair"), neck, line=0)
        mouth = [(*g.on_ellipsoid(centre, r, px, pz, 0.001), 0.0045) for px, pz in ((-0.022, 0.0), (-0.008, -0.009), (0.008, -0.009), (0.022, 0.0))]
        kit.mesh(name + "-mouth", g.tube(mouth, 8, 4), s("ink"), neck, line=0)

    def update(self, f):
        for p, neck, phase, pose, _ in self.sheep:
            sway = math.sin(f.time * 1.1 + phase)
            down = {"grazing": -62 + 5 * sway, "lying": -8 + 2 * sway, "standing": -6 + 3 * sway}[pose]
            to_light = turn(0, bearing(p["at"], self.light_at) - p.get("facing_deg", 0), 1)
            look = max(-55, min(55, to_light))
            neck.rotation_euler = (math.radians(lerp(down, 5 + sway, f.awe)), 0, -math.radians(lerp(6 * sway, look, f.awe)))


def face_camera(obj, at, camera):
    """Turns a flat shape about the vertical axis so that its front (-y) faces the camera."""
    dx, dy = camera.location.x - at[0], camera.location.y - at[1]
    obj.rotation_euler = (0, 0, math.atan2(dy, dx) + math.pi / 2)


class Campfire:
    def __init__(self, kit, prop, camera):
        self.camera = camera
        self.parts = []
        for i, p in enumerate(prop["placements"]):
            x, y = p["at"]
            root = kit.empty(f"{prop['id']}-{i}", (x, y, kit.ground(x, y)))
            s = kit.style.surface
            for k in range(8):
                a = math.tau * k / 8
                stone = kit.mesh(f"{prop['id']}-stone{k}", g.rock(20 + k), s("stone"), root, line=0.02)
                stone.location = (0.33 * math.cos(a), 0.33 * math.sin(a), -0.02)
                stone.scale = (0.24, 0.24, 0.3)
            for k in range(3):
                a = math.pi * k / 3 + 0.3
                c, d = 0.24 * math.cos(a), 0.24 * math.sin(a)
                kit.mesh(f"{prop['id']}-log{k}", g.tube([(-c, -d, 0.05, 0.04), (c, d, 0.11 + 0.03 * k, 0.036)], 10), s("brown"), root, line=0.008)
            # Flat flames that turn to the camera, the inner ones in front.
            facing = kit.empty(f"{prop['id']}-flames", (0, 0, 0.08), root)
            flames = []
            for depth, (role, w, h, sway) in enumerate((("flame", 0.34, 0.5, 0.16), ("wheat", 0.23, 0.34, -0.14), ("flame-core", 0.13, 0.2, 0.1))):
                flame = kit.mesh(f"{prop['id']}-{role}", g.flame(w, h, sway), kit.style.emissive(role), facing, line=0, shadow=False)
                flame.location = (0, -0.02 * depth, 0)
                flames.append(flame)
            lamp = bpy.data.lights.new(f"{prop['id']}-light", "POINT")
            lamp.shadow_soft_size = 0.02
            light = kit.link(bpy.data.objects.new(f"{prop['id']}-light", lamp), root)
            light.location = (0, -0.05, 0.75)
            self.parts.append((facing, root.location, flames, lamp))

    def update(self, f):
        for facing, at, flames, lamp in self.parts:
            face_camera(facing, at, self.camera)
            lamp.energy = 34 * flicker(f.time) * (1 - 0.6 * f.glory)
            for k, flame in enumerate(flames):
                beat = flicker(f.time + k * 1.7)
                flame.scale = (2 - beat, 1, beat)
                flame.rotation_euler = (0, 0.07 * math.sin(f.time * 5 + k), 0)


class Still:
    """Trees, rocks and grass, which do not move."""

    def update(self, f):
        pass


class Trees(Still):
    def __init__(self, kit, prop):
        s = kit.style.surface
        for i, p in enumerate(prop["placements"]):
            (x, y), rng = p["at"], random.Random(i + 5)
            root = kit.empty(f"{prop['id']}-{i}", (x, y, kit.ground(x, y) - 0.05))
            root.scale = (p.get("scale", 1.0),) * 3
            root.rotation_euler = (0, 0, -math.radians(p.get("facing_deg", 0)))
            # An olive: a thick, twisted trunk that forks low, and small two-toned leaves.
            wood = [
                [(0, 0, -0.1, 0.4), (0.07, 0, 0.3, 0.27), (-0.07, 0.04, 0.75, 0.22), (0.04, 0, 1.15, 0.19)],
                [(-0.14, 0.05, -0.1, 0.24), (-0.1, 0.07, 0.4, 0.17), (0.08, 0.02, 0.85, 0.15), (0.02, 0, 1.2, 0.12)],
                [(0, 0, 1.0, 0.17), (-0.4, 0.05, 1.5, 0.12), (-0.62, 0, 1.95, 0.08), (-0.95, 0.05, 2.4, 0.035)],
                [(0.03, 0, 1.05, 0.16), (0.42, -0.1, 1.55, 0.11), (0.6, 0, 2.0, 0.08), (0.95, 0.05, 2.5, 0.035)],
                [(-0.03, 0, 1.4, 0.09), (0.08, 0.1, 2.0, 0.07), (0.0, 0.1, 2.8, 0.03)],
            ]
            kit.mesh(f"{prop['id']}-{i}-trunk", g.merge(*(g.tube(t, 14) for t in wood)), s("brown"), root, line=0.02)
            crowns = []
            for cx, cy, cz, r in ((-1.0, 0.1, 2.35, 0.68), (1.0, 0, 2.45, 0.7), (-0.35, 0.2, 2.95, 0.72), (0.5, 0.15, 3.0, 0.68), (0.05, -0.4, 2.45, 0.6)):
                crowns.append((cx + rng.uniform(-0.1, 0.1), cy, cz + rng.uniform(-0.1, 0.1), r * rng.uniform(0.92, 1.08)))
            for k, (cx, cy, cz, r) in enumerate(crowns):
                kit.mesh(f"{prop['id']}-{i}-crown{k}", g.puff((cx, cy, cz), (r * 0.9, r * 0.9, r * 0.72), 30, 0.18, i * 7 + k, 48, 30), s("olive"), root, line=0)
            for k, (role, count) in enumerate((("sage", 230), ("leaf", 200), ("olive", 80))):
                leaves, normals = g.foliage(crowns, count, 0.25, i * 11 + k)
                kit.mesh(f"{prop['id']}-{i}-leaves-{role}", leaves, s(role), root, line=0, shadow=k == 0, normals=normals)


class Rocks(Still):
    def __init__(self, kit, prop):
        for i, p in enumerate(prop["placements"]):
            x, y = p["at"]
            obj = kit.mesh(f"{prop['id']}-{i}", g.rock(i + 1), kit.style.surface("stone"), line=0.014)
            obj.location = (x, y, kit.ground(x, y) - 0.04)
            obj.scale = (p.get("scale", 1.0),) * 3
            obj.rotation_euler = (0, 0, -math.radians(p.get("facing_deg", 0)))


class Grass(Still):
    """Tufts in clumps, joined into one mesh per colour, and lit like the ground they grow from."""

    ROLES = (("meadow", 0.46), ("grass", 0.3), ("meadow-deep", 0.17), ("wheat", 0.07))

    def __init__(self, kit, keep_clear):
        rng = random.Random(11)
        tufts = [g.grass_tuft(k) for k in range(9)]
        spots = [(x, y, 1.0) for x, y in layout.scatter(4200, 27, keep_clear, 11)]
        for x, y in layout.scatter(330, 24, keep_clear, 12):  # clumps, taller in the middle
            for _ in range(7):
                a, r = rng.uniform(0, math.tau), 0.42 * math.sqrt(rng.random())
                spots.append((x + r * math.cos(a), y + r * math.sin(a), 1.75 - 1.6 * r))
        parts = {role: [] for role, _ in self.ROLES}
        for x, y, size in spots:
            if any(math.hypot(x - cx, y - cy) < c * 0.8 for cx, cy, c in keep_clear):
                continue
            role = rng.choices([r for r, _ in self.ROLES], [w for _, w in self.ROLES])[0]
            k = size * rng.uniform(0.6, 1.1)
            parts[role].append(g.moved(rng.choice(tufts), (x, y, kit.ground(x, y)), (k, k, k)))
        for role, tufted in parts.items():
            mesh = g.merge(*tufted)
            kit.mesh(f"grass-{role}", mesh, kit.style.surface(role), line=0, shadow=False, normals=[(0, 0, 1)] * len(mesh[0]))


class Village(Still):
    """Flat-roofed houses at their true place on the terrain. `scale` is declared in the spec."""

    def __init__(self, kit, prop, offset):
        cx, cy = kit.ground.to_stage(offset["east_m"], offset["north_m"])
        k = prop["scale"]
        root = kit.empty(prop["id"], (cx, cy, 0))
        # Lay the village out across the line of sight, so that the houses do not hide each other.
        across = math.atan2(cy, cx) - math.pi / 2
        c, s = math.cos(across), math.sin(across)
        rng = random.Random(4)
        for i, (hx, hy, w, d, h, turned) in enumerate(layout.village(prop["houses"], 2)):
            x, y = (hx * c - hy * s) * k, (hx * s + hy * c) * k
            foot = kit.ground(cx + x, cy + y) - 3 * k
            house = kit.mesh(f"{prop['id']}-{i}", g.box((w * k, d * k, (h + 3) * k)), kit.style.surface("house"), root, line=0.35 * k, smooth=False)
            house.location, house.rotation_euler = (x, y, foot), (0, 0, across + math.radians(turned))
            rim = kit.mesh(f"{prop['id']}-{i}-rim", g.box(((w + 0.5) * k, (d + 0.5) * k, 0.5 * k)), kit.style.surface("stone"), root, line=0, smooth=False)
            rim.location, rim.rotation_euler = (x, y, foot + (h + 3) * k), house.rotation_euler
            if rng.random() < 0.85:
                window = kit.mesh(f"{prop['id']}-{i}-window", g.box((0.9 * k, 0.2 * k, 1.2 * k)), kit.style.emissive("flame-core"), house, line=0, smooth=False, shadow=False)
                window.location = (rng.uniform(-0.2, 0.2) * w * k, -d / 2 * k - 0.1 * k, 3 * k + (h - 2.1) * k)


class Stars(Still):
    def __init__(self, kit, camera):
        self.camera = camera
        self.group = kit.empty("stars")
        shapes = [g.sparkle(1.0, 0.36), g.disc(0.5, 12)]
        parts = []
        for x, y, z, size, turn_by in layout.star_field(800, 9):
            # Build each star facing the centre of the dome.
            shape = shapes[0] if size >= 1 else shapes[1]
            out = (x, y, z)
            right = (-y / math.hypot(x, y), x / math.hypot(x, y), 0)
            up = (right[1] * z - 0 * y, 0 * x - right[0] * z, right[0] * y - right[1] * x)
            far, r = 9000, size * 34
            verts = [tuple(out[k] * far + (vx * right[k] - vz * up[k]) * r for k in range(3)) for vx, _, vz in shape[0]]
            parts.append((verts, shape[1]))
        kit.mesh("star-field", g.merge(*parts), kit.style.emissive("cream"), self.group, line=0, shadow=False)

    def update(self, f):
        self.group.location = self.camera.location


class Clouds(Still):
    """Flat storybook clouds, far off, at fixed directions around the viewpoint."""

    # Degrees right of forward, degrees up, width in degrees, colour.
    PLACES = (
        (-13.5, 6.4, 11, "cloud"), (-9.5, 5.9, 6, "cloud-rose"), (17, 7.2, 10, "cloud"), (20.5, 6.8, 5.5, "cloud-rose"),
        (-1, 17.5, 11, "cloud"), (-66, 9.0, 13, "cloud"), (-61, 8.4, 7, "cloud-rose"), (-27, 14.0, 13, "cloud"), (-23, 13.2, 7, "cloud-rose"),
        (31, 15.5, 12, "cloud"), (62, 10, 16, "cloud"),
    )

    def __init__(self, kit, camera):
        self.camera = camera
        self.group = kit.empty("clouds")
        for i, (azimuth, up, wide, role) in enumerate(self.PLACES):
            far = 8600 - 60 * i
            a, e = math.radians(azimuth), math.radians(up)
            obj = kit.mesh(f"cloud-{i}", g.cloud(i + 2, far * math.radians(wide), 5 + i % 3), kit.style.emissive(role), self.group, line=0, shadow=False)
            obj.location = (far * math.cos(e) * math.sin(a), far * math.cos(e) * math.cos(a), far * math.sin(e))
            obj.rotation_euler = (0, 0, -a)

    def update(self, f):
        self.group.location = self.camera.location


class Light:
    """The angel, the glory of the Lord and the heavenly host: light, and never a figure."""

    def __init__(self, kit, cast, camera):
        self.camera = camera
        self.id = cast["id"]
        x, y = cast["at"]
        self.at = (x, y, kit.ground(x, y))
        self.facing = kit.empty(cast["id"], self.at)
        style = kit.style
        self.layers = []

        def layer(name, mesh, role, opacity, z=0.0, depth=0.0, additive=False, soft=False):
            glow = style.glow(role, opacity, additive, soft)
            obj = kit.mesh(f"{cast['id']}-{name}", mesh, glow.material, self.facing, line=0, shadow=False)
            obj.location = (0, depth, z)
            self.layers.append((name, glow, obj))
            return obj

        # A tall light standing on the ground, brightest at its heart, with rays all round it.
        middle = 1.75
        self.middle = middle
        # The wide glow hangs just in front of the camera, like bloom in a lens, so that it has no
        # edge where it would meet the ground.
        self.soft = style.glow("light-edge", 0.45, additive=True, soft=True)
        self.halo = kit.mesh(f"{cast['id']}-halo", g.disc(1.0), self.soft.material, line=0, shadow=False)
        # Behind it a soft glow, so that the rays grow out of brightness.
        layer("disc-outer", g.disc(1.0), "light", 0.95, middle, 0.42, additive=True, soft=True)
        for name, count, inner, outer, width, opacity, spin in (("rays", 20, 0.5, 3.0, 0.15, 0.42, 0.0), ("rays-fine", 20, 0.5, 2.3, 0.06, 0.55, math.pi / 20)):
            layer(name, g.rays(count, inner, outer, width, 0.68, start=math.pi / 2 + spin), "light", opacity, middle, 0.4)
        for k, (role, wide, high, pinch, opacity) in enumerate((("light", 3.0, 4.3, 0.62, 0.5), ("light", 2.0, 3.6, 0.7, 0.8), ("light-core", 1.2, 3.0, 0.78, 1.0))):
            layer(f"star-{k}", g.star_light(wide, high, middle, pinch), role, opacity, 0.0, 0.36 - 0.02 * k)

        pool = style.glow("light", 1.1, additive=True, soft=True)
        puddle = kit.mesh(f"{cast['id']}-pool", g.disc(1.0), pool.material, self.facing, line=0, shadow=False)
        puddle.location, puddle.rotation_euler = (0, 0.3, 0.16), (math.radians(-90), 0, 0)
        self.layers.append(("pool", pool, puddle))

        data = bpy.data.lights.new(cast["id"], "POINT")
        data.shadow_soft_size = 0.05
        self.lamp = kit.link(bpy.data.objects.new(cast["id"] + "-lamp", data))
        self.lamp.location = (x, y, self.at[2] + 2.1)

        self.host = []
        for i, (hx, hz, depth, size) in enumerate(layout.host_lights(96, 12)):
            group = kit.empty(f"host-{i}", (hx, depth, hz), self.facing)
            halo, star = style.glow("light-edge", 0.5, additive=True, soft=True), style.glow("light", 1.0)
            kit.mesh(f"host-{i}-halo", g.disc(1.0, 32), halo.material, group, line=0, shadow=False)
            shape = g.merge(g.disc(0.2, 28), g.moved(g.rays(8, 0.12, 0.85, 0.12, 0.6, start=math.pi / 2), (0, -0.01, 0)))
            kit.mesh(f"host-{i}-light", shape, star.material, group, line=0, shadow=False).location = (0, -0.02, 0)
            self.host.append((group, size, halo, star, math.hypot(hx, hz), i))

    def update(self, f):
        face_camera(self.facing, self.at, self.camera)
        pulse = 1 + 0.02 * math.sin(f.time * 2.3)
        grow = 0.35 + 0.65 * f.glory
        for name, glow, obj in self.layers:
            glow.set(f.glory)
            # In a shot framed on something else, only its glow and the light it casts are seen:
            # a ray poking in from the side would look like a mistake.
            obj.hide_render = f.glory <= 0.001 or self.id not in f.shows
            if name.startswith("rays"):
                obj.scale = (grow * (1.02 - 0.04 * math.sin(f.time * 2.9)),) * 3
            elif name == "pool":
                obj.scale = (2.6 * grow * pulse,) * 3
            elif name.startswith("star"):
                obj.scale = (grow * pulse, 1, grow * pulse)
            else:
                obj.scale = (2.9 * grow * pulse,) * 3
        self.soft.set(f.glory)
        eye, target = self.camera.location, Vector(self.at) + Vector((0, 0, self.middle))
        near = 0.3 / (target - eye).length
        self.halo.location = eye + (target - eye) * near
        self.halo.rotation_euler = (eye - target).to_track_quat("-Y", "Z").to_euler()
        self.halo.scale = (9 * grow * pulse * near,) * 3
        self.lamp.data.energy = 900 * f.glory * pulse
        far = max(d for *_, d, _ in self.host)
        for group, size, halo, star, d, i in self.host:
            # The lights appear from the angel outwards.
            level = min(max(f.host * 1.6 - 0.6 * d / far, 0.0), 1.0)
            glimmer = 0.88 + 0.12 * math.sin(f.time * 3 + i * 2.4)
            group.scale = (size * max(level, 0.001),) * 3
            halo.set(level * glimmer)
            star.set(level * glimmer)
