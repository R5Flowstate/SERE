"""Input overlay HUD: three 1920x1080 RUIs that show the local player's live input.

  fs_input_kbm  keyboard + mouse plates, counters
  fs_input_xb   Xbox controller line art
  fs_input_ps   DualSense controller line art

Every key is frosted glass: a screen-blur widget and a dark tint. Press
state, hold progress, stick travel and counter text are args the client
script pushes each frame (cl_input_overlay.gnut). Blur needs the POSTEFFECTS
stage, so the script creates these with CreateCockpitPostFXRui.

  py -3 gen_fs_input.py   -> examples/fs_input_*/fs_input_*.json
"""

import json
import os

import numpy as np
from PIL import Image, ImageDraw

from gen_fs_mrec import Hud, srgb, WHITE

FONT_KEY = "TitanfallBold"
FONT_SUB = "ArameMono"
RING_ART = "rui/hud/crosshairs/vkp_ring"
DOT_ART = "circle"

TINT = srgb('0e0f12')

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(_ROOT, 'prebuilt', 'input_overlay')



class Overlay(Hud):
    """Hud plus design-space placement: (x, y) design units -> canvas px."""

    def __init__(self, ox, oy, scale):
        Hud.__init__(self)
        self.ox, self.oy, self.k = ox, oy, scale
        self.c_tint = self.g.color(TINT, 0.40)
        self._cargs = {}

    def carg(self, name):
        """One Color Arg node per name, however many widgets read it."""
        if name not in self._cargs:
            self._cargs[name] = self.g.arg_color(name)
        return self._cargs[name]

    def P(self, x, y):
        return self.ox + x * self.k, self.oy + y * self.k

    def norm(self, x, y):
        sx, sy = self.P(x, y)
        return [round(sx / 1920.0, 6), round(sy / 1080.0, 6)]

    def pos(self, x, y):
        sx, sy = self.P(x, y)
        return self.g.px(sx, sy)

    def box(self, x, y, w, h, anchor=None):
        return self.transform(self.pos(x, y), self.g.size(w * self.k, h * self.k), anchor)

    def glass(self, x, y, w, h, fill_arg=None, tint=None):
        """Blur + tint (+ optional press fill) on one rect."""
        tr = self.box(x, y, w, h)
        self.image(tr, self.c_blur, 0, art=self.blur)
        self.image(tr, tint or self.c_tint, 1)
        if fill_arg:
            self.image(tr, self.carg(fill_arg), 2)
        return tr

    def tag(self, x, y, w, label):
        self.glass(x, y, w, 20.0)
        g = self.g
        self.image(self.box(x + 12.0, y + 10.0, 6.0, 6.0, self.anchor_c), self.carg("pipColor"), 3, art=self.dot_art)
        st = self.style("tag", FONT_KEY, 13.0 * self.k, self.c_text)
        self.text(st, self.pos(x + 21.0, y + 10.5), anchor=g.v2(0.0, 0.5), literal=label)


# --------------------------------------------------------------------------
# fs_input_kbm
# --------------------------------------------------------------------------
KBM_KEYS = [
    # id, label, sub, x, y, w, h
    ('w', 'W', '', 45, 0, 40, 38),
    ('a', 'A', '', 0, 43, 40, 38),
    ('s', 'S', '', 45, 43, 40, 38),
    ('d', 'D', '', 90, 43, 40, 38),
    ('shift', 'SHIFT', 'SPRINT', 0, 86, 62, 38),
    ('ctrl', 'CTRL', 'CROUCH', 67, 86, 63, 38),
    ('space', 'SPACE', 'JUMP', 0, 129, 130, 38),
    ('q', 'Q', 'TAC', 142, 0, 40, 38),
    ('z', 'Z', 'ULT', 187, 0, 40, 38),
    ('e', 'E', 'USE', 142, 43, 40, 38),
    ('r', 'R', 'RELOAD', 187, 43, 40, 38),
    ('g', 'G', 'ORD', 142, 86, 40, 38),
    ('n4', '4', 'HEAL', 187, 86, 40, 38),
    ('tab', 'TAB', 'INVENTORY', 142, 129, 85, 38),
]
KBM_MOUSE = [
    # id, x, y, w, h
    ('lmb', 239, 0, 31, 52),
    ('whl', 272, 10, 11, 32),
    ('rmb', 285, 0, 30, 52),
    ('m5', 245, 66, 9, 16),
    ('m4', 245, 86, 9, 16),
]
KBM_PANEL_Y = 26.0


