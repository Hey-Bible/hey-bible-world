"""The storybook cast, from the shapes in geometry.py: three shepherds, the flock and the fire.

Every actor has update(m), which sets its state for one timeline.Moment. Ink lines are not made
here: the look draws them over the finished picture.
"""
import math
import random

import bpy

from . import geometry as g
from .timeline import bearing, flicker, lerp, turn

HIDDEN = 1e-4  # the scale of a part that is not to be seen; Alembic files keep no other switch


class Kit:
    """Puts meshes into the scene, with one material per colour role."""

    def __init__(self, ground):
        self.ground, self.moving = ground, []

    def surface(self, role):
        return bpy.data.materials.get(role) or bpy.data.materials.new(role)

    def link(self, obj, parent=None):
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        return obj

    def empty(self, name, location=(0, 0, 0), parent=None):
        obj = self.link(bpy.data.objects.new(name, None), parent)
        obj.location = location
        return obj

    def mesh(self, name, mesh, role, parent=None, smooth=True, normals=None):
        data = bpy.data.meshes.new(name)
        data.from_pydata(mesh[0], [], mesh[1])
        data.polygons.foreach_set('use_smooth', [smooth] * len(data.polygons))
        data.materials.append(self.surface(role))
        if normals:
            data.normals_split_custom_set_from_vertices(normals)
        return self.link(bpy.data.objects.new(name, data), parent)

    def copy(self, source, name, parent=None):
        return self.link(bpy.data.objects.new(name, source.data), parent)

    def blend(self, obj, mesh):
        """Adds a second shape for the same topology. Returns a function that blends to it."""
        obj.shape_key_add(name='rest')
        key = obj.shape_key_add(name='other')
        key.data.foreach_set('co', [c for p in mesh[0] for c in p])
        self.moving.append(key)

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
            kit.mesh(name + "-robe", g.lathe(robe, 48, 0.9, 7, 0.05), look["robe"], self.body)
            knees = [(-0.27, 0.10, 0.12, 0.13), (-0.2, 0.33, 0.2, 0.125), (0, 0.39, 0.2, 0.12), (0.2, 0.33, 0.2, 0.125), (0.27, 0.10, 0.12, 0.13)]
            kit.mesh(name + "-knees", g.tube(knees, 18), look["robe"], self.body)
            for k, (deg, top, foot) in enumerate(((60, 0.62, 0.42), (88, 0.6, 0.36), (118, 0.63, 0.44), (200, 0.5, 0.12), (232, 0.56, 0.08), (268, 0.52, 0.12), (305, 0.56, 0.08), (340, 0.5, 0.12))):
                path = [(*g.lathe_point(robe, math.radians(deg), top + (foot - top) * i / 4, 0.9, 7, 0.05, 0.001), 0.006 * math.sin(math.pi * (0.12 + 0.2 * i))) for i in range(5)]
                kit.mesh(f"{name}-fold{k}", g.tube(path, 6, 4), look["fold"], self.body)
            for side in (-1, 1):
                kit.mesh(f"{name}-foot{side}", g.ellipsoid((side * 0.1, 0.5, 0.06), (0.11, 0.055, 0.045), 16, 10), "skin", self.body)
        else:
            under = [(0.255, 0.05), (0.262, 0.07), (0.235, 0.3)]
            kit.mesh(name + "-under", g.lathe(under, 72, 0.82, 9, 0.085), look["under"], self.body)
            robe = [(0.285, 0.16), (0.29, 0.18), (0.25, 0.5), (0.205, 0.86), (0.215, 0.98), (0.21, 1.1), (0.17, 1.2), (0.075, 1.265)]
            kit.mesh(name + "-robe", g.lathe(robe, 72, 0.82, 9, 0.085), look["robe"], self.body)
            # Drawn folds, falling from the sash to different heights.
            for k, (deg, top, foot) in enumerate(((52, 0.74, 0.3), (72, 0.8, 0.44), (99, 0.7, 0.22), (121, 0.79, 0.36), (142, 0.66, 0.26))):
                path = []
                for step in range(6):
                    z = top + (foot - top) * step / 5
                    path.append((*g.lathe_point(robe, math.radians(deg + 3 * step / 5), z, 0.82, 9, 0.085, 0.001), 0.0065 * math.sin(math.pi * (0.12 + 0.8 * step / 5))))
                kit.mesh(f"{name}-fold{k}", g.tube(path, 6, 4), look["fold"], self.body)
            for side in (-1, 1):
                foot = g.ellipsoid((side * 0.1, 0.17, 0.045), (0.062, 0.125, 0.045), 16, 10)
                kit.mesh(f"{name}-foot{side}", foot, "skin", self.body)
                strap = g.tube([(side * 0.1 - 0.062, 0.17, 0.03, 0.013), (side * 0.1, 0.18, 0.1, 0.013), (side * 0.1 + 0.062, 0.17, 0.03, 0.013)], 8)
                kit.mesh(f"{name}-strap{side}", strap, "brown", self.body)
        waist = 0.86 + drop
        wide = 0.232 if self.seated else 0.214
        kit.mesh(name + "-sash", g.lathe([(wide, waist - 0.035), (wide + 0.012, waist), (wide, waist + 0.035)], 48, 0.85), look["sash"], self.body)
        if not self.seated:
            for k, x0 in enumerate((0.05, 0.09)):
                end = g.tube([(x0, 0.175, waist, 0.02), (x0 + 0.01, 0.205, waist - 0.12, 0.022), (x0 + 0.015, 0.215, waist - 0.2 - 0.04 * k, 0.026)], 8)
                kit.mesh(f"{name}-sash-end{k}", end, look["sash"], self.body)

        # The neckline: a V of the under-tunic.
        chest = 1.2 + drop
        collar = [(-0.062, 0.128, chest + 0.03, 0.013), (-0.03, 0.158, chest - 0.045, 0.013), (0.0, 0.17, chest - 0.09, 0.012), (0.03, 0.158, chest - 0.045, 0.013), (0.062, 0.128, chest + 0.03, 0.013)]
        kit.mesh(name + "-collar", g.tube(collar, 8), look["fold"], self.body)

        self.blends = []
        self.hands = []
        for side, sign in (("east", 1), ("west", -1)):
            shoulder = (sign * 0.135, 0.0, 1.135 + drop)
            shapes, arms = [], []
            for elbow, hand, *_ in pose[side]:
                wrist = lerp(elbow, hand, 0.86)
                shapes.append(g.tube([(*shoulder, 0.088), (*lerp(shoulder, elbow, 0.55), 0.078), (*elbow, 0.066), (*lerp(elbow, hand, 0.68), 0.098)], 20))
                arms.append(g.tube([(*lerp(elbow, hand, 0.3), 0.04), (*lerp(elbow, hand, 0.66), 0.036), (*wrist, 0.031), (*lerp(elbow, hand, 0.98), 0.03)], 14))
            sleeve = kit.mesh(f"{name}-sleeve-{side}", shapes[0], look["robe"], self.body)
            self.blends.append(kit.blend(sleeve, shapes[1]))
            arm = kit.mesh(f"{name}-arm-{side}", arms[0], "skin", self.body)
            self.blends.append(kit.blend(arm, arms[1]))
            angles = [(-(tips[0] or 0), tips[1] if len(tips) > 1 else 0, 0) for _, _, *tips in pose[side]]
            shape = g.fist() if pose[side][0][2] is FIST else g.hand(sign)
            hand = kit.mesh(f"{name}-hand-{side}", shape, "skin", self.body)
            self.hands.append((hand, pose[side][0][1], pose[side][1][1], angles))
        if pose.get("staff"):
            staff = [(0.41, 0.33, -0.02, 0.017), (0.385, 0.33, 0.7, 0.018), (0.375, 0.335, 1.5, 0.019), (0.375, 0.36, 1.72, 0.019),
                     (0.375, 0.46, 1.8, 0.018), (0.375, 0.54, 1.71, 0.017), (0.375, 0.52, 1.62, 0.015)]
            kit.mesh(name + "-staff", g.tube(staff, 10), "brown", self.body)

        self.neck = kit.empty(name + "-neck", (0, 0.015, 1.4 + drop), self.body)
        self._head(kit, name, look)

    def _head(self, kit, name, look):
        neck = self.neck
        kit.mesh(name + "-head", g.ellipsoid(HEAD, HEAD_R, 32, 20), "skin", neck)
        kit.mesh(name + "-throat", g.lathe([(0.07, -0.24), (0.065, -0.1)], 16), "skin", neck)
        kit.mesh(name + "-nose", g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, 0, -0.02), (0.024, 0.032, 0.025), 16, 10), "skin", neck)
        under_nose = [(-0.021, -0.03), (-0.008, -0.045), (0.01, -0.045), (0.022, -0.031)]
        path = [(px, g.on_ellipsoid(HEAD, HEAD_R, px, pz)[1] + 0.019, pz, 0.0045) for px, pz in under_nose]
        kit.mesh(name + "-nostrils", g.tube(path, 6, 4), "skin-deep", neck)

        def stroke(points, radius):
            path = [(*g.on_ellipsoid(HEAD, HEAD_R, px, pz, 0.002), radius) for px, pz in points]
            return g.tube(path, 8, 4)

        self.calm, self.awed = [], []
        for side in (-1, 1):
            ex = side * 0.06
            kit.mesh(f"{name}-cheek{side}", self._cheek(side), "blush", neck)
            closed = stroke([(ex - 0.028, 0.008), (ex - 0.014, 0.027), (ex + 0.014, 0.027), (ex + 0.028, 0.008)], 0.0068)
            self.calm.append(kit.mesh(f"{name}-closed{side}", closed, "ink", neck))
            spot = g.on_ellipsoid(HEAD, HEAD_R, ex, 0.018, -0.003)
            self.awed.append(kit.mesh(f"{name}-open{side}", g.ellipsoid(spot, (0.0165, 0.011, 0.0235), 14, 10), "ink", neck))
            glint = g.on_ellipsoid(HEAD, HEAD_R, ex + 0.004, 0.026, 0.0045)
            self.awed.append(kit.mesh(f"{name}-glint{side}", g.ellipsoid(glint, (0.005, 0.0038, 0.006), 8, 6), "white", neck))
            brow = [(ex - 0.03, 0.062 + side * 0.003), (ex, 0.074), (ex + 0.03, 0.062 - side * 0.003)]
            obj = kit.mesh(f"{name}-brow{side}", stroke(brow, 0.0105), look["hair"], neck)
            self.awed.append(None)
            setattr(self, f"brow{side}", obj)
        smile = stroke([(-0.036, -0.07), (-0.015, -0.087), (0.015, -0.087), (0.036, -0.07)], 0.0062)
        self.calm.append(kit.mesh(name + "-smile", smile, "ink", neck))
        mouth = g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, 0, -0.078, -0.002), (0.015, 0.01, 0.019), 12, 8)
        self.awed.append(kit.mesh(name + "-gasp", mouth, "ink", neck))
        self.awed = [o for o in self.awed if o]

        if look["beard"]:
            r = tuple(k * 1.09 for k in HEAD_R)
            shape = g.beard(HEAD, r, side_top=0.18, front_top=-0.60, length=look["beard"])
            kit.mesh(name + "-beard", shape, look["hair"], neck)
            for side in (-1, 1):
                half = stroke([(side * 0.004, -0.047), (side * 0.035, -0.054), (side * 0.066, -0.076)], 0.013)
                kit.mesh(f"{name}-moustache{side}", half, look["hair"], neck)
        if look["cloth"]:
            k = 1.13
            rx, ry = HEAD_R[0] * k, HEAD_R[1] * k
            rows = []
            for phi, opening in ((88, 0), (70, 0), (52, 0), (38, 0), (29, 30), (22, 44)):
                a = math.radians(phi)
                rows.append((rx * math.cos(a), ry * math.cos(a), 0, 0.172 * 1.16 * math.sin(a), opening))
            rows += [(rx, ry, -0.004, 0.0, 50), (rx * 1.0, ry * 1.02, -0.01, -0.1, 52), (rx * 1.12, ry * 1.1, -0.02, -0.19, 56), (rx * 1.42, ry * 1.28, -0.035, -0.28, 66)]
            cloth = kit.mesh(name + "-cloth", g.arc_sheet(rows, 36), look["cloth"], neck)
            thick = cloth.modifiers.new("cloth", "SOLIDIFY")
            thick.thickness, thick.offset = 0.014, 1
            ring = g.lathe([(0.158, 0.068), (0.168, 0.082), (0.158, 0.096)], 40, HEAD_R[1] / HEAD_R[0])
            band = kit.mesh(name + "-band", ring, look["band"], neck)
            band.rotation_euler = (math.radians(6), 0, 0)
        else:
            hair = g.puff((0, -0.04, 0.074), (0.166, 0.15, 0.134), 34, 0.22, 5, 72, 44)
            kit.mesh(name + "-hair", hair, look["hair"], neck)
            for side in (-1, 1):
                kit.mesh(f"{name}-ear{side}", g.ellipsoid((side * 0.152, 0.01, -0.01), (0.022, 0.03, 0.038), 12, 8), "skin", neck)

    @staticmethod
    def _cheek(side):
        return g.ellipsoid(g.on_ellipsoid(HEAD, HEAD_R, side * 0.094, -0.03, -0.004), (0.03, 0.012, 0.024), 18, 10)

    def update(self, m):
        facing = turn(self.member["facing_deg"], bearing(self.member["at"], self.light_at), m.awe * (0.6 if self.seated else 0.92))
        self.root.rotation_euler = (0, 0, -math.radians(facing))
        breath = math.sin(m.time * 1.7 + self.phase)
        self.body.rotation_euler = (math.radians(9 * m.awe), 0, 0)  # leans away from the light
        self.body.scale = (1, 1, 1 + 0.004 * breath)
        rest = turn(0, bearing(self.member["at"], self.light_at) - facing, m.awe)
        calm = 1 - m.awe
        self.neck.rotation_euler = (
            math.radians(-9 * calm + 4 * m.awe + 1.2 * breath), 0, -math.radians(rest + 7 * calm * math.sin(m.time * 0.6 + self.phase)),
        )
        for blend in self.blends:
            blend(m.awe)
        for hand, start, end, angles in self.hands:
            hand.location = lerp(start, end, m.awe)
            hand.rotation_euler = [math.radians(a) for a in lerp(*angles, m.awe)]
        startled = m.awe > 0.35
        for obj in self.calm:
            obj.scale = (HIDDEN if startled else 1.0,) * 3
        for obj in self.awed:
            obj.scale = (1.0 if startled else HIDDEN,) * 3
        for side in (-1, 1):
            getattr(self, f"brow{side}").location = (0, 0, 0.012 * m.awe)


