"""fs_mrec_panel: movement recorder HUD for the S21 bridge, one 1920x1080 RUI.
The left rail above the health bar holds everything: title and state, the
status / recording line with its buffer bar, the key rows, and the playback
rows. Key rows sit at fixed positions and are blanked when hidden; playback
rows carry position args so the script stacks them under whatever is shown.

Everything whose position or colour changes by state is an arg, so the client
script lays each state out with the same widgets. Blur widgets need the
POSTEFFECTS stage (CreateCockpitPostFXRui), the HUD stage refuses them.

  py -3 gen_fs_mrec.py   -> examples/fs_mrec_panel/fs_mrec_panel.json
"""

import json
import os

CANVAS_W, CANVAS_H = 1920.0, 1080.0
FONT_CAPS = "ArameMono"
FONT_BODY = "TitanfallBold"
DOT_ART = "circle"


def srgb(hexcode):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


WHITE = (1.0, 1.0, 1.0)
CARD = srgb('080a0c')
TEXT = srgb('f2f2f2')
SUB = srgb('b8c0c5')
DIM = srgb('8a949a')
PLAY = srgb('35c2d6')
GREEN = srgb('6cc070')
BOX = srgb('3a4249')

OFF = [-2.0, -2.0]


class Graph:
    def __init__(self):
        self.nodes, self.links = [], []
        self._id = 0
        self._y = 0
        self.widgets = 0
        self.transforms = 3
        self.args = {}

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

    def arg_v2(self, name, default=None):
        self.args[name] = list(default) if default is not None else list(OFF)
        return self.node("Vector2 Arg", "Argument", ArgName=name)

    def arg_str(self, name):
        self.args[name] = ""
        return self.node("String Arg", "Argument", ArgName=name)

    def arg_color(self, name, rgb=WHITE, a=0.0):
        # colour defaults cannot be baked through the bridge; script sets every one on create
        return self.node("Color Arg", "Argument", ArgName=name)


