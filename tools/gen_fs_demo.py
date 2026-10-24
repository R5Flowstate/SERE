"""Replay player HUD for the S21 bridge: three 1920x1080 RUIs from one module.

  fs_demo_overlay   the transport bar: chapter line + legend, timeline
                    (segments, moment marks, camera keys, path span, playhead),
                    transport buttons, clock, speed / camera / action / HUD
                    groups; the moments popup above the player card
  fs_demo_info      replay tag (top left), player buttons (top right), the
                    toast, and the watched player card (left, above the bar)
  fs_demo_campanel  free camera panel (right): roll / FOV / focus sliders,
                    sharp depth, camera path table and its buttons

One RUI holds at most 220 widgets, so the HUD is split three ways; all three
share the 1920x1080 frame, so every position below is a design pixel.
Anything the script moves or recolours is an arg; repeated slots park
off-screen until placed. Blur needs the POSTEFFECTS stage.

  py -3 gen_fs_demo.py   -> examples/<name>/<name>.json for each RUI
"""

from gen_fs_mrec import Hud, srgb, FONT_CAPS, FONT_BODY, WHITE

ACCENT = srgb('3dda8a')
TEXT = srgb('e9f1ec')
SUB = srgb('c3d0c8')
MUTED = srgb('9fb0a6')
DIM = srgb('7d8c84')
INK = srgb('0b0f0d')
PANEL = srgb('0a0e0c')
FONT_SCALE = {FONT_CAPS: 1.25, FONT_BODY: 1.6}
LEGEND_DROP = 0.0
# a text box hangs below its glyphs; anchors move up by this share of the box height
TEXT_LIFT = {FONT_CAPS: 0.13, FONT_BODY: 0.08}
BLUE = srgb('5cc4fa')
DEATH = srgb('e56b79')
DEATH_T = srgb('f19aa4')
RING = srgb('b79cf0')
KNOCK = srgb('e0c25a')

# transport bar
BAR_X, BAR_Y, BAR_W, BAR_H = 32.0, 884.0, 1856.0, 168.0
ROW1_Y = 911.0
TRACK_X, TRACK_Y, TRACK_W, TRACK_H = 56.0, 956.0, 1792.0, 6.0
TRACK_CY = 959.0
ROW3_Y = 1012.0
BTN_Y, BTN_H = 990.0, 44.0

MARKS = 24
SEGMENTS = 8
KEYS = 12
POP_ROWS = 8
POP_X, POP_Y, POP_W = 32.0, 484.0, 420.0
POP_ROW_H = 36.0
POP_H = 20.0 + POP_ROWS * POP_ROW_H

# right-aligned groups on row 3, (name, [button widths]), right to left gap 12
SPEED_W = [52.0] * 5
CAM_W = [134.0, 136.0, 128.0]
ACT_W = [100.0, 112.0, 104.0]
HUD_W = [120.0, 108.0, 84.0]
GROUP_PAD, SEG_GAP, ACT_GAP, GROUP_GAP = 3.0, 2.0, 6.0, 12.0

# info
POV_SLOTS = 6
POV_W, POV_H = 236.0, 56.0
CARD_X, CARD_Y, CARD_W, CARD_H = 32.0, 808.0, 674.0, 60.0
SHIELD_CELLS = 5

# camera panel
CP_X, CP_Y, CP_W, CP_H = 1488.0, 110.0, 400.0, 720.0
CP_L, CP_R = 1508.0, 1868.0
SL_Y = [175.0, 263.0, 351.0]
SL_BTN = [(1812.0, 56.0), (1808.0, 60.0), (1820.0, 48.0)]
SL_TRACK_W = 360.0
RANGE_TRACK_X, RANGE_TRACK_W, RANGE_Y = 1598.0, 206.0, 410.0
TABLE_Y, TABLE_ROWS, ROW_H = 500.0, 4, 40.0
COLS = [1520.0, 1554.0, 1624.0, 1716.0, 1780.0]
KBTN_Y, KBTN_W, KBTN_H = 700.0, 84.0, 58.0
PATH_Y, PATH_H = 768.0, 44.0


