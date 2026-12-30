"""Images des animations de Tom's Darts, calculées avec Blender (paquet Python « bpy »).

  pip install bpy pillow fonttools[woff]        (Python 3.13)
  python outils/images_animations.py triples|flechette|victoire [numéro...]

Une minute environ par image, rangée dans application/web/animations/. Avec
APERCU=1, rendu rapide pour régler le cadrage. Si la caméra des triples bouge,
reporter la position affichée dans IMPACT de ecran-animations.js.
Tout est modélisé ici : aucune photo ni image extérieure. Unité : le centimètre.
"""
import math
import os
import random
import sys
import tempfile
from pathlib import Path

import bpy
from fontTools.ttLib import TTFont
from mathutils import Matrix, Vector
from PIL import Image

WEB = Path(__file__).resolve().parent.parent / "application/web"
ORDRE = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
APERCU = "APERCU" in os.environ                      # rendu rapide, pour régler le cadrage
LARGEUR, HAUTEUR, ECHANTILLONS = (640, 360, 16) if APERCU else (1600, 900, 28)


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = ECHANTILLONS
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 5
    s.render.resolution_x, s.render.resolution_y = LARGEUR, HAUTEUR
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.world = bpy.data.worlds.new("nuit")
    s.world.use_nodes = True
    fond = s.world.node_tree.nodes["Background"]
    fond.inputs[0].default_value = (.05, .012, .016, 1)
    fond.inputs[1].default_value = .35
    return s


