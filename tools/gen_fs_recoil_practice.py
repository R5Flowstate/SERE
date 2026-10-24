"""fs_recoil_practice / fs_recoil_deep: recoil practice RUIs for the S21 bridge.

  fs_recoil_practice  live HUD: a frosted card built around the weapon's spray
                      pattern (one dot per shot) with the kick the player
                      cancelled drawn over it, the spray score and grade,
                      down/side pull meters, a where-the-shots-landed box,
                      a per-phase strip (5 shots each), one coaching line and
                      the reset countdown; at the crosshair only the hit ring,
                      the last few impacts and a short cue.
  fs_recoil_deep      spray report: the same pattern chart large, stat tiles,
                      per-shot misses for both axes, the last 20 sprays and
                      two coaching lines.

Both are 1920x1080 fullscreen RUIs. Every moving mark is a script-placed vec2
arg in normalised screen space; a polyline segment is one 3-pin transform whose
third pin is a per-segment arg one line thickness off the segment normal.
Bars and bands are 3-pin quads whose pins are args. Unused slots park at
(-2,-2). Colours that change at runtime are colour args the script sets.

  python gen_fs_recoil_practice.py   -> examples/<name>/<name>.json for both
"""

import json
import os

CANVAS_W, CANVAS_H = 1920.0, 1080.0
FONT = "TitanfallBold"
DOT_ART = "circle"
RING_ART = "rui/hud/crosshairs/vkp_ring"

HUD_SHOTS = 36
HUD_LABELS = 8
HUD_TAIL = 4
DEEP_SHOTS = 30
DEEP_LABELS = 7
PHASES = 6
TREND = 20
TILES = 4


def srgb(hexcode):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


BLUE = srgb('3db2ff')
ORANGE = srgb('ff9a3c')
WHITE = (1.0, 1.0, 1.0)
CARD = srgb('0c0e12')
TITLE = srgb('f2f4f6')
SUB = srgb('b8bec5')
DIM = srgb('8c939b')
GHOST = srgb('c9cdd2')


class Graph:
    def __init__(self):
        self.nodes, self.links = [], []
        self._id = 0
        self._y = 0
        self.widgets = 0
        self.transforms = 3

    def nid(self):
        self._id += 1
        return self._id

    def node(self, name, category, **kw):
        n = {"Name": name, "Category": category, "PosX": float(kw.pop("x", -1500)),
             "PosY": float(kw.pop("y", self._y)), "Id": self.nid()}
        n.update(kw)
        self.nodes.append(n)
        self._y += 40
        return n["Id"]

    def link(self, ln, lp, rn, rp):
        self.links.append({"LeftNode": ln, "LeftPin": lp, "RightNode": rn, "RightPin": rp})

    def fconst(self, v, mn=0.0, mx=2000.0):
        return self.node("Float Constant", "Constant", Min=mn, Max=mx, Value=float(v))

    def v2(self, vx, vy):
        return self.node("Vector2 Constant", "Constant", Min=-2.0, Max=2.0,
                         Value_X=float(vx), Value_Y=float(vy))

    def px(self, x, y):
        return self.v2(round(x / CANVAS_W, 6), round(y / CANVAS_H, 6))

    def size(self, w, h):
        return self.node("Size Constant", "Constant", Min=0.0, Max=4000.0,
                         Value_0=float(w), Value_1=0.0, Value_2=0.0, Value_3=float(h))

    def color(self, rgb, a=1.0):
        return self.node("Color Constant", "Constant", Value_Red=float(rgb[0]),
                         Value_Green=float(rgb[1]), Value_Blue=float(rgb[2]), Value_Alpha=float(a))

    def asset(self, name):
        return self.node("Asset Constant", "Constant", AssetName=name)


