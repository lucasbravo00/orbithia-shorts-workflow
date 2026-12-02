"""Materials. Each character style turns a base color into its own surface (vinyl, clay, felt...)."""

import bpy


def _principled(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    return m, nt, p


def _set(p, **kw):
    names = {
        "color": "Base Color",
        "rough": "Roughness",
        "metallic": "Metallic",
        "coat": "Coat Weight",
        "coat_rough": "Coat Roughness",
        "sss": "Subsurface Weight",
        "sss_scale": "Subsurface Scale",
        "sss_radius": "Subsurface Radius",
        "sheen": "Sheen Weight",
        "sheen_rough": "Sheen Roughness",
        "sheen_tint": "Sheen Tint",
        "spec": "Specular IOR Level",
        "emission": "Emission Color",
        "emission_strength": "Emission Strength",
        "transmission": "Transmission Weight",
        "ior": "IOR",
        "diffuse_rough": "Diffuse Roughness",
    }
    for k, v in kw.items():
        sock = p.inputs[names[k]]
        if k in ("color", "emission", "sheen_tint") and len(v) == 3:
            v = (*v, 1.0)
        sock.default_value = v


def _tex_coord(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs["Object"]


def _bump(nt, p, height_socket, strength, distance=0.02, coat=False):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height_socket, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    if coat:
        nt.links.new(b.outputs["Normal"], p.inputs["Coat Normal"])
    return b


def _noise(nt, scale, detail=4.0, rough=0.55, distortion=0.0, coord=None):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distortion
    nt.links.new(coord or _tex_coord(nt), n.inputs["Vector"])
    return n


def _vary_color(nt, p, color, amount, scale):
    """Slight hand-made color variation over the surface."""
    n = _noise(nt, scale, detail=3.0)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs["A"].default_value = (*color, 1)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (1 - amount, 1 - amount, 1 - amount, 1)
    ramp.color_ramp.elements[1].color = (1 + amount * 0.6, 1 + amount * 0.6, 1 + amount * 0.6, 1)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])


# ---------------------------------------------------------------- styles


def vinyl(name, color, gloss=0.55):
    """Designer-toy soft vinyl: smooth, saturated, a soft clear coat."""
    m, nt, p = _principled(name)
    _set(p, color=color, rough=0.42, coat=gloss, coat_rough=0.12, spec=0.5, sss=0.04, sss_scale=0.02)
    return m


def clay(name, color):
    """Modeling clay: soft subsurface, faint fingerprints and lumps."""
    m, nt, p = _principled(name)
    _set(p, color=color, rough=0.62, sss=0.22, sss_scale=0.035, sss_radius=(1.0, 0.45, 0.25), spec=0.35)
    _vary_color(nt, p, color, 0.06, 6.0)
    fine = _noise(nt, 55.0, detail=6.0, rough=0.6)
    coarse = _noise(nt, 7.0, detail=2.0)
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.35
    nt.links.new(coarse.outputs["Fac"], add.inputs[0])
    nt.links.new(fine.outputs["Fac"], add.inputs[2])
    _bump(nt, p, add.outputs["Value"], 0.22, distance=0.01)
    return m


def felt(name, color):
    """Wool felt: matte, fuzzy sheen at the edges, fine fibers."""
    m, nt, p = _principled(name)
    tint = tuple(min(1.0, 0.35 + c * 1.6) for c in color)  # sheen in the wool's own color, never gray
    _set(p, color=color, rough=0.95, sheen=0.55, sheen_rough=0.5, sheen_tint=tint, spec=0.1,
         diffuse_rough=0.8)
    _vary_color(nt, p, color, 0.12, 22.0)
    fibers = _noise(nt, 520.0, detail=10.0, rough=0.75, distortion=2.0)
    clumps = _noise(nt, 38.0, detail=4.0, rough=0.6)
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.6
    nt.links.new(clumps.outputs["Fac"], add.inputs[0])
    nt.links.new(fibers.outputs["Fac"], add.inputs[2])
    _bump(nt, p, add.outputs["Value"], 0.7, distance=0.006)
    return m


def porcelain(name, color, gloss=1.0):
    """Glazed porcelain: hard, glassy glaze over a slightly translucent body."""
    m, nt, p = _principled(name)
    _set(p, color=color, rough=0.28, coat=gloss, coat_rough=0.03, spec=0.5, sss=0.08, sss_scale=0.02)
    return m


def gold(name="Gold", color=(1.0, 0.72, 0.36), rough=0.22):
    m, nt, p = _principled(name)
    _set(p, color=color, metallic=1.0, rough=rough)
    return m


def faceted(name, color):
    """Low-poly paper/clay look: matte, the facets do the work."""
    m, nt, p = _principled(name)
    _set(p, color=color, rough=0.55, spec=0.4, sss=0.03, sss_scale=0.02)
    return m


def glossy_black(name="Pupil"):
    m, nt, p = _principled(name)
    _set(p, color=(0.006, 0.006, 0.008), rough=0.08, coat=1.0, coat_rough=0.02)
    return m


def emissive(name, color, strength):
    m, nt, p = _principled(name)
    _set(p, color=(0, 0, 0), rough=0.2, emission=color, emission_strength=strength)
    return m


def matte(name, color, rough=0.6):
    m, nt, p = _principled(name)
    _set(p, color=color, rough=rough)
    return m


STYLES = {
    "vinilo": vinyl,
    "plastilina": clay,
    "fieltro": felt,
    "porcelana": porcelain,
    "facetado": faceted,
}