class Hud:
    """One fullscreen RUI: root, palette, and the widget helpers."""

    def __init__(self):
        g = Graph()
        self.g = g
        self.anchor_c = g.v2(0.5, 0.5)
        self.anchor_tl = g.v2(0.0, 0.0)
        self.anchor_tr = g.v2(1.0, 0.0)
        self.anchor_t = g.v2(0.5, 0.0)
        self.ROOT = g.node("Transform 2", "Transform")
        g.link(self.anchor_c, "Value", self.ROOT, "Val_0")
        g.link(self.anchor_c, "Value", self.ROOT, "Val_3")
        g.link(g.size(CANVAS_W, CANVAS_H), "Value", self.ROOT, "Size")
        self.white = g.asset("white")
        self.blur = g.node("Screen Blur", "Constant")
        self.dot_art = g.asset(DOT_ART)
        self.pt_x = g.v2(1.0, 0.0)
        self.pt_y = g.v2(0.0, 1.0)
        self.tr_zero = g.v2(0.0, 0.0)
        self.sz_pin = g.size(16.0, 16.0)
        self.c_blur = g.color(WHITE, 1.0)
        self.c_card = g.color(CARD, 0.78)
        self.c_rule = g.color(WHITE, 0.14)
        self.c_rule_soft = g.color(WHITE, 0.10)
        self.c_faint = g.color(WHITE, 0.05)
        self.c_track = g.color(WHITE, 0.12)
        self.c_text = g.color(TEXT)
        self.c_sub = g.color(SUB)
        self.c_dim = g.color(DIM)
        self.c_box = g.color(BOX)
        self._styles = {}

    # -- primitives ---------------------------------------------------------
    def image(self, tr, col, layer, art=None, clip=None):
        g = self.g
        img = g.node("Render Image Image Mask", "Image Render", Layer=layer)
        g.link(art or self.white, "Value", img, "Main Asset")
        g.link(col, "Value", img, "Main Color")
        g.link(tr, "Out", img, "Transform")
        if clip is not None:
            g.link(clip, "Out", img, "Clip")
        g.widgets += 1
        return img

    def transform(self, pos_id, size_id, anchor=None, parent=None):
        g = self.g
        tr = g.node("Transform 2", "Transform")
        g.link(parent or self.ROOT, "Out", tr, "Parent")
        g.link(pos_id, "Value", tr, "Val_0")
        g.link(anchor or self.anchor_tl, "Value", tr, "Val_3")
        g.link(size_id, "Value", tr, "Size")
        g.transforms += 1
        return tr

    def rect(self, x, y, w, h, col, layer, art=None, clip=None):
        return self.image(self.transform(self.g.px(x, y), self.g.size(w, h)), col, layer, art, clip)

    def tripin(self, p1, p2, p3, parent=None):
        """Quad whose corners are three positions (TL, TR, BL); any may be an arg.
        Positions are normalised in `parent` (default the root), which may itself be a tripin."""
        g = self.g
        tr = g.node("3 Pin Transform", "Transform")
        for pin, pos in (("1", p1), ("2", p2), ("3", p3)):
            g.link(parent or self.ROOT, "Out", tr, "Pin %s Parent" % pin)
            g.link(pos, "Value", tr, "Pin %s Position" % pin)
        g.link(self.tr_zero, "Value", tr, "Translate")
        g.link(self.pt_x, "Value", tr, "Point 1")
        g.link(self.pt_y, "Value", tr, "Point 2")
        g.link(self.sz_pin, "Value", tr, "Size")
        g.transforms += 1
        return tr

    def quad(self, p1, p2, p3, col, layer, art=None):
        return self.image(self.tripin(p1, p2, p3), col, layer, art)

    def style(self, key, font, size, col):
        if key not in self._styles:
            g = self.g
            s = g.node("Text Style", "Text Render", FontName=font)
            g.link(g.fconst(size, 0, 200), "Value", s, "Size")
            g.link(col, "Value", s, "mainColor")
            self._styles[key] = s
        return self._styles[key]

    def text(self, style_id, pos, anchor=None, arg=None, literal=None, layer=8, parent=None):
        """A text at `pos` (node id: px const or vec2 arg), normalised in `parent` (default the root)."""
        g = self.g
        if literal is not None:
            txt = g.node("String Constant", "Constant", Value=literal)
        else:
            txt = g.arg_str(arg)
        ts = g.node("Text Size", "Text Render")
        g.link(txt, "Value", ts, "text")
        g.link(style_id, "Style", ts, "Style_0")
        tr = g.node("Transform 2", "Transform")
        g.link(parent or self.ROOT, "Out", tr, "Parent")
        g.link(pos, "Value", tr, "Val_0")
        g.link(anchor or self.anchor_tl, "Value", tr, "Val_3")
        g.link(ts, "Size", tr, "Size")
        tn = g.node("Text Render", "Text Render", Layer=layer)
        g.link(ts, "Text Data", tn, "Data")
        g.link(tr, "Out", tn, "Parent")
        g.widgets += 1
        g.transforms += 1

    # -- composites ---------------------------------------------------------
    def panel(self, x, y, w, h, edge_col, layer=0):
        """Frosted card: blur, dark fill, 1px edge, 3px state-coloured left bar."""
        self.rect(x, y, w, h, self.c_blur, layer, art=self.blur)
        self.rect(x, y, w, h, self.c_card, layer + 1)
        self.rect(x, y, w, 1.0, self.c_rule, layer + 2)
        self.rect(x, y + h - 1.0, w, 1.0, self.c_rule, layer + 2)
        self.rect(x + w - 1.0, y, 1.0, h, self.c_rule, layer + 2)
        self.rect(x, y, 3.0, h, edge_col, layer + 2)

    def panel_args(self, prefix, edge_col, layer=0):
        """Frosted card whose corners are args <prefix>TL/TR/BL (+ <prefix>BR)."""
        g = self.g
        tl, tr, bl, br = (g.arg_v2(prefix + s) for s in ("TL", "TR", "BL", "BR"))
        self.quad(tl, tr, bl, self.c_blur, layer, art=self.blur)
        self.quad(tl, tr, bl, self.c_card, layer + 1)
        # borders: one px bands from the corner args
        tl1 = g.arg_v2(prefix + "TL1")   # TL + (0,1)
        bl1 = g.arg_v2(prefix + "BL1")   # BL - (0,1)
        br1 = g.arg_v2(prefix + "BR1")   # BR - (0,1)
        tr1 = g.arg_v2(prefix + "TR1")   # TR - (1,0)
        tl3 = g.arg_v2(prefix + "TL3")   # TL + (3,0)
        self.quad(tl, tr, tl1, self.c_rule, layer + 2)
        self.quad(bl1, br1, bl, self.c_rule, layer + 2)
        self.quad(tr1, tr, br, self.c_rule, layer + 2)
        self.quad(tl, tl3, bl, edge_col, layer + 2)
        return tl, tr, bl, br

    def key_chip(self, x, y, w, h, text_style, layer=2, fill=None, arg=None, literal=None):
        """Bordered key cap: 4 border px + optional fill + text."""
        col = fill or self.g.color(WHITE, 0.35)
        self.rect(x, y, w, 1.0, col, layer)
        self.rect(x, y + h - 1.0, w, 1.0, col, layer)
        self.rect(x, y, 1.0, h, col, layer)
        self.rect(x + w - 1.0, y, 1.0, h, col, layer)
        self.text(text_style, self.g.px(x + w / 2.0, y + h / 2.0), anchor=self.anchor_c, arg=arg, literal=literal, layer=layer + 1)

    def save(self, name):
        g = self.g
        out = {"Nodes": g.nodes, "Links": g.links, "RuiWidth": CANVAS_W, "RuiHeight": CANVAS_H}
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        dest_dir = os.path.join(root, "examples", name)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, name + ".json")
        with open(dest, "wb") as f:
            f.write(json.dumps(out, indent=2).encode("utf-8"))
        with open(os.path.join(dest_dir, name + ".args.json"), "wb") as f:
            f.write(json.dumps(g.args, indent=2, sort_keys=True).encode("utf-8"))
        print("%s: nodes=%d links=%d args=%d widgets=%d transforms=%d styles=%d -> %s"
              % (name, len(g.nodes), len(g.links), len(g.args), g.widgets, g.transforms, len(self._styles), dest))
        assert g.widgets <= 220 and g.transforms <= 243, "over the engine cap"
        return dict(g.args)