def group_layout():
    """x of every button in the right-aligned row 3 groups; shared with the script."""
    out = {}
    right = BAR_X + BAR_W - 24.0

    def seg_group(name, widths):
        nonlocal right
        w = GROUP_PAD * 2 + sum(widths) + SEG_GAP * (len(widths) - 1)
        x0 = right - w
        out[name] = (x0, w, [])
        x = x0 + GROUP_PAD
        for bw in widths:
            out[name][2].append((x, bw))
            x += bw + SEG_GAP
        right = x0 - GROUP_GAP

    seg_group("hud", HUD_W)
    w = sum(ACT_W) + ACT_GAP * (len(ACT_W) - 1)
    x0 = right - w
    out["act"] = (x0, w, [])
    x = x0
    for bw in ACT_W:
        out["act"][2].append((x, bw))
        x += bw + ACT_GAP
    right = x0 - GROUP_GAP
    seg_group("cam", CAM_W)
    seg_group("speed", SPEED_W)
    return out


# --------------------------------------------------------------------------
# helpers on top of gen_fs_mrec.Hud
# --------------------------------------------------------------------------
class Kit:
    def __init__(self):
        self.h = Hud()
        self.g = self.h.g
        g = self.g
        self.left = g.v2(0.0, 0.5)
        self.right = g.v2(1.0, 0.5)
        self.c = self.h.anchor_c
        self.tl = self.h.anchor_tl
        self._anchor_xy = {self.left: (0.0, 0.5), self.right: (1.0, 0.5), self.c: (0.5, 0.5), self.tl: (0.0, 0.0)}
        self._style_font = {}
        self._lifted = {}
        self._tr_font = {}

    def col(self, rgb, a=1.0):
        return self.g.color(rgb, a)

    def arg_col(self, name):
        return self.g.arg_color(name)

    def tr(self, pos, w, hh, anchor=None, parent=None):
        return self.h.transform(pos, self.g.size(w, hh), anchor or self.tl, parent)

    def img(self, tr, col, layer, art=None):
        return self.h.image(tr, col, layer, art=art)

    def rect(self, x, y, w, hh, col, layer, art=None):
        return self.img(self.tr(self.g.px(x, y), w, hh), col, layer, art)

    def border(self, x, y, w, hh, col, layer):
        self.rect(x, y, w, 1.0, col, layer)
        self.rect(x, y + hh - 1.0, w, 1.0, col, layer)
        self.rect(x, y, 1.0, hh, col, layer)
        self.rect(x + w - 1.0, y, 1.0, hh, col, layer)

    def panel(self, x, y, w, hh, fill_a, edge_a=0.10, layer=0):
        self.rect(x, y, w, hh, self.h.c_blur, layer, art=self.h.blur)
        self.rect(x, y, w, hh, self.col(PANEL, fill_a), layer + 1)
        self.border(x, y, w, hh, self.col(WHITE, edge_a), layer + 2)

    def dot(self, pos, d, col, layer, parent=None, anchor=None):
        return self.img(self.tr(pos, d, d, anchor or self.c, parent), col, layer, art=self.h.dot_art)

    def style(self, key, font, size, col):
        # sizes below are the design's CSS px; the engine faces draw smaller per unit
        st = self.h.style(key, font, round(size * FONT_SCALE[font], 1), col)
        self._style_font[st] = font
        return st

    def lifted(self, anchor, font):
        ax, ay = self._anchor_xy[anchor]
        key = (ax, ay, font)
        if key not in self._lifted:
            self._lifted[key] = self.g.v2(ax, round(ay + TEXT_LIFT[font], 4))
        return self._lifted[key]

    def text(self, st, pos, anchor=None, arg=None, literal=None, layer=10, parent=None):
        """A text widget; returns its transform so others can pin to its edges."""
        g = self.g
        if literal is not None:
            txt = g.node("String Constant", "Constant", Value=literal)
        else:
            txt = g.arg_str(arg)
        ts = g.node("Text Size", "Text Render")
        g.link(txt, "Value", ts, "text")
        g.link(st, "Style", ts, "Style_0")
        tr = g.node("Transform 2", "Transform")
        g.link(parent or self.h.ROOT, "Out", tr, "Parent")
        g.link(pos, "Value", tr, "Val_0")
        g.link(self.lifted(anchor or self.tl, self._style_font[st]), "Value", tr, "Val_3")
        g.link(ts, "Size", tr, "Size")
        tn = g.node("Text Render", "Text Render", Layer=layer)
        g.link(ts, "Text Data", tn, "Data")
        g.link(tr, "Out", tn, "Parent")
        g.widgets += 1
        g.transforms += 1
        self._tr_font[tr] = self._style_font[st]
        return tr

    def edge(self, parent, x):
        """A point on `parent`'s edge at its glyph line when it is a text."""
        f = self._tr_font.get(parent)
        return self.g.v2(x, round(0.5 + TEXT_LIFT[f], 4)) if f else (self.right if x else self.left)

    def after(self, parent, w, hh=2.0):
        """A spacer w px wide past the right edge of `parent`, centred on its glyph line."""
        return self.tr(self.edge(parent, 1.0), w, hh, self.left, parent)

    def before(self, parent, w, hh=2.0):
        return self.tr(self.edge(parent, 0.0), w, hh, self.right, parent)

    def rotated(self, base, w, hh, turns=0.125):
        g = self.g
        rc = g.node("Rotate Transform", "Transform")
        g.link(base, "Out", rc, "Parent")
        g.link(g.size(w, hh), "Value", rc, "Size")
        g.link(self.c, "Value", rc, "Rotation Origin")
        g.link(g.fconst(turns, -1.0, 1.0), "Value", rc, "Rotation")
        g.transforms += 1
        return rc

    def diamond(self, pos, d, col, layer, parent=None, anchor=None):
        base = self.tr(pos, d, d, anchor or self.c, parent)
        rot = self.rotated(base, d, d)
        self.img(rot, col, layer)
        return rot

    def pinquad(self, pins, col, layer, art=None):
        """Quad from three (parent, normalised pos) pins: TL, TR, BL."""
        g = self.g
        tr = g.node("3 Pin Transform", "Transform")
        for i, (parent, pos) in enumerate(pins, 1):
            g.link(parent, "Out", tr, "Pin %d Parent" % i)
            g.link(pos, "Value", tr, "Pin %d Position" % i)
        g.link(self.h.tr_zero, "Value", tr, "Translate")
        g.link(self.h.pt_x, "Value", tr, "Point 1")
        g.link(self.h.pt_y, "Value", tr, "Point 2")
        g.link(self.h.sz_pin, "Value", tr, "Size")
        g.transforms += 1
        return self.img(tr, col, layer, art)

    def quad_args(self, prefix, col, layer):
        g = self.g
        return self.h.quad(g.arg_v2(prefix + "A"), g.arg_v2(prefix + "B"), g.arg_v2(prefix + "C"), col, layer)