class Flock:
    """Sheep, sharing one fleece and one head mesh."""

    def __init__(self, kit, prop, light_at):
        self.sheep = []
        self.light_at = light_at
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
                fleece = kit.mesh(name + "-fleece", wool, "wool", root, normals=g.soft_normals(wool, (0, 0, 0), (0.295, 0.41, 0.28), 0.38))
                body = fleece
            else:
                body = kit.copy(fleece, name + "-fleece", root)
            body.location = (0, 0, height)
            body.rotation_euler = (0, 0, 0.0 if i % 2 else math.pi)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    if lying:
                        if sy < 0:
                            continue
                        leg = g.tube([(sx * 0.13, 0.25, 0.07, 0.05), (sx * 0.14, 0.42, 0.055, 0.045), (sx * 0.14, 0.5, 0.05, 0.04)], 12)
                        kit.mesh(f"{name}-leg{sx}", leg, "face-wool", root)
                    else:
                        kit.mesh(f"{name}-leg{sx}{sy}", g.tube([(sx * 0.14, sy * 0.21, 0.34, 0.05), (sx * 0.14, sy * 0.21, 0.04, 0.042)], 12), "face-wool", root)
                        kit.mesh(f"{name}-hoof{sx}{sy}", g.tube([(sx * 0.14, sy * 0.21, 0.065, 0.046), (sx * 0.14, sy * 0.21, 0.0, 0.05)], 12), "brown", root)
            tail = kit.mesh(name + "-tail", g.ellipsoid((0, -0.43, height - 0.03), (0.06, 0.08, 0.1), 14, 10), "wool", root)
            neck = kit.empty(name + "-neck", (0, 0.36, height + 0.13), root)
            self._head(kit, name, neck)
            self.sheep.append((p, neck, i * 1.9, pose, tail))

    @staticmethod
    def _head(kit, name, neck):
        centre, r = (0, 0.12, 0.05), (0.112, 0.155, 0.125)
        kit.mesh(name + "-face", g.ellipsoid(centre, r, 24, 16), "face-wool", neck)
        kit.mesh(name + "-cap", g.puff((0, 0.02, 0.135), (0.142, 0.13, 0.09), 20, 0.26, 8, 60, 36), "wool", neck)
        for side in (-1, 1):
            ear = kit.mesh(f"{name}-ear{side}", g.ellipsoid((side * 0.075, 0, 0), (0.085, 0.028, 0.04), 14, 8), "face-wool", neck)
            ear.location = (side * 0.085, 0.04, 0.075)
            ear.rotation_euler = (0, math.radians(side * 24), 0)

            def spot(px, pz, lift=0.0, sign=side):
                return g.on_ellipsoid(centre, r, sign * px, pz, lift)

            lid = [(*spot(px, pz, 0.001), 0.006) for px, pz in ((0.042, 0.062), (0.053, 0.075), (0.068, 0.075), (0.08, 0.06))]
            kit.mesh(f"{name}-eye{side}", g.tube(lid, 8, 4), "ink", neck)
            kit.mesh(f"{name}-cheek{side}", g.ellipsoid(spot(0.07, 0.025, -0.006), (0.024, 0.012, 0.019), 14, 8), "blush", neck)
        kit.mesh(name + "-nose", g.ellipsoid(g.on_ellipsoid(centre, r, 0, 0.035), (0.022, 0.014, 0.014), 12, 8), "hair", neck)
        mouth = [(*g.on_ellipsoid(centre, r, px, pz, 0.001), 0.0045) for px, pz in ((-0.022, 0.0), (-0.008, -0.009), (0.008, -0.009), (0.022, 0.0))]
        kit.mesh(name + "-mouth", g.tube(mouth, 8, 4), "ink", neck)

    def update(self, m):
        for p, neck, phase, pose, _ in self.sheep:
            sway = math.sin(m.time * 1.1 + phase)
            down = {"grazing": -62 + 5 * sway, "lying": -8 + 2 * sway, "standing": -6 + 3 * sway}[pose]
            to_light = turn(0, bearing(p["at"], self.light_at) - p.get("facing_deg", 0), 1)
            look = max(-55, min(55, to_light))
            neck.rotation_euler = (math.radians(lerp(down, 5 + sway, m.awe)), 0, -math.radians(lerp(6 * sway, look, m.awe)))