def build_kbm():
    h = Overlay(22.0, 614.0, 1.2)
    g = h.g
    h.tag(0.0, 0.0, 104.0, "INPUTS")
    oy = KBM_PANEL_Y

    # mouse body first so the buttons and side buttons draw over it
    h.glass(239.0, oy + 56.0, 76.0, 111.0)
    ring = h.box(283.0, oy + 118.0, 40.0, 40.0, h.anchor_c)
    h.image(ring, g.color(WHITE, 0.30), 2, art=g.asset(RING_ART))
    h.image(h.box(283.0, oy + 104.0, 1.0, 28.0, h.anchor_c), g.color(WHITE, 0.14), 2)
    h.image(h.box(283.0, oy + 118.0, 28.0, 1.0, h.anchor_c), g.color(WHITE, 0.14), 2)
    dot = h.transform(g.arg_v2("mouseDot", h.norm(283.0, oy + 118.0)), g.size(6.0 * h.k, 6.0 * h.k), h.anchor_c)
    h.image(dot, h.c_text, 4, art=h.dot_art)
    h.text(h.style("msub", FONT_SUB, 9.0 * h.k, g.color(WHITE, 0.55)), h.pos(277.0, oy + 151.0),
           anchor=h.anchor_c, literal="MOUSE")

    for kid, x, y, w, hh in KBM_MOUSE:
        h.glass(x, oy + y, w, hh, fill_arg=kid + "Fill")

    for kid, label, sub, x, y, w, hh in KBM_KEYS:
        y += oy
        h.glass(x, y, w, hh, fill_arg=kid + "Fill")
        # hold bar: the script slides its right edge along the key's bottom
        p1 = g.px(*h.P(x, y + hh - 2.0))
        p3 = g.px(*h.P(x, y + hh))
        p2 = g.arg_v2(kid + "Hold", h.norm(x, y + hh - 2.0))
        h.image(h.tripin(p1, p2, p3), h.carg("holdColor"), 3)
        ink = h.carg(kid + "Ink")
        wide = w > 45
        st = h.style("k_" + kid, FONT_KEY, (13.0 if wide else 17.0) * h.k, ink)
        # the bound key's name; the script rewrites it when the binding changes
        h.text(st, h.pos(x + w / 2.0, y + (hh / 2.0 - (5.0 if wide else 0.0))), anchor=h.anchor_c, arg=kid + "Key")
        g.args[kid + "Key"] = label
        if sub:
            st_s = h.style("s_" + kid, FONT_SUB, 7.5 * h.k, ink)
            h.text(st_s, h.pos(x + 5.0, y + hh - 8.0), anchor=g.v2(0.0, 0.5), literal=sub)

    st_l = h.style("clab", FONT_SUB, 9.0 * h.k, g.color(WHITE, 0.60))
    st_v = h.style("cval", FONT_KEY, 16.0 * h.k, h.c_text)
    for i, (label, arg) in enumerate((("KPS", "kpsText"), ("CPS", "cpsText"), ("SPEED", "spdText"))):
        x = i * 107.0
        h.glass(x, oy + 175.0, 101.0, 26.0)
        h.text(st_l, h.pos(x + 8.0, oy + 188.0), anchor=g.v2(0.0, 0.5), literal=label)
        h.text(st_v, h.pos(x + 92.0, oy + 188.0), anchor=g.v2(1.0, 0.5), arg=arg)
        g.args[arg] = "0"
    return h.save("fs_input_kbm")


# --------------------------------------------------------------------------
# fs_input_xb / fs_input_ps
# --------------------------------------------------------------------------
PAD = {
    'xb': {
        'title': "XBOX", 'trig': (("lt", "LT", 50.0), ("rt", "RT", 200.0)),
        'faces': ('y', 'x', 'b', 'a', 'view', 'menu'),
        'cap_r': 18.0,
        'images': ('lb', 'rb'),
    },
    'ps': {
        'title': "DUALSENSE", 'trig': (("lt", "L2", 38.0), ("rt", "R2", 212.0)),
        'faces': ('y', 'x', 'b', 'a', 'view', 'menu'),
        'cap_r': 10.6,
        'images': ('pad', 'lb', 'rb', 'du', 'dd', 'dl', 'dr'),
    },
}
PAD_X, PAD_Y, PAD_K = 22.0, 662.0, 0.9
PAD_TAG_Y = -26.0


def art(key):
    return json.load(open(os.path.join(ART_DIR, 'pad_art.json'), encoding='utf-8'))


def body_rects(key, max_rects=9, min_area=260.0, inset=2):
    """Greedy disjoint rects inside the traced body outline (design units).
    Blur cannot be shaped by art, so the frosted body is a few rects kept
    inside the silhouette; the dark silhouette tint carries the exact shape."""
    cs = json.load(open(os.path.join(ART_DIR, 'trace', key + '.json'), encoding='utf-8'))
    body = next(c for c in cs if c['i'] == 0)
    x0, y0, bw, _ = body['bbox']
    s = 300.0 / bw
    pts = [((p[0] - x0) * s, (p[1] - y0) * s + 20.0) for p in body['pts']]
    im = Image.new('1', (300, 222), 0)
    ImageDraw.Draw(im).polygon(pts, fill=1)
    m = np.array(im, dtype=bool)
    for _ in range(inset):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    rects = []
    while len(rects) < max_rects:
        best = (0, None)
        hist = np.zeros(m.shape[1], dtype=int)
        for y in range(m.shape[0]):
            hist = np.where(m[y], hist + 1, 0)
            stack = []
            for x in range(m.shape[1] + 1):
                hcur = hist[x] if x < m.shape[1] else 0
                start = x
                while stack and stack[-1][1] >= hcur:
                    sx, sh = stack.pop()
                    area = sh * (x - sx)
                    if area > best[0]:
                        best = (area, (sx, y - sh + 1, x - sx, sh))
                    start = sx
                stack.append((start, hcur))
        if best[0] < min_area:
            break
        x, y, w, hh = best[1]
        m[y:y + hh, x:x + w] = False
        rects.append((float(x), float(y), float(w), float(hh)))
    return rects