# --------------------------------------------------------------------------
# fs_demo_overlay: the transport bar
# --------------------------------------------------------------------------
def build_overlay():
    k = Kit()
    g = k.g
    px = g.px

    k.panel(BAR_X, BAR_Y, BAR_W, BAR_H, 0.88)

    # row 1: chapter + latest event, legend on the right
    st_chap = k.style("chap", FONT_CAPS, 16, k.col(SUB))
    st_evt = k.style("evt", FONT_BODY, 15, k.col(DIM))
    chap = k.text(st_chap, px(56.0, ROW1_Y), k.left, arg="chapterText")
    k.text(st_evt, k.right, k.left, arg="eventText", parent=k.after(chap, 14.0))

    st_leg = k.style("leg", FONT_BODY, 13, k.col(MUTED))
    legend = [("legCam", BLUE, "diamond"), ("legRing", RING, "bar"), ("legDeath", DEATH, "bar"),
              ("legKnock", KNOCK, "bar"), ("legKill", ACCENT, "bar")]
    anchor_tr = None
    for i, (arg, rgb, shape) in enumerate(legend):
        if anchor_tr is None:
            t = k.text(st_leg, px(BAR_X + BAR_W - 24.0, ROW1_Y), k.right, arg=arg)
        else:
            t = k.text(st_leg, k.left, k.right, arg=arg, parent=k.before(anchor_tr, 16.0))
        # text boxes sit a little low for their glyphs; the swatch follows the glyphs
        gap = k.tr(k.edge(t, 0.0), 6.0, 12.0, k.right, t)
        sw_pos = g.v2(0.0, round(0.5 + LEGEND_DROP / 12.0, 4))
        if shape == "diamond":
            k.diamond(sw_pos, 8.0, k.col(rgb), 3, parent=gap, anchor=k.right)
        else:
            k.img(k.tr(sw_pos, 3.0, 12.0, k.right, gap), k.col(rgb), 3)
        # the next item pins to this swatch's left edge
        anchor_tr = k.tr(k.left, 8.0 if shape == "diamond" else 3.0, 12.0, k.right, gap)

    # timeline
    k.rect(TRACK_X, TRACK_Y, TRACK_W, TRACK_H, k.col(WHITE, 0.12), 2)
    for i in range(SEGMENTS):
        k.quad_args("s%d" % i, k.arg_col("s%dColor" % i), 3)
    k.h.quad(px(TRACK_X, TRACK_Y), g.arg_v2("progEnd"), px(TRACK_X, TRACK_Y + TRACK_H), k.col(ACCENT), 4)
    k.quad_args("path", k.col(BLUE, 0.28), 4)
    for i in range(MARKS):
        k.img(k.tr(g.arg_v2("m%dPos" % i), 4.0, 24.0, k.c), k.arg_col("m%dColor" % i), 5)
    for i in range(KEYS):
        k.diamond(g.arg_v2("k%dPos" % i), 16.0, k.arg_col("k%dOut" % i), 6)
        k.diamond(g.arg_v2("k%dPos" % i), 11.0, k.arg_col("k%dIn" % i), 7)
    k.dot(g.arg_v2("headPos"), 20.0, k.col(ACCENT), 8)
    k.dot(g.arg_v2("headPos"), 14.0, k.col(TEXT), 9)

    # row 3: transport buttons + clock
    st_glyph = k.style("glyph", FONT_CAPS, 16, k.col(TEXT))
    st_play = k.style("playg", FONT_CAPS, 20, k.col(INK))
    for x, w, glyph in [(56.0, 44.0, "<<"), (180.0, 44.0, ">>"), (236.0, 44.0, ">|")]:
        k.rect(x, BTN_Y, w, BTN_H, k.col(WHITE, 0.06), 2)
        k.border(x, BTN_Y, w, BTN_H, k.col(WHITE, 0.14), 3)
        k.text(st_glyph, px(x + w / 2.0, ROW3_Y), k.c, literal=glyph)
    k.rect(112.0, BTN_Y, 56.0, BTN_H, k.col(ACCENT), 2)
    k.text(st_play, px(140.0, ROW3_Y), k.c, arg="playGlyph")
    st_clock = k.style("clock", FONT_CAPS, 26, k.col(TEXT))
    st_dur = k.style("dur", FONT_CAPS, 18, k.col(DIM))
    clock = k.text(st_clock, px(300.0, ROW3_Y), k.left, arg="clockText")
    k.text(st_dur, k.right, k.left, arg="durText", parent=k.after(clock, 6.0))

    # groups
    lay = group_layout()
    st_seg = {}

    def seg_text(prefix, i, cx, key=None):
        st = k.style(prefix + "%dfg" % i, FONT_BODY, 15, k.arg_col(prefix + "%dFg" % i))
        if key is None:
            k.text(st, px(cx, ROW3_Y), k.c, arg=prefix + "%dText" % i)
            return
        t = k.text(st, px(cx - 8.0, ROW3_Y), k.c, arg=prefix + "%dText" % i)
        stk = k.style(prefix + "%dkey" % i, FONT_CAPS, 14, k.arg_col(prefix + "%dKey" % i))
        k.text(stk, k.right, k.left, literal=key, parent=k.after(t, 8.0))

    for name, prefix, keys in [("speed", "sp", None), ("cam", "cam", ["C", "C", "F"]), ("hud", "hud", ["H", "H", "G"])]:
        x0, w, btns = lay[name]
        k.rect(x0, BTN_Y - GROUP_PAD, w, BTN_H + GROUP_PAD * 2, k.col(WHITE, 0.06), 2)
        for i, (bx, bw) in enumerate(btns):
            k.img(k.tr(px(bx, BTN_Y), bw, BTN_H), k.arg_col(prefix + "%dBg" % i), 3)
            seg_text(prefix, i, bx + bw / 2.0, keys[i] if keys else None)
    st_act = k.style("act", FONT_BODY, 15, k.col(TEXT))
    st_actk = k.style("actk", FONT_CAPS, 14, k.col(MUTED))
    for i, ((bx, bw), key) in enumerate(zip(lay["act"][2], ["M", "B", "X"])):
        k.rect(bx, BTN_Y, bw, BTN_H, k.col(WHITE, 0.06), 2)
        k.border(bx, BTN_Y, bw, BTN_H, k.col(WHITE, 0.14), 3)
        t = k.text(st_act, px(bx + bw / 2.0 - 8.0, ROW3_Y), k.c, arg="act%dText" % i)
        k.text(st_actk, k.right, k.left, literal=key, parent=k.after(t, 8.0))

    # moments popup, left side above the player card; colours are args so it hides
    k.rect(POP_X, POP_Y, POP_W, POP_H, k.arg_col("popBlur"), 20, art=k.h.blur)
    k.rect(POP_X, POP_Y, POP_W, POP_H, k.arg_col("popFill"), 21)
    k.border(POP_X, POP_Y, POP_W, POP_H, k.arg_col("popRule"), 22)
    k.rect(POP_X, POP_Y, 3.0, POP_H, k.arg_col("popEdge"), 23)
    st_row = k.style("row", FONT_BODY, 18, k.col(TEXT))
    for i in range(POP_ROWS):
        y = POP_Y + 10.0 + POP_ROW_H * i + POP_ROW_H / 2.0
        k.dot(g.arg_v2("r%dDot" % i), 10.0, k.arg_col("r%dColor" % i), 24)
        k.text(st_row, px(POP_X + 40.0, y), k.left, arg="r%dText" % i, layer=25)
    return k.h.save("fs_demo_overlay")


