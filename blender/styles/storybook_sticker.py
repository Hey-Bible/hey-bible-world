"""Storybook Sticker: flat colour in a few bands of light, bold ink outlines and a die-cut edge.

A style is a module in this folder with a PALETTE and a Style class. Scene code names colours by
role ("wool", "skin") and never by value, so a new look is a new module and nothing else changes:

    Style(scene, time_of_day)       sets up the sky, the lights and the renderer
    .surface(role)                  a lit material
    .ground(a, b)                   the land: two roles mixed by the mesh's "patch" attribute
    .emissive(role, strength)       a material that gives its own flat colour
    .glow(role, opacity)            a see-through light; returns a handle with .set(level)
    .outline(obj, width)            an ink line around an object, in metres
    .outline_copy(source, copy)     the same line for an object that shares the source's mesh
    .mount(camera, aspect)          anything fixed to the picture, such as the sticker's edge
    .update(frame)                  per-frame changes

bpy is imported inside the class, so the palette can be read and tested without Blender.
"""

import math

# The Hey Bible sticker palette (the "Storybook Sticker Style" art spec). Roles marked * are
# darker or lighter members of the same families, needed for a night scene.
PALETTE = {
    "cream": "#ECE3D3",
    "sage": "#969675",
    "olive": "#686A58",
    "sky": "#B7CFD8",
    "wheat": "#D1B161",
    "terracotta": "#AC6F52",
    "brown": "#574133",
    "skin": "#CE9164",
    "white": "#FFFFFF",
    "ink": "#33241F",  # *
    "night": "#3B465E",  # *
    "night-low": "#7F95AE",  # *
    "night-mid": "#586A86",  # *
    "wool": "#F1E8DA",  # *
    "face-wool": "#D9B899",  # *
    "blush": "#C4795F",  # *
    "grey-hair": "#B9AE9F",  # *
    "hair": "#453229",  # *
    "flame": "#E39A4F",  # *
    "flame-core": "#F7DD95",  # *
    "light-core": "#FFF8E8",  # *
    "light": "#F8E2AE",  # *
    "light-edge": "#E6BC72",  # *
    "stone": "#A79C8C",  # *
    "house": "#E0CBA6",  # *
    "sage-deep": "#7A7B5D",  # *
    "terracotta-deep": "#8A5540",  # *
    "wheat-deep": "#AD8C45",  # *
    "cream-deep": "#CDBFA8",  # *
    "skin-deep": "#A96E48",  # *
    "leaf": "#A3A67F",  # *
    "meadow": "#83875F",  # *
    "meadow-deep": "#6C724F",  # *
    "grass": "#9BA06B",  # *
    "cloud": "#8598B2",  # *
    "cloud-rose": "#A897A8",  # *
    "paper-shade": "#D6C9B3",  # *
}

# Bands of light: (brightness where the band starts, colour the surface is multiplied by).
# The dark band is blue and the bright ones warm, which is what makes it read as night.
NIGHT_BANDS = [
    (0.0, (0.46, 0.51, 0.66)),
    (0.045, (0.68, 0.72, 0.84)),
    (0.2, (0.90, 0.84, 0.77)),
    (0.46, (1.04, 0.96, 0.82)),
    (1.5, (1.24, 1.13, 0.90)),
]
DAY_BANDS = [
    (0.0, (0.55, 0.55, 0.66)),
    (0.25, (0.82, 0.80, 0.80)),
    (0.55, (1.0, 0.98, 0.94)),
    (0.9, (1.1, 1.08, 1.0)),
]
BAND_RANGE = 2.0  # a colour ramp covers 0 to 1, so brightness is divided by this
FOG_M = (60.0, 7000.0)
GRAIN, GRAIN_SCALE = 0.07, 26.0  # strength, and how fine it is
FRAME_INSET = 0.05  # cream around the sticker, as a share of half the picture's width
FRAME_EDGE = 0.02  # width of the white edge, on the same scale


def hex_to_linear(value):
    """'#RRGGBB' to the linear RGB Blender works in."""
    channels = [int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)


def colour(role):
    return (*hex_to_linear(PALETTE[role]), 1.0)