def sisal(nom, rgb, usure=.25):
    """Fibres vues de bout, avec des traces de fléchettes."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Roughness"].default_value = .82
    p.inputs["Specular IOR Level"].default_value = .25
    co = n.new("ShaderNodeTexCoord")

    def bruit(echelle, detail=6):
        x = n.new("ShaderNodeTexNoise")
        x.inputs["Scale"].default_value, x.inputs["Detail"].default_value = echelle, detail
        l.new(co.outputs["Object"], x.inputs["Vector"])
        return x.outputs["Factor"] if "Factor" in x.outputs else x.outputs[0]

    def plage(e, a, b, c, d):
        x = n.new("ShaderNodeMapRange")
        l.new(e, x.inputs["Value"])
        for k, v in zip(("From Min", "From Max", "To Min", "To Max"), (a, b, c, d)):
            x.inputs[k].default_value = v
        return x.outputs["Result"]

    def calcul(op, a, b):
        x = n.new("ShaderNodeMath")
        x.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                l.new(v, x.inputs[i])
        return x.outputs[0]
    fibres = n.new("ShaderNodeTexVoronoi")
    fibres.inputs["Scale"].default_value = 17
    l.new(co.outputs["Object"], fibres.inputs["Vector"])
    trous = n.new("ShaderNodeTexVoronoi")
    trous.inputs["Scale"].default_value = 1.1
    l.new(co.outputs["Object"], trous.inputs["Vector"])
    trou = plage(trous.outputs["Distance"], .035, .075, 0, 1)
    grain = plage(fibres.outputs["Distance"], 0, .75, 1.15, .6)
    tache = plage(bruit(.55), .35, .68, 1 - usure, 1 + usure * .6)
    lum = calcul("MULTIPLY", calcul("MULTIPLY", grain, tache), plage(trou, 0, 1, .25, 1))
    mel = n.new("ShaderNodeVectorMath")
    mel.operation = "SCALE"
    mel.inputs[0].default_value = rgb
    l.new(lum, mel.inputs["Scale"])
    l.new(mel.outputs[0], p.inputs["Base Color"])
    relief = n.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = .55
    relief.inputs["Distance"].default_value = .05
    l.new(calcul("ADD", calcul("MULTIPLY", grain, .5), calcul("ADD", trou, bruit(5))), relief.inputs["Height"])
    l.new(relief.outputs[0], p.inputs["Normal"])
    return m


def matiere(nom, rgb, metal=0., rugosite=.4, lueur=0.):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = metal, rugosite
    if lueur:
        p.inputs["Emission Color"].default_value = (*rgb, 1)
        p.inputs["Emission Strength"].default_value = lueur
    return m


def maille(nom, points, faces, mat, parent=None, lisse=False):
    me = bpy.data.meshes.new(nom)
    me.from_pydata(points, [], faces)
    me.materials.append(mat)
    if lisse:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(nom, me)
    o.parent = parent
    bpy.context.collection.objects.link(o)
    return o


def pol(r, deg, z=0.):
    a = math.radians(deg)
    return (r * math.sin(a), r * math.cos(a), z)


def secteur(r1, r2, a1, a2, z, mat, parent):
    k = max(2, round((a2 - a1) / 1.5))
    pts, faces = [], []
    for i in range(k + 1):
        a = a1 + (a2 - a1) * i / k
        pts += [pol(r1, a, z), pol(r2, a, z)]
    for i in range(k):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    maille("case", pts, faces, mat, parent)


def tour(profil, mat, parent=None, k=48, nom="tour"):
    """Volume de révolution autour de z : profil = [(rayon, z)]."""
    pts = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), z) for r, z in profil for i in range(k)]
    faces = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i)
             for j in range(len(profil) - 1) for i in range(k)]
    return maille(nom, pts, faces, mat, parent, True)


def fil(points, ferme, rayon, mat, parent):
    c = bpy.data.curves.new("fil", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution = "3D", rayon, 3
    s = c.splines.new("POLY")
    s.points.add(len(points) - 1)
    for q, p in zip(s.points, points):
        q.co = (*p, 1)
    s.use_cyclic_u, s.use_smooth = ferme, True
    c.materials.append(mat)
    o = bpy.data.objects.new("fil", c)
    o.parent = parent
    bpy.context.collection.objects.link(o)


def cible():
    b = bpy.data.objects.new("cible", None)
    bpy.context.collection.objects.link(b)
    noir, creme = sisal("noir", (.022, .021, .022), .4), sisal("creme", (.72, .56, .34))
    rouge, vert = sisal("rouge", (.52, .012, .022)), sisal("vert", (.012, .17, .065))
    acier = matiere("acier", (.75, .72, .68), 1, .22)
    chiffre = matiere("chiffre", (.88, .84, .76), .1, .4)
    tour([(0, -3.4), (22.5, -3.4), (22.55, -.1), (22.3, 0), (17, 0)], noir, b, 256, "tranche")
    secteur(17, 22.3, 0, 360, .001, noir, b)
    for i, n in enumerate(ORDRE):
        a, f, v = i * 18, (creme, noir)[i % 2 == 0], (vert, rouge)[i % 2 == 0]
        for r1, r2, m in ((1.59, 9.9, f), (9.9, 10.7, v), (10.7, 16.2, f), (16.2, 17, v)):
            secteur(r1, r2, a - 9, a + 9, .004, m, b)
        fil([pol(1.59, a + 9, .07), pol(17.35, a + 9, .07)], False, .055, acier, b)
        t = bpy.data.curves.new(str(n), "FONT")
        t.body, t.size, t.extrude, t.bevel_depth = str(n), 3.7, .06, .03
        t.align_x, t.align_y = "CENTER", "CENTER"
        t.font = POLICE
        t.materials.append(chiffre)
        o = bpy.data.objects.new(str(n), t)
        o.parent, o.location, o.rotation_euler = b, pol(19.75, a, .1), (0, 0, -math.radians(a))
        bpy.context.collection.objects.link(o)
    secteur(.635, 1.59, 0, 360, .004, vert, b)
    secteur(0, .635, 0, 360, .004, rouge, b)
    for r in (.635, 1.59, 9.9, 10.7, 16.2, 17):
        fil([pol(r, i * 1.5, .07) for i in range(240)], True, .055, acier, b)
    return b


def flechette(pointe, direction, tourne=20):
    """Pointe d'acier, fût strié, tige noire, ailettes rouges."""
    f = bpy.data.objects.new("flechette", None)
    bpy.context.collection.objects.link(f)
    acier = matiere("pointe", (.8, .78, .75), 1, .18)
    fut = matiere("fut", (.62, .5, .33), 1, .27)
    noir = matiere("tige", (.012, .011, .012), 0, .25)
    bague = matiere("bague", (.75, .02, .04), .9, .25)
    aile = matiere("aile", (.70, .008, .028), 0, .38)
    liser = matiere("liser", (.86, .80, .70), 0, .4)
    tour([(0, 0), (.035, .12), (.11, .8), (.12, 2.9)], acier, f)
    p = [(.12, 2.9), (.22, 2.95), (.33, 3.25)]
    z = 3.3
    while z < 7.6:                                   # stries
        p += [(.345, z), (.345, z + .13), (.29, z + .155), (.29, z + .215)]
        z += .24
        if 5.2 < z < 5.5:
            p += [(.345, z), (.345, z + .5)]
            z += .55
    p += [(.33, z), (.25, z + .25)]
    tour(p, fut, f, 64)
    tour([(.25, z + .25), (.27, z + .26), (.27, z + .5), (.2, z + .52)], bague, f)
    tour([(.2, z + .52), (.17, z + .8), (.17, z + 2.4), (.21, z + 2.5), (.21, z + 3.3), (.1, z + 3.4)], noir, f)
    h = z + 2.55
    forme = [(.05, 0), (.5, .15), (1.75, 1.35), (1.95, 2.2), (1.9, 3.4), (1.55, 3.95), (.05, 3.95)]
    for k in range(4):
        for ech, dy, m in ((1, .012, liser), (.93, .02, aile)):
            pts = []
            for cote in (-1, 1):
                pts += [(.05 + (x - .05) * ech, cote * dy, h + 2.1 + (y - 2.1) * ech) for x, y in forme]
            c = len(forme)
            faces = [tuple(range(c)), tuple(range(2 * c - 1, c - 1, -1))]
            faces += [(i, (i + 1) % c, c + (i + 1) % c, c + i) for i in range(c)]
            o = maille("aile", pts, faces, m, f)
            o.rotation_euler = (0, 0, math.radians(90 * k + tourne))
    d = Vector(direction).normalized()
    f.matrix_world = Matrix.Translation(pointe) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return f