class Builder:
    def __init__(self):
        g = self.g = Graph()
        self.anchor_c = g.v2(0.5, 0.5)
        self.anchor_tl = g.v2(0.0, 0.0)
        self.anchor_tr = g.v2(1.0, 0.0)
        self.anchor_tc = g.v2(0.5, 0.0)
        self.root = g.node("Transform 2", "Transform")
        g.link(self.anchor_c, "Value", self.root, "Val_0")
        g.link(self.anchor_c, "Value", self.root, "Val_3")
        g.link(g.size(CANVAS_W, CANVAS_H), "Value", self.root, "Size")
        self.white = g.asset("white")
        self.dot_art = g.asset(DOT_ART)
        self.ring_art = g.asset(RING_ART)
        self.pt_x = g.v2(1.0, 0.0)
        self.pt_y = g.v2(0.0, 1.0)
        self.tr_zero = g.v2(0.0, 0.0)
        self.tr_half = g.v2(0.0, 0.5)
        self.sz_pin = g.size(16.0, 16.0)
        self.styles = {}
        self.args = {}

    def _arg(self, name, kind):
        assert name not in self.args, "duplicate arg " + name
        self.args[name] = kind

    def v2arg(self, name):
        self._arg(name, "v2")
        return self.g.node("Vector2 Arg", "Argument", ArgName=name)

    def carg(self, name):
        self._arg(name, "color")
        return self.g.node("Color Arg", "Argument", ArgName=name)

    def style(self, key, size, col):
        g = self.g
        if key not in self.styles:
            s = g.node("Text Style", "Text Render", FontName=FONT)
            g.link(g.fconst(size, 0, 200), "Value", s, "Size")
            g.link(col, "Value", s, "mainColor")
            self.styles[key] = s
        return self.styles[key]

    def image(self, tr, col, layer, art):
        g = self.g
        img = g.node("Render Image Image Mask", "Image Render", Layer=layer)
        g.link(art, "Value", img, "Main Asset")
        g.link(col, "Value", img, "Main Color")
        g.link(tr, "Out", img, "Transform")
        g.widgets += 1
        return img

    def transform(self, pos_id, size_id, anchor=None):
        g = self.g
        tr = g.node("Transform 2", "Transform")
        g.link(self.root, "Out", tr, "Parent")
        g.link(pos_id, "Value", tr, "Val_0")
        g.link(anchor or self.anchor_tl, "Value", tr, "Val_3")
        g.link(size_id, "Value", tr, "Size")
        g.transforms += 1
        return tr

    def rect(self, x, y, w, h, col, layer, art=None, anchor=None):
        g = self.g
        return self.image(self.transform(g.px(x, y), g.size(w, h), anchor), col, layer, art or self.white)

    def tripin(self, p1, p2, p3, translate):
        g = self.g
        tr = g.node("3 Pin Transform", "Transform")
        for pin, pos in (("1", p1), ("2", p2), ("3", p3)):
            g.link(self.root, "Out", tr, "Pin %s Parent" % pin)
            g.link(pos, "Value", tr, "Pin %s Position" % pin)
        g.link(translate, "Value", tr, "Translate")
        g.link(self.pt_x, "Value", tr, "Point 1")
        g.link(self.pt_y, "Value", tr, "Point 2")
        g.link(self.sz_pin, "Value", tr, "Size")
        g.transforms += 1
        return tr

    def mark(self, arg_name, col, size_px, layer, art):
        pos = self.v2arg(arg_name)
        self.image(self.transform(pos, self.g.size(size_px, size_px), self.anchor_c), col, layer, art)
        return pos

    # A quad with all three pins script-placed: top-left, top-right, bottom-left.
    def quad(self, prefix, col, layer):
        tl, tr_, bl = self.v2arg(prefix + "TL"), self.v2arg(prefix + "TR"), self.v2arg(prefix + "BL")
        self.image(self.tripin(tl, tr_, bl, self.tr_zero), col, layer, self.white)

    # A fixed-size rect whose top-left corner is an arg.
    def slide(self, arg_name, w, h, col, layer):
        self.image(self.transform(self.v2arg(arg_name), self.g.size(w, h)), col, layer, self.white)

    def _text(self, txt, style_id, pos, layer, anchor):
        g = self.g
        ts = g.node("Text Size", "Text Render")
        g.link(txt, "Value", ts, "text")
        g.link(style_id, "Style", ts, "Style_0")
        tr = g.node("Transform 2", "Transform")
        g.link(self.root, "Out", tr, "Parent")
        g.link(pos, "Value", tr, "Val_0")
        g.link(anchor or self.anchor_tl, "Value", tr, "Val_3")
        g.link(ts, "Size", tr, "Size")
        tn = g.node("Text Render", "Text Render", Layer=layer)
        g.link(ts, "Text Data", tn, "Data")
        g.link(tr, "Out", tn, "Parent")
        g.widgets += 1
        g.transforms += 1

    def text(self, arg_name, style_id, x, y, layer=8, anchor=None):
        self._arg(arg_name, "string")
        txt = self.g.node("String Arg", "Argument", ArgName=arg_name)
        self._text(txt, style_id, self.g.px(x, y), layer, anchor)

    def label(self, literal, style_id, x, y, layer=8, anchor=None):
        txt = self.g.node("String Constant", "Constant", Value=literal)
        self._text(txt, style_id, self.g.px(x, y), layer, anchor)

    # Text whose position is an arg as well as its string.
    def float_text(self, arg_name, style_id, layer=8, anchor=None):
        self._arg(arg_name, "string")
        txt = self.g.node("String Arg", "Argument", ArgName=arg_name)
        self._text(txt, style_id, self.v2arg(arg_name + "Pos"), layer, anchor)

    # A polyline drawn as segments only: n point args, n-1 normal args.
    def polyline(self, prefix, n, col, layer):
        pts = [self.v2arg("%s%02d" % (prefix, i)) for i in range(n)]
        for i in range(n - 1):
            perp = self.v2arg("%sn%02d" % (prefix, i))
            self.image(self.tripin(pts[i], pts[i + 1], perp, self.tr_half), col, layer, self.white)

    def card(self, cx, cy, cw, ch):
        g = self.g
        blur = g.node("Screen Blur", "Constant")
        self.rect(cx, cy, cw, ch, self.carg("blurColor"), 0, art=blur)
        self.rect(cx, cy, cw, ch, g.color(CARD, 0.84), 1)
        rule = g.color(WHITE, 0.10)
        self.rect(cx, cy, cw, 1.0, rule, 2)
        self.rect(cx, cy, 1.0, ch, rule, 2)
        self.rect(cx + cw - 1.0, cy, 1.0, ch, rule, 2)
        self.rect(cx, cy + ch - 1.0, cw, 1.0, rule, 2)
        return rule

    def defaults(self):
        d = {}
        for name, kind in self.args.items():
            if kind == "v2":
                d[name] = [-2, -2]
            elif kind == "string":
                d[name] = ""
        return d

    def check(self, name):
        g = self.g
        assert g.widgets <= 220 and g.transforms <= 243, "%s over the engine cap (%d widgets, %d transforms)" % (
            name, g.widgets, g.transforms)

    def write(self, name):
        g = self.g
        self.check(name)
        out = {"Nodes": g.nodes, "Links": g.links, "RuiWidth": CANVAS_W, "RuiHeight": CANVAS_H}
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        dest_dir = os.path.join(root, "examples", name)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, name + ".json")
        with open(dest, "wb") as f:
            f.write(json.dumps(out, indent=2).encode("utf-8"))
        print("%s: nodes=%d links=%d args=%d widgets=%d transforms=%d -> %s"
              % (name, len(g.nodes), len(g.links), len(self.args), g.widgets, g.transforms, dest))