# --------------------------------------------------------------------------
# fs_demo_info: replay tag, player buttons, toast, player card
# --------------------------------------------------------------------------
def build_info():
    k = Kit()
    g = k.g
    px = g.px
    root = k.h.ROOT

    # replay tag: the pill grows with the title and the watched name
    st_title = k.style("title", FONT_BODY, 18, k.col(SUB))
    st_watch = k.style("watch", FONT_BODY, 20, k.col(ACCENT))
    title = k.text(st_title, px(166.0, 52.0), k.left, arg="titleText", layer=4)
    watch = k.text(st_watch, k.right, k.left, arg="watchText", parent=k.after(title, 8.0), layer=4)
    pad = k.tr(k.edge(watch, 1.0), 20.0, 48.0, k.left, watch)
    k.pinquad([(root, px(32.0, 28.0)), (pad, g.v2(1.0, 0.0)), (root, px(32.0, 76.0))], k.h.c_blur, 0, art=k.h.blur)
    k.pinquad([(root, px(32.0, 28.0)), (pad, g.v2(1.0, 0.0)), (root, px(32.0, 76.0))], k.col(PANEL, 0.82), 1)
    edge = k.col(WHITE, 0.10)
    k.pinquad([(root, px(32.0, 28.0)), (pad, g.v2(1.0, 0.0)), (root, px(32.0, 29.0))], edge, 2)
    k.pinquad([(root, px(32.0, 75.0)), (pad, g.v2(1.0, 47.0 / 48.0)), (root, px(32.0, 76.0))], edge, 2)
    k.rect(32.0, 28.0, 1.0, 48.0, edge, 2)
    k.img(k.tr(g.v2(1.0, 0.0), 1.0, 48.0, k.h.anchor_tr, pad), edge, 2)
    k.rect(48.0, 40.0, 104.0, 24.0, k.col(DEATH, 0.18), 2)
    k.dot(px(62.5, 52.0), 9.0, k.col(DEATH), 3)
    k.text(k.style("tag", FONT_CAPS, 16, k.col(DEATH_T)), px(75.0, 52.0), k.left, arg="tagText", layer=4)

    # player buttons: a slot per pov, placed by its top-left arg
    st_name = k.style("pname", FONT_BODY, 18, k.col(TEXT))
    st_sub = k.style("psub", FONT_BODY, 13, k.col(MUTED))
    st_key = k.style("pkey", FONT_CAPS, 14, k.col(MUTED))
    for i in range(POV_SLOTS):
        p = "p%d" % i
        slot = k.tr(g.arg_v2(p + "Pos"), POV_W, POV_H)
        k.img(k.tr(g.v2(0.0, 0.0), POV_W, POV_H, parent=slot), k.arg_col(p + "Bg"), 1)
        ec = k.arg_col(p + "Edge")
        k.img(k.tr(g.v2(0.0, 0.0), POV_W, 1.0, parent=slot), ec, 2)
        k.img(k.tr(g.v2(0.0, 1.0), POV_W, 1.0, g.v2(0.0, 1.0), slot), ec, 2)
        k.img(k.tr(g.v2(0.0, 0.0), 1.0, POV_H, parent=slot), ec, 2)
        k.img(k.tr(g.v2(1.0, 0.0), 1.0, POV_H, k.h.anchor_tr, slot), ec, 2)
        dpos = g.v2(round(28.0 / POV_W, 6), 0.5)
        k.dot(dpos, 40.0, k.arg_col(p + "Dot"), 3, parent=slot)
        k.text(k.style(p + "ini", FONT_CAPS, 16, k.arg_col(p + "Ini")), dpos, k.c, arg=p + "Initials", parent=slot, layer=4)
        k.text(st_name, g.v2(round(60.0 / POV_W, 6), round(19.0 / POV_H, 6)), k.left, arg=p + "Name", parent=slot, layer=4)
        k.text(st_sub, g.v2(round(60.0 / POV_W, 6), round(39.0 / POV_H, 6)), k.left, arg=p + "Sub", parent=slot, layer=4)
        kpos = g.v2(round(213.0 / POV_W, 6), 0.5)
        k.img(k.tr(kpos, 22.0, 20.0, k.c, slot), k.col(WHITE, 0.10), 3)
        k.text(st_key, kpos, k.c, arg=p + "Key", parent=slot, layer=4)

    # toast: a pill around the text, dot on its left
    st_toast = k.style("toast", FONT_BODY, 17, k.col(TEXT))
    toast = k.text(st_toast, px(960.0, 124.0), k.c, arg="toastText", layer=4)
    dgap = k.before(toast, 10.0)
    dot = k.dot(k.left, 8.0, k.arg_col("toastDot"), 3, parent=dgap, anchor=k.right)
    dot_box = k.tr(k.left, 8.0, 8.0, k.right, dgap)
    padl_o = k.tr(k.left, 19.0, 42.0, k.right, dot_box)
    padr_o = k.tr(k.edge(toast, 1.0), 19.0, 42.0, k.left, toast)
    padl_i = k.tr(k.left, 18.0, 40.0, k.right, dot_box)
    padr_i = k.tr(k.edge(toast, 1.0), 18.0, 40.0, k.left, toast)
    k.pinquad([(padl_o, g.v2(0.0, 0.0)), (padr_o, g.v2(1.0, 0.0)), (padl_o, g.v2(0.0, 1.0))], k.arg_col("toastEdge"), 1)
    k.pinquad([(padl_i, g.v2(0.0, 0.0)), (padr_i, g.v2(1.0, 0.0)), (padl_i, g.v2(0.0, 1.0))], k.arg_col("toastFill"), 2)

    # player card
    k.panel(CARD_X, CARD_Y, CARD_W, CARD_H, 0.82)
    k.text(k.style("cname", FONT_BODY, 19, k.col(TEXT)), px(52.0, 829.0), k.left, arg="cardName", layer=4)
    for i in range(SHIELD_CELLS):
        k.quad_args("c%d" % i, k.arg_col("c%dCol" % i), 3)
    k.rect(52.0, 852.0, 200.0, 5.0, k.col(WHITE, 0.15), 3)
    k.h.quad(px(52.0, 852.0), g.arg_v2("hpEnd"), px(52.0, 857.0), k.col(TEXT), 4)
    k.text(k.style("speed", FONT_CAPS, 18, k.col(TEXT)), px(314.0, 830.0), k.right, arg="speedText", layer=4)
    k.text(k.style("ups", FONT_CAPS, 12, k.col(MUTED)), px(314.0, 849.0), k.right, arg="speedUnit", layer=4)
    for key, x, y in [("W", 361.0, 810.5), ("A", 332.0, 839.5), ("S", 361.0, 839.5), ("D", 390.0, 839.5)]:
        k.rect(x, y, 26.0, 26.0, k.arg_col("key%sBg" % key), 3)
        k.text(k.style("key" + key, FONT_CAPS, 12, k.arg_col("key%sFg" % key)), px(x + 13.0, y + 13.0), k.c, literal=key, layer=4)
    for i, (x, w) in enumerate([(434.0, 56.0), (496.0, 74.0), (576.0, 56.0), (638.0, 48.0)]):
        k.rect(x, 827.0, w, 22.0, k.arg_col("pill%dBg" % i), 3)
        k.text(k.style("pill%d" % i, FONT_CAPS, 13, k.arg_col("pill%dFg" % i)), px(x + w / 2.0, 838.0), k.c, arg="pill%dText" % i, layer=4)
    return k.h.save("fs_demo_info")