def lampe(pos, vers, taille, watts, rgb):
    l = bpy.data.lights.new("lampe", "AREA")
    l.size, l.energy, l.color = taille, watts, rgb
    o = bpy.data.objects.new("lampe", l)
    o.location = pos
    o.rotation_euler = (Vector(vers) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def camera(s, pos, vers, focale, net, ouverture, roulis=0):
    c = bpy.data.cameras.new("camera")
    c.lens, c.clip_start, c.clip_end = focale, .1, 500
    c.dof.use_dof, c.dof.aperture_fstop = True, ouverture
    pos, vers = Vector(pos), Vector(vers)
    c.dof.focus_distance = (Vector(net) - pos).dot((vers - pos).normalized())
    o = bpy.data.objects.new("camera", c)
    z = (pos - vers).normalized()                    # le haut de l'image suit le haut de la cible
    x = Vector((0, 1, 0)).cross(z).normalized()
    axes = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    o.matrix_world = Matrix.Translation(pos) @ axes @ Matrix.Rotation(math.radians(roulis), 4, "Z")
    bpy.context.collection.objects.link(o)
    s.camera = o


def ecran(s, p):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    v = world_to_camera_view(s, s.camera, Vector(p))
    return round(v.x * 100, 2), round((1 - v.y) * 100, 2)


def rendre(s, fichier, alpha=False):
    s.render.film_transparent = alpha
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if alpha else "RGB"
    png = Path(tempfile.mkdtemp()) / "image.png"
    s.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    fichier.parent.mkdir(exist_ok=True)
    Image.open(png).save(fichier, quality=82, method=6)


IMPACT = (0, 10.3, 0)
DIR_TRIPLE = (.62, .34, 1)


def plan_triple(s):
    camera(s, (-9.5, 2.5, 26), (1.9, 12.9, 0), 43, IMPACT, .55, -3)
    lampe((17, 27, 17), (0, 11, 0), 7, 8500, (1, .74, .44))
    lampe((-24, 4, 12), (0, 11, 0), 9, 2300, (1, .10, .12))
    lampe((-6, -14, 24), (0, 9, 0), 14, 2200, (1, .86, .72))


def triples(s, sortie, numeros):
    b = cible()
    plan_triple(s)
    print("IMPACT", ecran(s, IMPACT), "DART", ecran(s, Vector(IMPACT) + Vector(DIR_TRIPLE).normalized() * 9))
    for n in numeros:
        b.rotation_euler = (0, 0, math.radians(18 * ORDRE.index(n)))
        rendre(s, sortie / f"triple-{n}.webp")


def seule(s, sortie):
    plan_triple(s)
    p = maille("sol", [(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [(0, 1, 2, 3)], matiere("sol", (.1, .1, .1)))
    p.is_shadow_catcher = True
    flechette(Vector(IMPACT) - Vector(DIR_TRIPLE).normalized() * .5, DIR_TRIPLE)
    rendre(s, sortie / "flechette.webp", True)


def victoire(s, sortie):
    cible().rotation_euler = (0, 0, math.radians(0))
    d = (.30, .55, 1)
    camera(s, (-13, -3.5, 9.5), (3.6, 2.6, 3.2), 27, (0, 0, 1.2), .5, 0)
    flechette(Vector((0, 0, 0)) - Vector(d).normalized() * .5, d)
    lampe((26, 15, 13), (0, 0, 0), 8, 9000, (1, .66, .32))
    lampe((-6, -24, 9), (0, 0, 0), 10, 3000, (1, .08, .11))
    lampe((-14, 8, 20), (0, 0, 2), 10, 900, (1, .88, .76))
    bpy.context.view_layer.update()
    # Lumières de la salle, floues au loin.
    tirage = random.Random(7)
    for i in range(46):
        x, y = tirage.uniform(4, 78), tirage.uniform(-44, 44)
        chaud = tirage.random() < .6
        m = matiere("lueur", (1, .52, .16) if chaud else (1, .035, .05), lueur=tirage.uniform(.03, .3))
        r = tirage.uniform(2.2, 6)
        o = tour([(r * math.sin(math.pi * k / 10), -r * math.cos(math.pi * k / 10)) for k in range(11)], m, k=16)
        o.location = s.camera.matrix_world @ Vector((x, y, -120))
    print("BULL", ecran(s, (0, 0, 0)))
    rendre(s, sortie / "victoire.webp")


if __name__ == "__main__":
    quoi, *numeros = sys.argv[1:]
    sortie = WEB / "animations"
    s = scene()
    police = TTFont(WEB / "polices/big-shoulders-display-latin-900-normal.woff2")
    police.flavor = None
    ttf = Path(tempfile.mkdtemp()) / "chiffres.ttf"
    police.save(ttf)
    POLICE = bpy.data.fonts.load(str(ttf))
    if quoi == "triples":
        triples(s, sortie, [int(x) for x in numeros] or ORDRE)
    elif quoi == "flechette":
        seule(s, sortie)
    else:
        victoire(s, sortie)