# --------------------------------------------------------------------------
# fs_mrec_panel: the whole recorder HUD, left rail
# --------------------------------------------------------------------------
KX, KW = 48.0, 470.0
KY = 312.0
K_ROW = 40.0
# glyph column centre: key tokens differ in width, a centred column keeps verbs aligned
K_GLYPH_X = KX + 52.0
K_VERB_X = KX + 100.0
K_VAL_X = KX + KW - 20.0
KEY_ROWS = ["rec", "s0", "s1", "s2", "s3", "s4", "all"]
# last row of each key group that a rule follows
K_GROUP_ENDS = ["s0", "s2"]
BOT_ROWS = 8
BOT_ROW_H = 36.0


def keys_row_y():
    y = {}
    y["rec"] = KY + 100.0
    for i in range(5):
        y["s%d" % i] = KY + 144.0 + i * K_ROW
    y["all"] = KY + 350.0
    return y


def build_panel():
    h = Hud()
    g = h.g
    X, Y, W = KX, KY, KW
    bot_l = g.arg_v2("panelBL")
    bot_r = g.arg_v2("panelBR")
    bot_l1 = g.arg_v2("panelBL1")
    tl, tr = g.px(X, Y), g.px(X + W, Y)
    h.quad(tl, tr, bot_l, h.c_blur, 0, art=h.blur)
    h.quad(tl, tr, bot_l, h.c_card, 1)
    h.rect(X, Y, W, 1.0, h.c_rule, 2)
    h.quad(bot_l1, bot_r, bot_l, h.c_rule, 2)
    h.quad(g.px(X + W - 1.0, Y), tr, bot_r, h.c_rule, 2)
    h.quad(tl, g.px(X + 3.0, Y), bot_l, g.arg_color("edgeColor", DIM, 1.0), 2)

    # header: title, blinking dot + state, F1 toggle
    st_hdr = h.style("hdr", FONT_CAPS, 24, h.c_text)
    st_state = h.style("state", FONT_CAPS, 18, g.arg_color("stateColor", DIM, 1.0))
    st_hint = h.style("hint", FONT_BODY, 17, h.c_dim)
    st_glyph_hdr = h.style("ghdr", FONT_CAPS, 16, h.c_sub)
    HY = Y + 30.0
    # the map editor reuses this panel, so the title is an arg
    h.text(st_hdr, g.px(X + 16.0, HY), anchor=g.v2(0.0, 0.5), arg="titleText")
    g.args["titleText"] = "MOVEMENT RECORDER"
    h.image(h.transform(g.px(X + 304.0, HY), g.size(12.0, 12.0), h.anchor_c), g.arg_color("dotColor", DIM, 0.0), 3, art=h.dot_art)
    h.text(st_state, g.px(X + 318.0, HY), anchor=g.v2(0.0, 0.5), arg="stateText")
    h.text(st_hint, g.px(X + W - 16.0, HY), anchor=g.v2(1.0, 0.5), arg="toggleText")
    h.text(st_glyph_hdr, g.px(X + W - 72.0, HY), anchor=g.v2(1.0, 0.5), arg="toggleKey")

    # status line doubles as the recording readout and the saved toast; the
    # buffer bar under it only shows while recording
    st_status = h.style("status", FONT_BODY, 20, g.arg_color("statusColor", SUB, 1.0))
    h.text(st_status, g.px(X + 16.0, Y + 64.0), anchor=g.v2(0.0, 0.5), arg="statusText")
    BAR_X, BAR_Y, BAR_W = X + 16.0, Y + 84.0, W - 32.0
    h.rect(BAR_X, BAR_Y, BAR_W, 3.0, g.arg_color("barTrack", WHITE, 0.0), 2)
    h.quad(g.px(BAR_X, BAR_Y), g.arg_v2("barEnd"), g.px(BAR_X, BAR_Y + 3.0), g.arg_color("barFill", TEXT, 0.0), 3)

    ys = keys_row_y()
    # editor chrome, all colour args the recorder leaves clear: a stripe per row,
    # an accent tick on the primary row, rules between the key groups
    for r in KEY_ROWS:
        h.rect(X + 8.0, ys[r], W - 16.0, 36.0, g.arg_color(r + "Stripe", WHITE, 0.0), 2)
    h.rect(X + 8.0, ys["rec"] + 6.0, 3.0, 24.0, g.arg_color("recTick", DIM, 0.0), 3)
    for i, after in enumerate(K_GROUP_ENDS):
        rule_y = (ys[after] + 36.0 + ys[KEY_ROWS[KEY_ROWS.index(after) + 1]]) / 2.0
        h.rect(X + 16.0, rule_y, W - 32.0, 1.0, g.arg_color("groupRule%d" % i, WHITE, 0.0), 3)
    for r in KEY_ROWS:
        cy = ys[r] + 18.0
        st_g = h.style("g_" + r, FONT_CAPS, 21, g.arg_color(r + "GlyphColor", TEXT, 1.0))
        st_v = h.style("v_" + r, FONT_BODY, 21, g.arg_color(r + "VerbColor", TEXT, 1.0))
        h.text(st_g, g.px(K_GLYPH_X, cy), anchor=h.anchor_c, arg=r + "Glyph")
        h.text(st_v, g.px(K_VERB_X, cy), anchor=g.v2(0.0, 0.5), arg=r + "Verb")
        st_val = h.style("val_" + r, FONT_CAPS, 18, g.arg_color(r + "ValColor", DIM, 1.0))
        h.text(st_val, g.px(K_VAL_X, cy), anchor=g.v2(1.0, 0.5), arg=r + "Val")

    # playback block: every position is an arg so it stacks under the visible rows
    st_bhdr = h.style("bhdr", FONT_CAPS, 18, g.arg_color("botsHdrColor", PLAY, 0.0))
    h.rect_arg = lambda pos, w, hh, col, layer: h.image(h.transform(pos, g.size(w, hh)), col, layer)
    h.rect_arg(g.arg_v2("botsRulePos"), W - 32.0, 1.0, g.arg_color("botsRule", WHITE, 0.0), 2)
    h.text(st_bhdr, g.arg_v2("botsHdrPos"), anchor=g.v2(0.0, 0.5), arg="botsHdrText")
    st_abbr = h.style("abbr", FONT_CAPS, 14, h.c_text)
    st_name = h.style("name", FONT_CAPS, 19, h.c_text)
    st_rec = h.style("rec", FONT_BODY, 17, h.c_sub)
    st_time = h.style("time", FONT_BODY, 16, h.c_sub)
    for r in range(BOT_ROWS):
        p = "r%d" % r
        c_box = g.arg_color(p + "Box", BOX, 0.0)
        c_state = g.arg_color(p + "State", PLAY, 0.0)
        h.rect_arg(g.arg_v2(p + "BoxPos"), 24.0, 24.0, c_box, 2)
        h.text(st_abbr, g.arg_v2(p + "AbbrPos"), anchor=h.anchor_c, arg=p + "Abbr")
        h.text(st_name, g.arg_v2(p + "NamePos"), anchor=g.v2(0.0, 0.5), arg=p + "Name")
        h.text(st_rec, g.arg_v2(p + "RecPos"), anchor=g.v2(0.0, 0.5), arg=p + "Rec")
        h.text(st_time, g.arg_v2(p + "TimePos"), anchor=g.v2(1.0, 0.5), arg=p + "Time")
        st_state = h.style(p + "state", FONT_CAPS, 14, c_state)
        h.text(st_state, g.arg_v2(p + "StatePos"), anchor=g.v2(1.0, 0.5), arg=p + "StateText")
    return h.save("fs_mrec_panel")