def build_pad(key):
    cfg = PAD[key]
    meta = art(key)
    h = Overlay(PAD_X, PAD_Y, PAD_K)
    g = h.g
    h.tag(0.0, PAD_TAG_Y, 118.0 if key == 'ps' else 86.0, cfg['title'])

    for x, y, w, hh in body_rects(key):
        h.image(h.box(x, y, w, hh), h.c_blur, 0, art=h.blur)

    def place(name, col, layer, anchor_centre=None):
        m = meta['%s_%s' % (key, name)]
        x0, y0, x1, y1 = m['rect']
        tr = h.box(x0, y0, x1 - x0, y1 - y0)
        h.image(tr, col, layer, art=g.asset(m['path']))

    place('body', g.color(TINT, 0.45), 1)

    # press fills sit under the line art
    for f in cfg['faces']:
        c = meta['%s_c_%s' % (key, f)]
        r = c['r']
        h.image(h.box(c['centre'][0], c['centre'][1], 2 * r, 2 * r, h.anchor_c), h.carg(f + "Fill"), 2, art=h.dot_art)
    for name in cfg['images']:
        place(name, h.carg(name + "Fill"), 2)
    if key == 'xb':
        d = meta['xb_dpad']
        cx, cy, R, a = d['centre'][0], d['centre'][1], d['r'], d['arm']
        L = R - a
        for name, (x, y, w, hh) in (('du', (cx - a, cy - R, 2 * a, L)), ('dd', (cx - a, cy + a, 2 * a, L)),
                                     ('dl', (cx - R, cy - a, L, 2 * a)), ('dr', (cx + a, cy - a, L, 2 * a))):
            h.image(h.box(x, y, w, hh), h.carg(name + "Fill"), 2)

    place('outline', g.color(WHITE, 0.88), 4)

    # thumb caps follow the sticks
    for side, arg in (('l', 'lsPos'), ('r', 'rsPos')):
        m = meta['%s_cap_%s' % (key, side)]
        x0, y0, x1, y1 = m['rect']
        cx, cy = m['centre']
        posArg = g.arg_v2(arg, h.norm(cx, cy))
        r = cfg['cap_r']
        fill = h.transform(posArg, g.size(2 * r * h.k, 2 * r * h.k), h.anchor_c)
        h.image(fill, h.carg(side + "3Fill"), 3, art=h.dot_art)
        # cap art is not centred on its rect in every case, so anchor by the offset
        ax = (cx - x0) / (x1 - x0)
        ay = (cy - y0) / (y1 - y0)
        cap = h.transform(posArg, g.size((x1 - x0) * h.k, (y1 - y0) * h.k), g.v2(round(ax, 4), round(ay, 4)))
        h.image(cap, g.color(WHITE, 0.88), 5, art=g.asset(m['path']))

    # analog triggers above the shoulders
    st_tr = {}
    for tid, label, tx in cfg['trig']:
        h.image(h.box(tx, 3.0, 50.0, 11.0), g.color(WHITE, 0.08), 1)
        h.image(h.box(tx, 3.0, 50.0, 1.0), g.color(WHITE, 0.55), 2)
        h.image(h.box(tx, 13.0, 50.0, 1.0), g.color(WHITE, 0.55), 2)
        p1 = g.px(*h.P(tx, 3.0))
        p3 = g.px(*h.P(tx, 14.0))
        p2 = g.arg_v2(tid + "End", h.norm(tx, 3.0))
        h.image(h.tripin(p1, p2, p3), h.carg("trigFill"), 3)
        st = h.style("t_" + tid, FONT_KEY, 10.0 * h.k, h.carg(tid + "Ink"))
        h.text(st, h.pos(tx + 25.0, 8.8), anchor=h.anchor_c, literal=label)
    return h.save("fs_input_" + key)


def images():
    """ui_image entries for build_ui_fs: the controller art this overlay loads."""
    out = []
    for name, m in art('xb').items():
        if 'uiia' in m:
            out.append({"path": m['path'], "uiia": os.path.join(ART_DIR, m['uiia']), "guid": m['guid']})
    return out


def defaults(name):
    p = os.path.join(_ROOT, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


NAMES = ["fs_input_kbm", "fs_input_xb", "fs_input_ps"]


def build_all():
    build_kbm()
    build_pad('xb')
    build_pad('ps')


if __name__ == "__main__":
    build_all()