def meter_block(b, key, x, y, w, st_name, st_value):
    """Pull meter: name + value line, a 0-150% track with the 100% tick, a verdict."""
    g = b.g
    b.text(key + "Name", st_name, x, y)
    b.text(key + "Value", st_value, x + w, y, anchor=b.anchor_tr)
    b.rect(x, y + 24.0, w, 6.0, g.color(WHITE, 0.10), 2)
    end = b.v2arg(key + "End")
    b.image(b.tripin(g.px(x, y + 24.0), end, g.px(x, y + 30.0), b.tr_zero), b.carg(key + "Fill"), 3, b.white)
    b.rect(x + w * (1.0 / 1.5) - 1.0, y + 21.0, 2.0, 12.0, g.color(TITLE, 0.9), 4)
    b.text(key + "Verdict", b.style(key + "Verdict", 16, b.carg(key + "VerdictColor")), x, y + 36.0)


# ---- live HUD ---------------------------------------------------------------
# Card-local layout; cl_recoil_practice.gnut mirrors the absolute numbers.
HUD_CX, HUD_CY, HUD_CW, HUD_CH = 1468.0, 214.0, 420.0, 640.0
HUD_PAD = 20.0
HUD_CHART = (HUD_CX + 20.0, HUD_CY + 112.0, 196.0, 316.0)
HUD_STATS_X = HUD_CX + 232.0
HUD_STATS_W = 168.0
HUD_IMPACT = (HUD_STATS_X, HUD_CY + 350.0, HUD_STATS_W, 112.0)
HUD_CELLS_Y = HUD_CY + 496.0
HUD_CELL_W = 60.0
HUD_CELL_GAP = 4.0
HUD_CELL_H = 44.0
HUD_RESET = (HUD_CX + 20.0, HUD_CY + 632.0, 380.0, 4.0)