class Style:
    def __init__(self, scene, time_of_day):
        import bpy

        self.bpy = bpy
        self.scene = scene
        self.night = time_of_day == "night"
        if not self.night:
            # Dawn, day and dusk share one look until a scene needs them.
            self.bands, self.fog, self.sky = DAY_BANDS, "cream", [(0.0, "cream"), (0.25, "sky"), (0.6, "sky")]
        else:
            self.bands, self.fog, self.sky = NIGHT_BANDS, "night-low", [(0.0, "night-low"), (0.13, "night-mid"), (0.3, "night")]
        self._materials = {}
        self._glory_nodes = []
        self._setup_renderer()
        self._setup_sky()
        self._setup_sun()

    # Renderer, sky and key light

    def _setup_renderer(self):
        r = self.scene.render
        r.engine = "BLENDER_EEVEE"
        r.film_transparent = False
        self.scene.eevee.taa_render_samples = 24
        self.scene.eevee.use_shadows = True
        # Palette colours must come out as written, with no film curve on top.
        self.scene.view_settings.view_transform = "Standard"
        self.scene.view_settings.look = "None"
        self.scene.view_settings.exposure = 0
        self.scene.view_settings.gamma = 1

    def _setup_sky(self):
        world = self.bpy.data.worlds.new("sky")
        self.scene.world = world
        world.use_nodes = True
        t = world.node_tree
        t.nodes.clear()
        n = t.nodes.new
        coords, split, ramp = n("ShaderNodeTexCoord"), n("ShaderNodeSeparateXYZ"), n("ShaderNodeValToRGB")
        self._fill_ramp(ramp, [(at, colour(role)) for at, role in self.sky], "EASE")
        warm = n("ShaderNodeMix")
        warm.data_type = "RGBA"
        warm.inputs["B"].default_value = colour("terracotta")
        warm.inputs["Factor"].default_value = 0.0
        seen, background, out = n("ShaderNodeLightPath"), n("ShaderNodeBackground"), n("ShaderNodeOutputWorld")
        link = t.links.new
        link(coords.outputs["Generated"], split.inputs[0])
        link(split.outputs["Z"], ramp.inputs["Fac"])
        link(ramp.outputs["Color"], warm.inputs["A"])
        link(warm.outputs["Result"], background.inputs["Color"])
        link(seen.outputs["Is Camera Ray"], background.inputs["Strength"])  # the sky is seen but lights nothing
        link(background.outputs[0], out.inputs[0])
        self._sky_warmth = warm.inputs["Factor"]

    def _setup_sun(self):
        """A faint light from the upper left, so shapes read before any other light arrives."""
        data = self.bpy.data.lights.new("sky-light", "SUN")
        data.energy = 0.42 if self.night else 3.0
        data.angle = 0
        lamp = self.bpy.data.objects.new("sky-light", data)
        lamp.rotation_euler = (math.radians(42), math.radians(-28), 0)
        self.scene.collection.objects.link(lamp)

    # Materials

    @staticmethod
    def _fill_ramp(node, stops, interpolation):
        ramp = node.color_ramp
        ramp.interpolation = interpolation
        while len(ramp.elements) > 1:
            ramp.elements.remove(ramp.elements[-1])
        ramp.elements[0].position, ramp.elements[0].color = stops[0]
        for position, value in stops[1:]:
            ramp.elements.new(position).color = value

    def _material(self, key, build):
        if key not in self._materials:
            m = self.bpy.data.materials.new("-".join(str(k) for k in key))
            m.use_nodes = True
            m.node_tree.nodes.clear()
            build(m, m.node_tree)
            self._materials[key] = m
        return self._materials[key]

    def _finish(self, tree, colour_socket, fog=True):
        """Fades a colour toward the horizon with distance and sends it to the output unlit."""
        n, link = tree.nodes.new, tree.links.new
        emit, out = n("ShaderNodeEmission"), n("ShaderNodeOutputMaterial")
        if fog:
            camera, distance, mix = n("ShaderNodeCameraData"), n("ShaderNodeMapRange"), n("ShaderNodeMix")
            distance.inputs["From Min"].default_value, distance.inputs["From Max"].default_value = FOG_M
            distance.inputs["To Max"].default_value = 0.8
            distance.interpolation_type = "SMOOTHSTEP"
            power = n("ShaderNodeMath")
            power.operation = "POWER"
            power.inputs[1].default_value = 0.5
            mix.data_type = "RGBA"
            mix.inputs["B"].default_value = colour(self.fog)
            link(camera.outputs["View Distance"], distance.inputs["Value"])
            link(distance.outputs["Result"], power.inputs[0])
            link(power.outputs[0], mix.inputs["Factor"])
            link(colour_socket, mix.inputs["A"])
            colour_socket = mix.outputs["Result"]
        link(colour_socket, emit.inputs["Color"])
        link(emit.outputs[0], out.inputs["Surface"])

    def _lit(self, tree, base_socket):
        """Multiplies a base colour by the band its brightness falls in."""
        n, link = tree.nodes.new, tree.links.new
        diffuse, to_rgb, grey, ramp, mix = (
            n("ShaderNodeBsdfDiffuse"), n("ShaderNodeShaderToRGB"), n("ShaderNodeRGBToBW"), n("ShaderNodeValToRGB"), n("ShaderNodeMix"),
        )
        diffuse.inputs["Color"].default_value = (1, 1, 1, 1)
        # A narrow blend between bands keeps their edges smooth without softening the look.
        stops = [(0.0, (*self.bands[0][1], 1))]
        for (_, before), (at, after) in zip(self.bands, self.bands[1:]):
            stops += [(at * 0.94 / BAND_RANGE, (*before, 1)), (at * 1.06 / BAND_RANGE, (*after, 1))]
        self._fill_ramp(ramp, stops, "LINEAR")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        link(diffuse.outputs[0], to_rgb.inputs[0])
        link(to_rgb.outputs["Color"], grey.inputs[0])
        squeeze = n("ShaderNodeMath")
        squeeze.operation = "DIVIDE"
        squeeze.inputs[1].default_value = BAND_RANGE
        link(grey.outputs[0], squeeze.inputs[0])
        link(squeeze.outputs[0], ramp.inputs["Fac"])
        link(self._grain(tree, base_socket), mix.inputs["A"])
        link(ramp.outputs["Color"], mix.inputs["B"])
        return mix.outputs["Result"]

    @staticmethod
    def _grain(tree, socket):
        """A faint paper grain, fixed to the object so that it does not crawl as the camera moves."""
        n, link = tree.nodes.new, tree.links.new
        coords, noise, span, mix = n("ShaderNodeTexCoord"), n("ShaderNodeTexNoise"), n("ShaderNodeMapRange"), n("ShaderNodeMix")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = GRAIN_SCALE, 3.0
        span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = 0.3, 0.7
        span.inputs["To Min"].default_value, span.inputs["To Max"].default_value = 1 - GRAIN, 1 + GRAIN
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        link(coords.outputs["Object"], noise.inputs["Vector"])
        link(noise.outputs["Fac"], span.inputs["Value"])
        link(socket, mix.inputs["A"])
        link(span.outputs["Result"], mix.inputs["B"])
        return mix.outputs["Result"]

    def surface(self, role):
        def build(_, tree):
            base = tree.nodes.new("ShaderNodeRGB")
            base.outputs[0].default_value = colour(role)
            self._finish(tree, self._lit(tree, base.outputs[0]))

        return self._material(("surface", role), build)

    def ground(self, a, b):
        def build(_, tree):
            patch, ramp = tree.nodes.new("ShaderNodeAttribute"), tree.nodes.new("ShaderNodeValToRGB")
            patch.attribute_name = "patch"
            self._fill_ramp(ramp, [(0.0, colour(a)), (0.5, colour(a)), (0.53, colour(b))], "LINEAR")
            tree.links.new(patch.outputs["Fac"], ramp.inputs["Fac"])
            self._finish(tree, self._lit(tree, ramp.outputs["Color"]))

        return self._material(("ground", a, b), build)

    def emissive(self, role, strength=1.0, fog=False):
        def build(_, tree):
            base = tree.nodes.new("ShaderNodeRGB")
            base.outputs[0].default_value = tuple(c * strength for c in colour(role)[:3]) + (1,)
            self._finish(tree, base.outputs[0], fog)

        return self._material(("emissive", role, strength, fog), build)

    def glow(self, role, opacity, additive=False, soft=False):
        """A see-through light. Each call makes its own material, because each has its own level.
        A soft glow fades to nothing one unit from its object's origin."""
        m = self.bpy.data.materials.new(f"glow-{role}")
        m.use_nodes = True
        m.surface_render_method = "BLENDED"
        tree = m.node_tree
        tree.nodes.clear()
        n, link = tree.nodes.new, tree.links.new
        emit, clear, out = n("ShaderNodeEmission"), n("ShaderNodeBsdfTransparent"), n("ShaderNodeOutputMaterial")
        emit.inputs["Color"].default_value = colour(role)
        if additive:
            join = n("ShaderNodeAddShader")
            link(clear.outputs[0], join.inputs[0])
            link(emit.outputs[0], join.inputs[1])
            level = emit.inputs["Strength"]
            if soft:
                coords, length, fall, power, times = (
                    n("ShaderNodeTexCoord"), n("ShaderNodeVectorMath"), n("ShaderNodeMath"), n("ShaderNodeMath"), n("ShaderNodeMath"),
                )
                length.operation, fall.operation, power.operation, times.operation = "LENGTH", "SUBTRACT", "POWER", "MULTIPLY"
                fall.inputs[0].default_value, fall.use_clamp, power.inputs[1].default_value = 1.0, True, 2.0
                link(coords.outputs["Object"], length.inputs[0])
                link(length.outputs["Value"], fall.inputs[1])
                link(fall.outputs[0], power.inputs[0])
                link(power.outputs[0], times.inputs[0])
                link(times.outputs[0], level)
                level = times.inputs[1]
        else:
            join = n("ShaderNodeMixShader")
            link(clear.outputs[0], join.inputs[1])
            link(emit.outputs[0], join.inputs[2])
            level = join.inputs[0]
        link(join.outputs[0], out.inputs["Surface"])
        return Glow(m, level, opacity)

    # Ink

    def _ink(self):
        def build(m, tree):
            m.use_backface_culling = True
            m.use_backface_culling_shadow = True  # or the hull would put its own object in the dark
            base = tree.nodes.new("ShaderNodeRGB")
            base.outputs[0].default_value = colour("ink")
            self._finish(tree, base.outputs[0])

        return self._material(("ink",), build)

    def outline(self, obj, width):
        """An inverted hull: a slightly larger copy of the mesh, inside out, so that only its rim shows."""
        obj.data.materials.append(self._ink())
        hull = obj.modifiers.new("outline", "SOLIDIFY")
        hull.thickness = width
        hull.offset = 1
        hull.use_flip_normals = True
        hull.use_rim = False
        hull.material_offset = len(obj.data.materials) - 1

    @staticmethod
    def outline_copy(source, copy):
        """Gives an object that shares `source`'s mesh the same outline."""
        hull, like = copy.modifiers.new("outline", "SOLIDIFY"), source.modifiers["outline"]
        for field in ("thickness", "offset", "use_flip_normals", "use_rim", "material_offset"):
            setattr(hull, field, getattr(like, field))

    # The sticker's edge

    def mount(self, camera, aspect):
        """A cream sheet with a die-cut, white-edged window, held just in front of the camera."""
        from hbw import geometry as g

        width, height = 2.0, 2.0 / aspect
        def outline(grow):
            return g.cloud_outline(width - 2 * FRAME_INSET, height - 2 * FRAME_INSET, grow=grow)

        window, edge = outline(0), outline(FRAME_EDGE)
        sheet_edge = [self._push_to_rim(x, z, width * 0.75, height * 0.75) for x, z in edge]
        shadow = [(x + 0.002, z - 0.007) for x, z in outline(FRAME_EDGE + 0.003)]
        # (name, mesh, material, how far in front of the sheet). The steps are tiny, or perspective
        # would slide the layers apart toward the corners.
        parts = [
            ("sticker-sheet", g.band(edge, sheet_edge), self.emissive("cream"), 0.0),
            ("sticker-shadow", g.band(window, shadow), self.emissive("paper-shade"), 0.00005),
            ("sticker-edge", g.band(window, edge), self.emissive("white"), 0.0001),
        ]
        # Olive sprigs over two corners, the one decoration the art spec allows.
        low = -height / 2 + FRAME_INSET
        for i, (x, z, size, lean, bend) in enumerate((
            (-0.9, low + 0.05, 0.24, 0.12, 0.12), (-0.88, low + 0.045, 0.17, 0.95, -0.15),
            (0.9, low + 0.05, 0.24, -0.12, -0.12), (0.88, low + 0.045, 0.17, -0.95, 0.15),
        )):
            c, d = math.cos(lean), math.sin(lean)
            stem, leaves = g.sprig(5, size, bend)
            layers = [(g.merge(*g.sprig(5, size, bend, 1.9)), "white"), (stem, "brown"), (leaves, "sage" if i % 2 else "sage-deep")]
            for k, (mesh, role) in enumerate(layers):
                turned = [(x + vx * c + vz * d, 0.0, z - vx * d + vz * c) for vx, _, vz in mesh[0]]
                parts.append((f"sprig-{i}-{k}", (turned, mesh[1]), self.emissive(role), 0.00015 + 0.0001 * (i % 2) + 0.00003 * k))
        self._mounted = []
        for name, (verts, faces), material, front in parts:
            mesh = self.bpy.data.meshes.new(name)
            mesh.from_pydata([(x, z, front) for x, _, z in verts], [], faces)
            mesh.materials.append(material)
            obj = self.bpy.data.objects.new(name, mesh)
            obj.parent = camera
            obj.visible_shadow = False
            self.scene.collection.objects.link(obj)
            self._mounted.append(obj)
        self._camera = camera

    @staticmethod
    def _push_to_rim(x, z, half_w, half_h):
        k = min(half_w / abs(x) if x else 1e9, half_h / abs(z) if z else 1e9)
        return x * k, z * k

    def update(self, frame):
        self._sky_warmth.default_value = 0.04 * frame.glory
        # Keep the mounted sheet filling the picture as the lens changes.
        distance = 0.2
        half_width = distance * self._camera.data.sensor_width / 2 / self._camera.data.lens
        for obj in self._mounted:
            obj.location = (0, 0, -distance)
            obj.scale = (half_width, half_width, 1)


class Glow:
    """A glow material whose brightness is set every frame."""

    def __init__(self, material, socket, opacity):
        self.material, self._socket, self._opacity = material, socket, opacity

    def set(self, level):
        self._socket.default_value = self._opacity * level