# --------------------------------------------------------------------------
# fs_mapedit_hud: the map editor's build panel, same spot as the recorder rail
# --------------------------------------------------------------------------
ME_HUD_ROWS = ["rec", "s0", "s1", "s2", "s3", "s4", "all"]
ME_HUD_HEADS = 2
ME_ROW_H = 38.0
ME_LABEL_X = 70.0
ME_LABEL2_X = 312.0
ME_KEY_GAP = 10.0
# header toggle + these rows stay within one instance's embedded key budget
ME_HUD_KEY_ROWS = ["rec", "s0", "s1", "s2"]
ME_KEYS_KEY_ROWS = ["s3", "s4", "all"]


def mapedit_hud_row_y():
    """Row tops relative to the panel; heads are the two section labels."""
    return {"rec": 96.0, "s0": 134.0, "h0": 176.0, "s1": 200.0, "s2": 238.0,
            "h1": 280.0, "s3": 304.0, "s4": 342.0, "all": 380.0}


def build_mapedit_hud():
    h = Hud()
    g = h.g
    X, Y, W = KX, KY, KW
    bot_l, bot_r, bot_l1 = g.arg_v2("panelBL"), g.arg_v2("panelBR"), g.arg_v2("panelBL1")
    tl, tr = g.px(X, Y), g.px(X + W, Y)
    h.quad(tl, tr, bot_l, h.c_blur, 0, art=h.blur)
    h.quad(tl, tr, bot_l, g.color(srgb('0a0d10'), 0.86), 1)
    c_edge = g.color(WHITE, 0.10)
    h.rect(X, Y, W, 1.0, c_edge, 2)
    h.quad(bot_l1, bot_r, bot_l, c_edge, 2)
    h.quad(tl, g.px(X + 1.0, Y), bot_l, c_edge, 2)
    h.quad(g.px(X + W - 1.0, Y), tr, bot_r, c_edge, 2)

    accent = g.arg_color("accentColor", WHITE, 1.0)
    c_grey = g.color(srgb('9aa4ab'))
    c_head = g.color(srgb('6f7a81'))
    c_ink = g.color(srgb('0a0d10'))

    # header: title, state tag, toggle key + where it goes
    HY = Y + 30.0
    h.text(h.style("title", FONT_CAPS, 24, h.c_text), g.px(X + 18.0, HY), anchor=g.v2(0.0, 0.5), literal="MAP EDITOR")
    h.rect(X + 176.0, HY - 12.0, 84.0, 24.0, g.arg_color("tagColor", WHITE, 1.0), 3)
    h.text(h.style("tag", FONT_CAPS, 15, c_ink), g.px(X + 218.0, HY), anchor=h.anchor_c, arg="tagText", layer=9)
    h.text(h.style("tkey", FONT_CAPS, 22, h.c_text), g.px(X + W - 100.0, HY), anchor=g.v2(1.0, 0.5), arg="toggleKey")
    h.text(h.style("ttext", FONT_BODY, 19, c_grey), g.px(X + W - 92.0, HY), anchor=g.v2(0.0, 0.5), arg="toggleText")

    # model line; the note on the right doubles as the toast
    MY = Y + 64.0
    h.text(h.style("model", FONT_BODY, 21, h.c_text), g.px(X + 18.0, MY), anchor=g.v2(0.0, 0.5), arg="modelText")
    h.text(h.style("note", FONT_BODY, 18, g.arg_color("noteColor", SUB, 1.0)), g.px(X + W - 18.0, MY), anchor=g.v2(1.0, 0.5), arg="noteText")
    h.rect(X + 1.0, Y + 84.0, W - 2.0, 1.0, g.color(WHITE, 0.08), 2)

    ys = mapedit_hud_row_y()
    for i in range(ME_HUD_HEADS):
        h.text(h.style("head", FONT_CAPS, 14, c_head), g.px(X + 26.0, Y + ys["h%d" % i] + 14.0), anchor=g.v2(0.0, 0.5), arg="head%dText" % i)

    st_label2 = h.style("label2", FONT_BODY, 19, c_grey)
    st_val = h.style("val", FONT_CAPS, 16, accent)
    for r in ME_HUD_ROWS:
        cy = Y + ys[r] + ME_ROW_H / 2.0
        h.text(h.style("label_" + r, FONT_BODY, 22, g.arg_color(r + "LabelColor", TEXT, 1.0)), g.px(X + ME_LABEL_X, cy), anchor=g.v2(0.0, 0.5), arg=r + "Label")
        h.text(st_label2, g.px(X + ME_LABEL2_X, cy), anchor=g.v2(0.0, 0.5), arg=r + "Label2")
        h.rect(X + W - 72.0, cy - 12.0, 56.0, 24.0, g.arg_color(r + "ValBg", WHITE, 0.0), 3)
        h.text(st_val, g.px(X + W - 44.0, cy), anchor=h.anchor_c, arg=r + "Val", layer=9)
    mapedit_key_glyphs(h, ME_HUD_KEY_ROWS)
    return h.save("fs_mapedit_hud")