def build_hud():
    b = Builder()
    g = b.g
    CX, CY, CW, PAD = HUD_CX, HUD_CY, HUD_CW, HUD_PAD
    rule = b.card(CX, CY, CW, HUD_CH)

    st_title = b.style("title", 28, g.color(TITLE))
    st_sub = b.style("sub", 22, g.color(SUB))
    st_meta = b.style("meta", 18, g.color(DIM))
    st_small = b.style("small", 15, g.color(DIM))
    st_value = b.style("value", 18, g.color(TITLE))
    st_name = b.style("name", 18, g.color(SUB))
    st_tick = b.style("tick", 13, g.color(SUB))

    # Header.
    b.label("RECOIL PRACTICE", st_title, CX + PAD, CY + 14.0)
    b.text("weaponLine", st_sub, CX + PAD, CY + 46.0)
    b.text("sprayText", st_meta, CX + CW - PAD, CY + 16.0, anchor=b.anchor_tr)
    b.text("bestText", st_meta, CX + CW - PAD, CY + 42.0, anchor=b.anchor_tr)
    b.rect(CX, CY + 78.0, CW, 1.0, rule, 2)

    # Pattern chart: weapon kick as dots, the kick the player cancelled as a line.
    x0, y0, w, h = HUD_CHART
    b.label("SPRAY PATTERN", st_small, x0, CY + 90.0)
    b.text("chartCount", st_small, x0 + w, CY + 90.0, anchor=b.anchor_tr)
    b.rect(x0, y0, w, h, g.color(WHITE, 0.03), 2)
    b.rect(x0 + w / 2.0, y0 + 8.0, 1.0, h - 16.0, g.color(WHITE, 0.08), 3)
    b.quad("weak", g.color(ORANGE, 0.12), 3)
    b.mark("originPos", g.color(WHITE, 0.55), 14.0, 4, b.ring_art)
    for i in range(HUD_SHOTS):
        b.mark("pat%02d" % i, g.color(GHOST, 0.62), 7.0, 5, b.dot_art)
    for i in range(HUD_LABELS):
        b.float_text("patLbl%d" % i, st_tick, layer=6, anchor=b.anchor_c)
    b.polyline("pull", HUD_SHOTS, g.color(BLUE), 7)
    b.mark("pullHead", g.color(BLUE), 9.0, 8, b.dot_art)
    ly = y0 + h + 10.0
    b.rect(x0 + 4.0, ly + 6.0, 7.0, 7.0, g.color(GHOST, 0.62), 4, art=b.dot_art, anchor=b.anchor_c)
    b.label("WEAPON KICK", st_small, x0 + 12.0, ly)
    b.rect(x0 + 98.0, ly + 5.0, 14.0, 3.0, g.color(BLUE), 4)
    b.label("YOU CANCELLED", st_small, x0 + 116.0, ly)

    # Score.
    SX, SW = HUD_STATS_X, HUD_STATS_W
    b.text("scoreLabel", st_small, SX, CY + 90.0)
    b.text("scoreText", b.style("score", 72, b.carg("scoreColor")), SX, CY + 104.0)
    b.rect(SX + SW - 44.0, CY + 116.0, 44.0, 44.0, b.carg("gradeBg"), 3)
    b.text("gradeText", b.style("grade", 26, b.carg("gradeColor")), SX + SW - 22.0, CY + 138.0, anchor=b.anchor_c)
    b.text("scoreSub", st_small, SX, CY + 180.0)

    meter_block(b, "v", SX, CY + 206.0, SW, st_name, st_value)
    meter_block(b, "h", SX, CY + 266.0, SW, st_name, st_value)

    # Where the shots landed around the aim point; the ring is the hit zone.
    ix, iy, iw, ih = HUD_IMPACT
    b.label("WHERE SHOTS LANDED", st_small, ix, CY + 330.0)
    b.text("onTargetText", st_small, ix + iw, CY + 330.0, anchor=b.anchor_tr)
    b.rect(ix, iy, iw, ih, g.color(WHITE, 0.03), 2)
    b.rect(ix + iw / 2.0, iy, 1.0, ih, g.color(WHITE, 0.07), 3)
    b.rect(ix, iy + ih / 2.0, iw, 1.0, g.color(WHITE, 0.07), 3)
    b.rect(ix + iw / 2.0, iy + ih / 2.0, 48.0, 48.0, g.color(WHITE, 0.45), 3, art=b.ring_art, anchor=b.anchor_c)
    for i in range(HUD_SHOTS):
        pos = b.v2arg("imp%02d" % i)
        b.image(b.transform(pos, g.size(5.0, 5.0), b.anchor_c), b.carg("impc%02d" % i), 5, b.dot_art)

    # Per-phase strip.
    b.label("BY PHASE", st_small, CX + PAD, CY + 476.0)
    st_cell = b.style("cell", 20, g.color(TITLE))
    for k in range(PHASES):
        x = CX + PAD + k * (HUD_CELL_W + HUD_CELL_GAP)
        b.rect(x, HUD_CELLS_Y, HUD_CELL_W, HUD_CELL_H, b.carg("cellc%d" % k), 3)
        b.text("cellVal%d" % k, st_cell, x + HUD_CELL_W / 2.0, HUD_CELLS_Y + 6.0, anchor=b.anchor_tc)
        b.text("cellRange%d" % k, st_tick, x + HUD_CELL_W / 2.0, HUD_CELLS_Y + 28.0, anchor=b.anchor_tc)
    edge = g.color(ORANGE)
    b.slide("weakCellT", HUD_CELL_W + 4.0, 2.0, edge, 4)
    b.slide("weakCellB", HUD_CELL_W + 4.0, 2.0, edge, 4)
    b.slide("weakCellL", 2.0, HUD_CELL_H, edge, 4)
    b.slide("weakCellR", 2.0, HUD_CELL_H, edge, 4)

    # Coaching line.
    b.text("coachWhere", st_meta, CX + PAD, CY + 550.0)
    b.text("coachTip", b.style("tip", 20, g.color(ORANGE)), CX + PAD, CY + 572.0)

    # Footer: shot count and the reset countdown.
    rx, ry, rw, rh = HUD_RESET
    b.rect(CX, CY + 600.0, CW, 1.0, rule, 2)
    b.text("shotText", st_value, CX + PAD, CY + 608.0)
    b.text("resetText", st_meta, CX + CW - PAD, CY + 608.0, anchor=b.anchor_tr)
    b.rect(rx, ry, rw, rh, g.color(WHITE, 0.10), 2)
    end = b.v2arg("resetEnd")
    b.image(b.tripin(g.px(rx, ry), end, g.px(rx, ry + rh), b.tr_zero), b.carg("resetColor"), 3, b.white)

    # Crosshair: hit ring, the last few impacts, one short cue.
    tl, tr_, bl = b.v2arg("hitTL"), b.v2arg("hitTR"), b.v2arg("hitBL")
    b.image(b.tripin(tl, tr_, bl, b.tr_zero), g.color(WHITE, 0.30), 2, b.ring_art)
    for i in range(HUD_TAIL):
        b.mark("tail%d" % i, g.color(BLUE, 0.35 + 0.65 * i / (HUD_TAIL - 1)), 6.0 if i < HUD_TAIL - 1 else 9.0, 6, b.dot_art)
    b.float_text("cue", b.style("cue", 18, g.color(ORANGE)), layer=9)
    return b