# --------------------------------------------------------------------------
# fs_demo_campanel: free camera panel
# --------------------------------------------------------------------------
def build_campanel():
    k = Kit()
    g = k.g
    px = g.px

    k.panel(CP_X, CP_Y, CP_W, CP_H, 0.86)
    k.text(k.style("hdr", FONT_CAPS, 18, k.col(TEXT)), px(CP_L, 138.0), k.left, arg="camTitle")
    k.text(k.style("hdrh", FONT_BODY, 14, k.col(MUTED)), px(CP_R, 138.0), k.right, arg="camHint")

    st_lab = k.style("lab", FONT_CAPS, 15, k.col(SUB))
    st_val = k.style("val", FONT_CAPS, 16, k.col(TEXT))
    st_hint = k.style("hint", FONT_BODY, 13, k.col(DIM))
    for i, L in enumerate(SL_Y):
        s = "sl%d" % i
        bx, bw = SL_BTN[i]
        k.text(st_lab, px(CP_L, L), k.left, arg=s + "Label")
        k.text(st_val, px(bx - 10.0, L), k.right, arg=s + "Val")
        k.rect(bx, L - 13.0, bw, 26.0, k.arg_col(s + "BtnBg"), 3)
        k.border(bx, L - 13.0, bw, 26.0, k.arg_col(s + "BtnEdge"), 4)
        k.text(k.style(s + "btn", FONT_BODY, 13, k.arg_col(s + "BtnFg")), px(bx + bw / 2.0, L), k.c, arg=s + "Btn")
        k.rect(CP_L, L + 27.0, SL_TRACK_W, 4.0, k.col(WHITE, 0.18), 3)
        k.dot(g.arg_v2(s + "Thumb"), 16.0, k.arg_col(s + "Ring"), 5)
        k.dot(g.arg_v2(s + "Thumb"), 10.0, k.arg_col(s + "Knob"), 6)
        hint_y = L + 51.0 if i < 2 else L + 89.0
        k.text(st_hint, px(CP_L, hint_y), k.left, arg=s + "Hint")
    # sharp depth, under focus
    k.text(k.style("rlab", FONT_BODY, 13, k.col(MUTED)), px(CP_L, RANGE_Y), k.left, arg="rangeLabel")
    k.rect(RANGE_TRACK_X, RANGE_Y - 2.0, RANGE_TRACK_W, 4.0, k.col(WHITE, 0.18), 3)
    k.dot(g.arg_v2("rangeThumb"), 16.0, k.arg_col("sl2Ring"), 5)
    k.dot(g.arg_v2("rangeThumb"), 10.0, k.arg_col("sl2Knob"), 6)
    k.text(k.style("rval", FONT_CAPS, 14, k.col(TEXT)), px(CP_R, RANGE_Y), k.right, arg="rangeVal")
    k.rect(CP_X + 1.0, 462.0, CP_W - 2.0, 1.0, k.col(WHITE, 0.08), 3)

    # camera path
    k.text(k.style("ptitle", FONT_CAPS, 16, k.col(TEXT)), px(CP_L, 482.0), k.left, arg="pathTitle")
    k.text(k.style("pcount", FONT_BODY, 14, k.col(MUTED)), px(CP_R, 482.0), k.right, arg="keyCount")
    table_h = 30.0 + TABLE_ROWS * ROW_H
    k.rect(CP_L + 1.0, TABLE_Y, CP_R - CP_L - 2.0, 30.0, k.col(WHITE, 0.04), 3)
    k.border(CP_L, TABLE_Y, CP_R - CP_L, table_h, k.col(WHITE, 0.08), 4)
    st_th = k.style("th", FONT_CAPS, 12, k.col(MUTED))
    for i, x in enumerate(COLS):
        k.text(st_th, px(x, TABLE_Y + 15.0), k.left, arg="th%d" % i)
    st_cell = k.style("cell", FONT_CAPS, 15, k.col(TEXT))
    st_cell2 = k.style("cell2", FONT_CAPS, 15, k.col(SUB))
    for r in range(TABLE_ROWS):
        top = TABLE_Y + 30.0 + ROW_H * r
        cy = top + ROW_H / 2.0
        p = "r%d" % r
        k.rect(CP_L + 1.0, top, CP_R - CP_L - 2.0, ROW_H, k.arg_col(p + "Bg"), 3)
        k.rect(CP_L + 1.0, top, CP_R - CP_L - 2.0, 1.0, k.col(WHITE, 0.06), 4)
        k.diamond(px(COLS[0] + 11.0, cy), 18.0, k.arg_col(p + "Dia"), 5)
        k.diamond(px(COLS[0] + 11.0, cy), 14.0, k.arg_col(p + "DiaIn"), 6)
        k.text(k.style(p + "num", FONT_CAPS, 12, k.arg_col(p + "NumFg")), px(COLS[0] + 11.0, cy), k.c, arg=p + "Num")
        k.text(st_cell, px(COLS[1], cy), k.left, arg=p + "Time")
        k.text(st_cell2, px(COLS[2], cy), k.left, arg=p + "Roll")
        k.text(st_cell2, px(COLS[3], cy), k.left, arg=p + "Fov")
        k.text(st_cell2, px(COLS[4], cy), k.left, arg=p + "Focus")

    st_btn = k.style("kbtn", FONT_BODY, 14, k.col(TEXT))
    st_btnk = k.style("kbtnk", FONT_CAPS, 12, k.col(MUTED))
    for i, key in enumerate(["K", "J", "L", "DEL"]):
        x = CP_L + i * (KBTN_W + 8.0)
        add = i == 0
        k.rect(x, KBTN_Y, KBTN_W, KBTN_H, k.col(ACCENT, 0.14) if add else k.col(WHITE, 0.06), 3)
        k.border(x, KBTN_Y, KBTN_W, KBTN_H, k.col(ACCENT, 0.5) if add else k.col(WHITE, 0.14), 4)
        k.text(st_btn, px(x + KBTN_W / 2.0, KBTN_Y + 21.0), k.c, arg="kb%dText" % i)
        k.text(st_btnk, px(x + KBTN_W / 2.0, KBTN_Y + 40.0), k.c, literal=key)

    k.rect(CP_L, PATH_Y, 236.0, PATH_H, k.arg_col("playBg"), 3)
    k.border(CP_L, PATH_Y, 236.0, PATH_H, k.arg_col("playEdge"), 4)
    pt = k.text(k.style("pathplay", FONT_BODY, 15, k.arg_col("playFg")), px(CP_L + 118.0 - 8.0, PATH_Y + 22.0), k.c, arg="playText")
    k.text(k.style("pathkey", FONT_CAPS, 12, k.col(SUB)), k.right, k.left, literal="P", parent=k.after(pt, 10.0))
    k.border(1752.0, PATH_Y, 116.0, PATH_H, k.col(DEATH, 0.5), 4)
    k.text(k.style("clear", FONT_BODY, 15, k.col(DEATH_T)), px(1810.0, PATH_Y + 22.0), k.c, arg="clearText")
    return k.h.save("fs_demo_campanel")


def defaults(name):
    import gen_fs_mrec
    return gen_fs_mrec.defaults(name)


NAMES = ["fs_demo_overlay", "fs_demo_info", "fs_demo_campanel"]


if __name__ == "__main__":
    build_overlay()
    build_info()
    build_campanel()
    lay = group_layout()
    for name in ("speed", "cam", "act", "hud"):
        x0, w, btns = lay[name]
        print("%-6s x=%.0f w=%.0f  %s" % (name, x0, w, "  ".join("%.0f+%.0f" % b for b in btns)))