def mapedit_key_glyphs(h, rows):
    """Key caps for `rows`, right-aligned against their labels so wide combos grow away from the text."""
    g = h.g
    X, Y = KX, KY
    ys = mapedit_hud_row_y()
    st_key = h.style("key", FONT_CAPS, 26, h.c_text)
    st_key2 = h.style("key2", FONT_CAPS, 21, h.c_text)
    right = g.v2(1.0, 0.5)
    for r in rows:
        cy = Y + ys[r] + ME_ROW_H / 2.0
        h.text(st_key, g.px(X + ME_LABEL_X - ME_KEY_GAP, cy), anchor=right, arg=r + "Key")
        h.text(st_key2, g.px(X + ME_LABEL2_X - ME_KEY_GAP, cy), anchor=right, arg=r + "Key2")


# A RUI instance draws at most 10 embedded key caps per update (UiUpdateCache_s
# embeddedUis[10]); the rest are dropped silently. The transform rows' keys live
# in a second instance so neither goes over.
def build_mapedit_keys():
    h = Hud()
    mapedit_key_glyphs(h, ME_KEYS_KEY_ROWS)
    return h.save("fs_mapedit_keys")


def defaults(name):
    """Baked arg defaults for build_ui_fs: the args json the generator wrote."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


NAMES = ["fs_mrec_panel", "fs_mapedit_hud", "fs_mapedit_keys"]


ALL = {}


def build_all():
    ALL["fs_mrec_panel"] = build_panel()
    ALL["fs_mapedit_hud"] = build_mapedit_hud()
    ALL["fs_mapedit_keys"] = build_mapedit_keys()
    return ALL


if __name__ == "__main__":
    build_all()