# ---- spray report -----------------------------------------------------------
DEEP_CX, DEEP_CY, DEEP_CW, DEEP_CH = 300.0, 160.0, 1120.0, 760.0
DEEP_PAD = 32.0
DEEP_CHART = (DEEP_CX + 32.0, DEEP_CY + 142.0, 360.0, 560.0)
DEEP_RX = DEEP_CX + 424.0
DEEP_RW = 664.0
DEEP_TILE_Y = DEEP_CY + 120.0
DEEP_TILE_W = 160.0
DEEP_STRIP_X = DEEP_RX + 64.0
DEEP_STRIP_W = 600.0
DEEP_STRIP_Y = (DEEP_CY + 240.0, DEEP_CY + 334.0)
DEEP_STRIP_H = 84.0
DEEP_TREND = (DEEP_RX, DEEP_CY + 478.0, DEEP_RW, 120.0)


def build_deep():
    b = Builder()
    g = b.g
    CX, CY, CW, PAD = DEEP_CX, DEEP_CY, DEEP_CW, DEEP_PAD
    rule = b.card(CX, CY, CW, DEEP_CH)

    st_title = b.style("title", 32, g.color(TITLE))
    st_sub = b.style("sub", 20, g.color(SUB))
    st_small = b.style("small", 15, g.color(DIM))
    st_tick = b.style("tick", 13, g.color(SUB))
    st_value = b.style("value", 30, g.color(TITLE))
    st_tip = b.style("tip", 20, g.color(ORANGE))

    # Header.
    b.label("SPRAY REPORT", st_title, CX + PAD, CY + 24.0)
    b.text("subtitle", st_sub, CX + PAD, CY + 64.0)
    b.label("RECOIL CONTROL", st_small, CX + CW - PAD - 56.0, CY + 22.0, anchor=b.anchor_tr)
    b.text("scoreText", b.style("score", 56, b.carg("scoreColor")), CX + CW - PAD - 56.0, CY + 40.0, anchor=b.anchor_tr)
    b.rect(CX + CW - PAD - 44.0, CY + 44.0, 44.0, 44.0, b.carg("gradeBg"), 3)
    b.text("gradeText", b.style("grade", 26, b.carg("gradeColor")), CX + CW - PAD - 22.0, CY + 66.0, anchor=b.anchor_c)
    b.rect(CX, CY + 104.0, CW, 1.0, rule, 2)

    # Pattern vs pull, large.
    x0, y0, w, h = DEEP_CHART
    b.label("PATTERN VS YOUR PULL", st_small, x0, CY + 120.0)
    b.label("1 DOT = 1 SHOT", st_small, x0 + w, CY + 120.0, anchor=b.anchor_tr)
    b.rect(x0, y0, w, h, g.color(WHITE, 0.03), 2)
    b.rect(x0 + w / 2.0, y0 + 10.0, 1.0, h - 20.0, g.color(WHITE, 0.08), 3)
    b.quad("weak", g.color(ORANGE, 0.10), 3)
    b.mark("originPos", g.color(WHITE, 0.55), 18.0, 4, b.ring_art)
    for i in range(DEEP_SHOTS):
        b.mark("pat%02d" % i, g.color(GHOST, 0.62), 9.0, 5, b.dot_art)
    for i in range(DEEP_LABELS):
        b.float_text("patLbl%d" % i, st_tick, layer=6, anchor=b.anchor_c)
    b.polyline("pull", DEEP_SHOTS, g.color(BLUE), 7)
    ly = y0 + h + 10.0
    b.rect(x0 + 4.0, ly + 7.0, 9.0, 9.0, g.color(GHOST, 0.62), 4, art=b.dot_art, anchor=b.anchor_c)
    b.label("WEAPON KICK", st_small, x0 + 14.0, ly)
    b.rect(x0 + 120.0, ly + 6.0, 16.0, 3.0, g.color(BLUE), 4)
    b.label("KICK YOU CANCELLED", st_small, x0 + 142.0, ly)

    # Stat tiles.
    for k in range(TILES):
        x = DEEP_RX + k * (DEEP_TILE_W + 8.0)
        b.rect(x, DEEP_TILE_Y, DEEP_TILE_W, 78.0, g.color(WHITE, 0.04), 2)
        b.text("tileName%d" % k, st_small, x + 12.0, DEEP_TILE_Y + 8.0)
        b.text("tileValue%d" % k, st_value, x + 12.0, DEEP_TILE_Y + 26.0)
        b.text("tileNote%d" % k, b.style("note%d" % k, 14, b.carg("tileNoteColor%d" % k)), x + 12.0, DEEP_TILE_Y + 58.0)

    # Per-shot misses, one strip per axis: a dot per shot off the zero line.
    b.label("SHOT BY SHOT MISS", st_small, DEEP_RX, CY + 218.0)
    b.label("ABOVE THE LINE = SHOT WENT HIGH / RIGHT", st_small, DEEP_RX + DEEP_RW, CY + 218.0, anchor=b.anchor_tr)
    for s, (key, name) in enumerate((("bv", "UP/DOWN"), ("bh", "SIDE"))):
        y = DEEP_STRIP_Y[s]
        b.label(name, st_tick, DEEP_RX, y + DEEP_STRIP_H / 2.0 - 7.0)
        b.rect(DEEP_STRIP_X, y, DEEP_STRIP_W, DEEP_STRIP_H, g.color(WHITE, 0.03), 2)
        b.rect(DEEP_STRIP_X, y + DEEP_STRIP_H / 2.0, DEEP_STRIP_W, 1.0, g.color(WHITE, 0.18), 3)
        for i in range(DEEP_SHOTS):
            pos = b.v2arg("%s%02d" % (key, i))
            b.image(b.transform(pos, g.size(8.0, 8.0), b.anchor_c), b.carg("%sc%02d" % (key, i)), 4, b.dot_art)
    for k in range(PHASES):
        b.text("phaseName%d" % k, b.style("phase%d" % k, 13, b.carg("phaseColor%d" % k)),
               DEEP_STRIP_X + (k + 0.5) * DEEP_STRIP_W / PHASES, DEEP_STRIP_Y[1] + DEEP_STRIP_H + 6.0,
               anchor=b.anchor_tc)

    # Last 20 sprays.
    tx, ty, tw, th = DEEP_TREND
    b.label("LAST 20 SPRAYS", st_small, tx, CY + 456.0)
    b.text("trendBestText", st_small, tx + tw, CY + 456.0, anchor=b.anchor_tr)
    b.rect(tx, ty, tw, th, g.color(WHITE, 0.03), 2)
    b.slide("trendBestPos", tw, 1.5, g.color(srgb('e8c35a'), 0.8), 3)
    b.polyline("trend", TREND, g.color(BLUE), 4)
    b.mark("trendLast", g.color(WHITE), 10.0, 5, b.dot_art)

    # Coaching.
    b.rect(DEEP_RX, CY + 618.0, DEEP_RW, 72.0, g.color(ORANGE, 0.08), 2)
    b.text("tip0", st_tip, DEEP_RX + 14.0, CY + 628.0)
    b.text("tip1", st_tip, DEEP_RX + 14.0, CY + 656.0)
    return b


BUILDERS = {"fs_recoil_practice": build_hud, "fs_recoil_deep": build_deep}


def defaults(name):
    return BUILDERS[name]().defaults()


if __name__ == "__main__":
    for name, fn in BUILDERS.items():
        fn().write(name)