class Campfire:
    """Stones, logs and flat flames that face the camera. `eyes` says where each shot is filmed from."""

    def __init__(self, kit, prop, eyes):
        self.eyes, self.at, self.parts = eyes, prop["placements"][0]["at"], []
        for i, p in enumerate(prop["placements"]):
            x, y = p["at"]
            root = kit.empty(f"{prop['id']}-{i}", (x, y, kit.ground(x, y)))
            for k in range(8):
                a = math.tau * k / 8
                stone = kit.mesh(f"{prop['id']}-stone{k}", g.rock(20 + k), "stone", root)
                stone.location = (0.33 * math.cos(a), 0.33 * math.sin(a), -0.02)
                stone.scale = (0.24, 0.24, 0.3)
            for k in range(3):
                a = math.pi * k / 3 + 0.3
                c, d = 0.24 * math.cos(a), 0.24 * math.sin(a)
                kit.mesh(f"{prop['id']}-log{k}", g.tube([(-c, -d, 0.05, 0.04), (c, d, 0.11 + 0.03 * k, 0.036)], 10), "brown", root)
            # The inner flames are in front.
            facing = kit.empty(f"{prop['id']}-flames", (0, 0, 0.08), root)
            flames = []
            for depth, (role, w, h, sway) in enumerate((("flame", 0.34, 0.5, 0.16), ("wheat", 0.23, 0.34, -0.14), ("flame-core", 0.13, 0.2, 0.1))):
                flame = kit.mesh(f"{prop['id']}-{role}", g.flame(w, h, sway), role, facing)
                flame.location = (0, -0.02 * depth, 0)
                flames.append(flame)
            self.parts.append((facing, flames))

    def update(self, m):
        for facing, flames in self.parts:
            facing.rotation_euler = (0, 0, math.radians(180 - bearing(self.at, self.eyes[m.shot])))
            for k, flame in enumerate(flames):
                beat = flicker(m.time + k * 1.7)
                flame.scale = (2 - beat, 1, beat)
                flame.rotation_euler = (0, 0.07 * math.sin(m.time * 5 + k), 0)
