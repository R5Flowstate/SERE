"""Aim Trainer 2.0 menus, results, pause and HUD for the S21 bridge.

Every screen is drawn by fullscreen 1920x1080 RUIs; the generated .menu files
place invisible RuiButtons exactly over what the RUIs draw, and the UI script
recolours args on hover/selection. The main menu's top bar is plain VGUI: the
Apex logo, the retail tall tab row and the FLOWSTATE AIM TRAINER title label.
Layout is authored in the 1600x900 design space of the canvas artifact and
scaled by S on the way out.

  py -3 gen_fs_aimt.py [--menus <resource/ui/menus dir>] [--layout <out .nut>]
"""

import argparse
import json
import math
import os

from gen_fs_mrec import Graph, Hud, srgb, WHITE, OFF, CANVAS_W, CANVAS_H

S = 1.2
HEAD = "TitanfallBold"
BODY = "DefaultRegularFont"
BOLD = "DefaultBoldFont"
HEAD_SCALE = 1.6
BODY_SCALE = 1.6

# The palette, sRGB hex. layout_consts() exports every entry to the scripts as
# AIMTL_C_<NAME>, so a colour the scripts set at runtime and a colour baked here
# come from the same table.
PAL = {
    "WHITE": "ffffff", "TEXT": "e4e7ea", "DESC": "c3c8cd", "LABEL": "b8bec4", "MID": "a9afb5",
    "LO": "80878e", "ZERO": "4b5157", "LIGHT": "e9ecef", "INK": "0e1012",
    "PLATE": "0d0f11", "PLATE2": "181b1e", "HUDPLATE": "0a0c0e", "TRACK": "3a3f45", "DARK": "050608",
    "RED": "da292a", "REDHI": "f0393a", "REDDOWN": "b51f20", "ORANGE": "f5841f", "GOLD": "f4bd2a",
    "GREEN": "45c27a", "DANGERTEXT": "ff9090",
    "COMMON": "a9afb5", "RARE": "3d9bff", "EPIC": "b45cff", "LEGEND": "f4bd2a", "MYTHIC": "e5383b",
    "CLICKING": "e08a3c", "TRACKING": "4fc3a0", "SWITCHING": "a9c93a", "REACTIVE": "8a7cf5", "APEX": "e5533a",
    "IRON": "77736f", "BRONZE": "b07849", "SILVER": "b4bec8", "GOLDRANK": "e6b84a", "PLATINUM": "45bfd0",
    "EMERALD": "2fbf7a", "DIAMOND": "4d8ef7", "MASTER": "a65cf2", "PREDATOR": "e5383b", "FLOW": "38d9e8",
    "FLOWSTATE": "f4f7fa",
    "SHIELDWHITE": "e6e9ee", "SHIELDBLUE": "3d9bff", "SHIELDPURPLE": "b45cff", "SHIELDGOLD": "f4bd2a",
}
# alphas that go with the palette
A_PLATE, A_PLATE2, A_HUD, A_STROKE, A_STROKE2 = 0.70, 0.86, 0.62, 0.16, 0.36

# Palette alphas are sRGB blends, as the canvas draws them; RUI blends in linear light, where a light
# colour at a low alpha reads several times stronger and a dark plate far weaker. design_alpha() is
# the alpha that looks the same over the surface a colour sits on: a plate for light colours, the
# backdrop art for dark ones. sh_aimt_layout.gnut carries the same function for runtime colours.
BLEND_PLATE_BG, BLEND_ART_BG = 0.12, 0.40


def _s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _l2s(c):
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1.0 / 2.4) - 0.055


def design_alpha(lin_rgb, a):
    if a <= 0.0 or a >= 1.0:
        return a
    lc = 0.2126 * lin_rgb[0] + 0.7152 * lin_rgb[1] + 0.0722 * lin_rgb[2]
    cs = _l2s(lc)
    bs = BLEND_PLATE_BG if cs >= BLEND_PLATE_BG else BLEND_ART_BG
    lb = _s2l(bs)
    if abs(lc - lb) < 0.002:
        return a
    r = _s2l(bs + a * (cs - bs))
    return min(1.0, max(0.0, (r - lb) / (lc - lb)))

C_DARK = srgb(PAL["DARK"])
C_TEXT = srgb(PAL["TEXT"])
C_LABEL = srgb(PAL["LABEL"])
C_DESC = srgb(PAL["DESC"])
C_DIM = srgb(PAL["MID"])
C_FAINT = srgb(PAL["LO"])
C_ZERO = srgb(PAL["ZERO"])
C_LIGHT = srgb(PAL["LIGHT"])
C_INK = srgb(PAL["INK"])
C_ACCENT = srgb(PAL["RED"])
C_ORANGE = srgb(PAL["ORANGE"])
C_GOLD = srgb(PAL["GOLD"])
C_TRAIN = srgb(PAL["GOLD"])
C_CYAN = srgb(PAL["TEXT"])
C_GLASS = srgb(PAL["PLATE"])
C_PLATE2 = srgb(PAL["PLATE2"])
C_HUD = srgb(PAL["HUDPLATE"])
C_TRACK = srgb(PAL["TRACK"])
GLASS_TINT = A_PLATE
DISC = {k: srgb(PAL[k]) for k in ("CLICKING", "TRACKING", "SWITCHING", "REACTIVE", "APEX")}

# corner cuts, design px
CUT = 12.0
CUT_S = 6.0
# one output pixel in design px
PX = 1.0 / S
DISC_ORDER = ["ALL", "CLICKING", "TRACKING", "SWITCHING", "REACTIVE", "APEX"]
DISC_LABELS = ["All", "Clicking", "Tracking", "Switching", "Reactive", "Apex"]

# rough glyph advance in design px per character at size 1 (used to place text
# next to text; the engine measures the real width)
ADV_BODY = 0.56
ADV_BOLD = 0.60
ADV_HEAD = 0.50


def d(v):
    return v * S


def text_w(label, size, bold=False, head=False):
    adv = ADV_HEAD if head else (ADV_BOLD if bold else ADV_BODY)
    return len(label) * size * adv


class AimtHud(Hud):
    """Design-space helpers over the shared Hud primitives."""

    def __init__(self):
        super().__init__()
        g = self.g
        self._colors = {}
        self.c_text = g.color(C_TEXT)
        self.c_label = g.color(C_LABEL)
        self.c_desc = g.color(C_DESC)
        self.c_dim = g.color(C_DIM)
        self.c_faint = g.color(C_FAINT)
        self.c_white = g.color(WHITE)
        self.c_accent = g.color(C_ACCENT)
        self.c_gold = g.color(C_GOLD)
        self.c_ink = g.color(C_INK)
        self.c_fill4 = self.col(WHITE, 0.04)
        self.c_fill6 = self.col(WHITE, 0.06)
        self.c_fill8 = self.col(WHITE, 0.08)
        self.c_lightc = g.color(C_LIGHT)
        self.c_zero = g.color(C_ZERO)
        self.c_stroke = self.col(WHITE, A_STROKE)
        self.c_stroke2 = self.col(WHITE, A_STROKE2)
        self.c_plate2 = self.col(C_PLATE2, A_PLATE2)
        self.c_glass = self.col(C_GLASS, A_PLATE)
        self.grad_ud = g.asset("rui/gradient_ud")
        self.grad_lr = g.asset("rui/gradient_lr")
        self.star = g.asset("rui/menu/challenges/challenges_icon_star_s7")
        self.circle = g.asset("circle")
        self.uv_flip_min = g.v2(0.0, 0.99)
        self.uv_flip_max = g.v2(1.0, 0.01)
        self.uv_min = g.v2(0.0, 0.01)
        self.uv_max = g.v2(1.0, 0.99)
        self.uv_lr_min = g.v2(0.01, 0.0)
        self.uv_lr_max = g.v2(0.99, 1.0)
        self.uv_rl_min = g.v2(0.99, 0.0)
        self.uv_rl_max = g.v2(0.01, 1.0)
        # one node per arg name: duplicate arg nodes would register the same name twice
        cache = {}
        raw_v2, raw_str, raw_col = g.arg_v2, g.arg_str, g.arg_color

        def once(kind, fn):
            def wrapped(name, *a, **k):
                key = (kind, name)
                if key not in cache:
                    cache[key] = fn(name, *a, **k)
                return cache[key]
            return wrapped
        g.arg_v2 = once("v2", raw_v2)
        g.arg_str = once("str", raw_str)
        g.arg_color = once("col", raw_col)

    # -- colours ------------------------------------------------------------
    def col(self, rgb, a=1.0):
        key = (rgb, a)
        if key not in self._colors:
            self._colors[key] = self.g.color(rgb, design_alpha(rgb, a))
        return self._colors[key]

    def acol(self, name):
        return self.g.arg_color(name)

    def pal(self, name, a=1.0):
        return self.col(srgb(PAL[name]), a)

    # -- spaces -------------------------------------------------------------
    # A space is (transform, width, height) in design px. Positions inside it are
    # normalised by its size, so the root is (ROOT, 1600, 900) and a holder placed
    # by a vec2 arg keeps the full design size so far-reaching clip corners stay in
    # the [-2, 2] range a vec2 constant can hold.
    def root(self):
        return (self.ROOT, 1600.0, 900.0)

    def holder_at(self, pos_arg):
        g = self.g
        tr = self.transform(g.arg_v2(pos_arg), g.size(d(1600.0), d(900.0)))
        return (tr, 1600.0, 900.0)

    def sp_pt(self, sp, x, y):
        nx, ny = x / sp[1], y / sp[2]
        assert -1.98 < nx < 1.98 and -1.98 < ny < 1.98, "point out of vec2 range: %r %r" % (x, y)
        return self.g.v2(round(nx, 6), round(ny, 6))

    def sp_box(self, sp, x, y, w, hh, anchor=None):
        return self.transform(self.sp_pt(sp, x, y), self.g.size(d(w), d(hh)), anchor=anchor, parent=sp[0])

    def sp_pin(self, sp, tl, tr, bl):
        # positive winding or the clipped widget draws nothing in game
        cross = (tr[0] - tl[0]) * (bl[1] - tl[1]) - (tr[1] - tl[1]) * (bl[0] - tl[0])
        assert cross > 0, "tripin winding must be positive"
        return self.tripin(self.sp_pt(sp, *tl), self.sp_pt(sp, *tr), self.sp_pt(sp, *bl), parent=sp[0])

    def sp_rect(self, sp, x, y, w, hh, col, layer, art=None, clip=None):
        return self.image(self.sp_box(sp, x, y, w, hh), col, layer, art, clip)

    def sp_text(self, sp, style, x, y, ax=0.0, ay=0.5, arg=None, literal=None, layer=8):
        self.text(style, self.sp_pt(sp, x, y), anchor=self.g.v2(ax, ay), arg=arg, literal=literal, layer=layer, parent=sp[0])

    # -- Apex shapes ----------------------------------------------------------
    def cut_clip(self, sp, x, y, w, hh, c, tl=True, br=True):
        """A clip parallelogram whose long edges are the 45-degree cuts of the
        top-left and bottom-right corners of a w x hh box."""
        a = c if tl else -40.0
        b = w + hh - c if br else w + hh + 40.0
        mx = (b - (hh - w) / 2.0) / 2.0
        my = (b + (hh - w) / 2.0) / 2.0
        e = (w + hh) / 4.0 + 8.0
        k = (b - a) / 2.0
        p1 = (x + mx + e, y + my - e)
        p2 = (x + mx - e, y + my + e)
        p3 = (p1[0] - k, p1[1] - k)
        return self.sp_pin(sp, p1, p2, p3)

    def outline(self, sp, x, y, w, hh, c, col, layer, tl=True, br=True, px=1.0):
        t = px * PX
        tt = t * 1.4142
        ct = c if tl else 0.0
        cb = c if br else 0.0
        self.sp_rect(sp, x + ct, y, w - ct, t, col, layer)
        self.sp_rect(sp, x + w - t, y, t, hh - cb, col, layer)
        self.sp_rect(sp, x, y + hh - t, w - cb, t, col, layer)
        self.sp_rect(sp, x, y + ct, t, hh - ct, col, layer)
        if tl:
            self.image(self.sp_pin(sp, (x, y + c), (x + c, y), (x + tt, y + c)), col, layer)
        if br:
            self.image(self.sp_pin(sp, (x + w - c - tt, y + hh), (x + w - tt, y + hh - c), (x + w - c, y + hh)), col, layer)

    def plate(self, sp, x, y, w, hh, layer, c=CUT, tl=True, br=True, blur=None, fill=None, edge=None, edge_px=1.0,
              tint=None):
        """Apex plate: optional screen blur and fill cut at 45 degrees, optional top-down accent tint,
        optional outline."""
        clip = self.cut_clip(sp, x, y, w, hh, c, tl, br) if c > 0.0 and ( tl or br ) else None
        body = self.sp_box(sp, x, y, w, hh)
        if blur is not None:
            self.image(body, blur, layer, art=self.blur, clip=clip)
        if fill is not None:
            self.image(body, fill, layer + 1, clip=clip)
        if tint is not None:
            top = self.image(self.sp_box(sp, x, y, w, hh * 0.7), tint, layer + 1, art=self.grad_ud, clip=clip)
            self.grad_uv(top, flip=True)
        if edge is not None:
            self.outline(sp, x, y, w, hh, c, edge, layer + 2, tl, br, edge_px)
        return body

    def para(self, sp, x, y, w, hh, skew, col, layer):
        """Parallelogram leaning right: the top edge is shifted right by skew."""
        return self.image(self.sp_pin(sp, (x + skew, y), (x + w, y), (x, y + hh)), col, layer)

    def diamond(self, sp, cx, cy, r, col, layer):
        return self.image(self.sp_pin(sp, (cx, cy - r), (cx + r, cy), (cx - r, cy)), col, layer)

    def tag(self, sp, x, y, w, hh, col, style, layer, arg=None, literal=None):
        self.para(sp, x, y, w, hh, hh * 0.32, col, layer)
        self.sp_text(sp, style, x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg=arg, literal=literal, layer=layer + 1)

    def btn(self, sp, x, y, w, hh, p, s="", layer=3, c=CUT_S, lr=False, stripes=False):
        """Apex button: dark plate, a light gradient over it (top-down, or left-right on primaries),
        a bottom bar and an outline. Colours are the args <p>Bg/Gr/Bar/Edge<s>; stripes adds the
        primary's diagonal bands in <p>St<s>."""
        clip = self.cut_clip(sp, x, y, w, hh, c) if c > 0.0 else None
        body = self.sp_box(sp, x, y, w, hh)
        self.image(body, self.acol(p + "Bg" + s), layer, clip=clip)
        gr = self.image(body, self.acol(p + "Gr" + s), layer + 1, art=self.grad_lr if lr else self.grad_ud, clip=clip)
        self.grad_uv(gr, flip=not lr, lr=lr)
        if stripes:
            # The cut clip only trims the two corners, so bands clip to the box and are
            # kept off the cut triangles: top start >= c, bottom end <= w - c.
            band, step = 26.0 / S, 52.0 / S
            skew = hh * 0.466
            k = -skew
            while k < w:
                if k + skew >= c and k + band <= w - c:
                    self.image(self.sp_pin(sp, (x + k + skew, y), (x + k + skew + band, y), (x + k, y + hh)),
                               self.acol(p + "St" + s), layer + 1, clip=body)
                k += step
        bar = 3.0 * PX
        self.image(self.sp_box(sp, x, y + hh - bar, w, bar), self.acol(p + "Bar" + s), layer + 2, clip=clip)
        self.outline(sp, x, y, w, hh, c, self.acol(p + "Edge" + s), layer + 2)
        return body

    def tag2(self, p, style, layer):
        """Outlined tag placed by the script: edge quad <p>Edge, fill quad <p>Fill inset 1 px,
        diamond quad <p>Dia, text at <p>Pos. Colours <p>EdgeCol/FillCol/DiaCol/TextCol."""
        self.quad_args(p + "Edge", self.acol(p + "EdgeCol"), layer)
        self.quad_args(p + "Fill", self.acol(p + "FillCol"), layer + 1)
        self.quad_args(p + "Dia", self.acol(p + "DiaCol"), layer + 2)
        self.t_at(self.head(p, 12, self.acol(p + "TextCol")), p + "Pos", 0.0, 0.5, arg=p + "Text", layer=layer + 2)

    def pips(self, p, layer, w=7.0, hh=12.0, gap=2.0):
        """Five difficulty pips in a holder at <p>Pos, coloured <p>Col0..4."""
        hold = self.holder_at(p + "Pos")
        for k in range(5):
            self.para(hold, k * (w + gap), 0.0, w, hh, 2.0, self.acol(p + "Col%d" % k), layer)

    def mode_tag(self, p, style, layer):
        """Mode marker: a 4 px bar and the word in the mode's colour, both from <p>Col, at <p>Pos."""
        hold = self.holder_at(p + "Pos")
        self.sp_rect(hold, 0.0, -9.0, 4.0 * PX, 18.0, self.acol(p + "Col"), layer)
        self.sp_text(hold, style, 10.0, 0.0, 0.0, 0.5, arg=p + "Text", layer=layer)

    def keycap(self, sp, x, cy, label, layer, size=13):
        """A light key glyph with the key name in ink; returns its width."""
        kw = max(18.0, text_w(label, size, bold=True) + 10.0)
        self.sp_rect(sp, x, cy - 9.0, kw, 18.0, self.c_lightc, layer)
        self.sp_text(sp, self.body("kc%d" % size, size, self.c_ink, True), x + kw / 2.0, cy, 0.5, 0.5, literal=label, layer=layer + 1)
        return kw

    def num(self, sp, style, zstyle, x, y, arg, zarg, ax=1.0, layer=8):
        """A number with its padding zeros drawn dim, glued to the left of the value."""
        g = self.g
        if ax == 0.0:
            return self.num_left(sp, style, zstyle, x, y, arg, zarg, layer)
        txt = g.arg_str(arg)
        ts = g.node("Text Size", "Text Render")
        g.link(txt, "Value", ts, "text")
        g.link(style, "Style", ts, "Style_0")
        tr = g.node("Transform 2", "Transform")
        g.link(sp[0], "Out", tr, "Parent")
        g.link(self.sp_pt(sp, x, y), "Value", tr, "Val_0")
        g.link(g.v2(ax, 0.5), "Value", tr, "Val_3")
        g.link(ts, "Size", tr, "Size")
        tn = g.node("Text Render", "Text Render", Layer=layer)
        g.link(ts, "Text Data", tn, "Data")
        g.link(tr, "Out", tn, "Parent")
        g.widgets += 1
        g.transforms += 1
        self.text(zstyle, g.v2(0.0, 0.5), anchor=g.v2(1.0, 0.5), arg=zarg, layer=layer, parent=tr)

    def num_left(self, sp, style, zstyle, x, y, arg, zarg, layer=8):
        """Left-aligned number: the dim zeros start at x and the value follows them."""
        g = self.g
        ztxt = g.arg_str(zarg)
        zs = g.node("Text Size", "Text Render")
        g.link(ztxt, "Value", zs, "text")
        g.link(zstyle, "Style", zs, "Style_0")
        ztr = g.node("Transform 2", "Transform")
        g.link(sp[0], "Out", ztr, "Parent")
        g.link(self.sp_pt(sp, x, y), "Value", ztr, "Val_0")
        g.link(g.v2(0.0, 0.5), "Value", ztr, "Val_3")
        g.link(zs, "Size", ztr, "Size")
        zn = g.node("Text Render", "Text Render", Layer=layer)
        g.link(zs, "Text Data", zn, "Data")
        g.link(ztr, "Out", zn, "Parent")
        g.widgets += 1
        g.transforms += 1
        self.text(style, g.v2(1.0, 0.5), anchor=g.v2(0.0, 0.5), arg=arg, layer=layer, parent=ztr)

    def rule(self, sp, x, y, w, col, layer, t=2.0):
        """A divider; the 2 px accent rules fade out over their last 8% at each end."""
        th = t * PX
        if t < 2.0 or w < 60.0:
            self.sp_rect(sp, x, y, w, th, col, layer)
            return
        f = w * 0.08
        self.grad_uv(self.sp_rect(sp, x, y, f, th, col, layer, art=self.grad_lr), lr=True, flip=True)
        self.sp_rect(sp, x + f, y, w - 2.0 * f, th, col, layer)
        self.grad_uv(self.sp_rect(sp, x + w - f, y, f, th, col, layer, art=self.grad_lr), lr=True)

    def chev(self, sp, cx, cy, left, col, layer, w=6.0, hh=12.0, t=2.0):
        tipx = cx - w / 2.0 if left else cx + w / 2.0
        backx = cx + w / 2.0 if left else cx - w / 2.0
        self.sp_seg(sp, backx, cy - hh / 2.0, tipx, cy, t, col, layer)
        self.sp_seg(sp, tipx, cy, backx, cy + hh / 2.0, t, col, layer)

    def sp_seg(self, sp, x0, y0, x1, y1, t, col, layer):
        dx, dy = x1 - x0, y1 - y0
        ln = max(math.hypot(dx, dy), 0.001)
        nx, ny = -dy / ln * t * 0.5, dx / ln * t * 0.5
        a, b, c = (x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x0 - nx, y0 - ny)
        cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if cross < 0:
            a, b, c = (x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x0 + nx, y0 + ny)
        return self.image(self.sp_pin(sp, a, b, c), col, layer)

    def seg_toggle(self, sp, x, cy, prefix, layer):
        """OFF | ON cells; the script colours <prefix>Off/<prefix>On cells and texts."""
        cw, ch = 46.0, 24.0
        st_off = self.body(prefix + "OffT", 12, self.acol(prefix + "OffText"), True)
        st_on = self.body(prefix + "OnT", 12, self.acol(prefix + "OnText"), True)
        self.para(sp, x, cy - ch / 2.0, cw, ch, 5.0, self.acol(prefix + "Off"), layer)
        self.para(sp, x + cw + 3.0, cy - ch / 2.0, cw, ch, 5.0, self.acol(prefix + "On"), layer)
        self.sp_text(sp, st_off, x + cw / 2.0, cy, 0.5, 0.5, literal="OFF", layer=layer + 1)
        self.sp_text(sp, st_on, x + cw * 1.5 + 3.0, cy, 0.5, 0.5, literal="ON", layer=layer + 1)
        return 2.0 * cw + 3.0

    def slider(self, sp, x, cy, w, prefix, layer):
        """Thin track, scripted fill quad <prefix>Fill and diamond knob <prefix>Knob."""
        self.sp_rect(sp, x, cy - 1.0, w, 2.0 * PX, self.col(WHITE, 0.22), layer)
        self.quad_args(prefix + "Fill", self.acol(prefix + "FillCol"), layer + 1)
        self.quad_args(prefix + "Knob", self.acol(prefix + "KnobCol"), layer + 2)

    # -- text ---------------------------------------------------------------
    def head(self, key, size, col):
        return self.style("h_" + key, HEAD, round(size * HEAD_SCALE), col)

    def body(self, key, size, col, bold=False):
        return self.style("b_" + key, BOLD if bold else BODY, round(size * BODY_SCALE), col)

    def t(self, style, x, y, ax=0.0, ay=0.5, arg=None, literal=None, layer=8, parent=None):
        g = self.g
        self.text(style, g.px(d(x), d(y)), anchor=g.v2(ax, ay), arg=arg, literal=literal, layer=layer, parent=parent)

    def t_at(self, style, pos_arg, ax=0.0, ay=0.5, arg=None, literal=None, layer=8):
        self.text(style, self.g.arg_v2(pos_arg), anchor=self.g.v2(ax, ay), arg=arg, literal=literal, layer=layer)

    # -- shapes -------------------------------------------------------------
    def r(self, x, y, w, h, col, layer, art=None):
        return self.rect(d(x), d(y), d(w), d(h), col, layer, art)

    def dot(self, x, y, size, col, layer):
        return self.r(x, y, size, size, col, layer, art=self.circle)

    def seg(self, x0, y0, x1, y1, t, col, layer):
        """A static line segment of thickness t (design px)."""
        g = self.g
        dx, dy = x1 - x0, y1 - y0
        ln = max(math.hypot(dx, dy), 0.001)
        nx, ny = -dy / ln * t * 0.5, dx / ln * t * 0.5
        return self.quad(g.px(d(x0 + nx), d(y0 + ny)), g.px(d(x1 + nx), d(y1 + ny)), g.px(d(x0 - nx), d(y0 - ny)), col, layer)

    def chevron(self, cx, cy, left, col, layer, w=7.0, h=14.0, t=2.0):
        """A < or > chevron centred on (cx, cy)."""
        tipx = cx - w / 2.0 if left else cx + w / 2.0
        backx = cx + w / 2.0 if left else cx - w / 2.0
        self.seg(backx, cy - h / 2.0, tipx, cy, t, col, layer)
        self.seg(tipx, cy, backx, cy + h / 2.0, t, col, layer)

    def check(self, x, y, col, layer):
        """A check mark in a 14x14 box at (x, y)."""
        self.seg(x + 1.5, y + 7.5, x + 5.5, y + 11.0, 2.0, col, layer)
        self.seg(x + 5.0, y + 11.3, x + 12.5, y + 3.0, 2.0, col, layer)

    def switch(self, x, y, track_col, knob_prefix, knob_col, layer):
        """Rounded 44x24 switch track at (x, y); the knob is a scripted quad."""
        self.dot(x, y, 24.0, track_col, layer)
        self.dot(x + 20.0, y, 24.0, track_col, layer)
        self.r(x + 12.0, y, 20.0, 24.0, track_col, layer)
        self.quad_args(knob_prefix, knob_col, layer + 1, art=self.circle)

    def dashed_h(self, x, y, w, col, layer, dash=6.0, gap=6.0, t=2.0, parent=None):
        n = int((w + gap) // (dash + gap))
        for i in range(n):
            self.child_rect(parent, x + i * (dash + gap), y, dash, t, col, layer)

    def child_rect(self, parent, x, y, w, h, col, layer, art=None):
        """Rect positioned in design px inside `parent` (default root)."""
        g = self.g
        if parent is None:
            return self.r(x, y, w, h, col, layer, art)
        pw, ph = parent[1], parent[2]
        tr = self.transform(g.v2(round(x / pw, 6), round(y / ph, 6)), g.size(d(w), d(h)), parent=parent[0])
        return self.image(tr, col, layer, art)

    def holder(self, pos_arg, w, h):
        """A transform placed by a vec2 arg; children use child_rect with (id, w, h)."""
        g = self.g
        tr = self.transform(g.arg_v2(pos_arg), g.size(d(w), d(h)))
        return (tr, w, h)

    def grad(self, x, y, w, h, col, layer, flip=False, lr=False):
        img = self.r(x, y, w, h, col, layer, art=self.grad_lr if lr else self.grad_ud)
        return self.grad_uv(img, flip, lr)

    def grad_uv(self, img, flip=False, lr=False):
        """gradient_ud runs clear at the top to solid at the bottom, gradient_lr solid to clear
        left to right; flip turns either around."""
        g = self.g
        if lr:
            mn, mx = (self.uv_rl_min, self.uv_rl_max) if flip else (self.uv_lr_min, self.uv_lr_max)
        else:
            mn, mx = (self.uv_flip_min, self.uv_flip_max) if flip else (self.uv_min, self.uv_max)
        g.link(mn, "Value", img, "Texture Mins")
        g.link(mx, "Value", img, "Texture Maxs")
        return img

    def quad_args(self, prefix, col, layer, art=None):
        g = self.g
        tl, tr, bl = (g.arg_v2(prefix + s) for s in ("TL", "TR", "BL"))
        return self.quad(tl, tr, bl, col, layer, art)

    def image_arg(self, name, default="white"):
        self.g.args[name] = default
        return self.g.node("Image Arg", "Argument", ArgName=name)

    def t_child(self, style, holder, x, y, ax=0.0, ay=0.5, arg=None, literal=None, layer=8):
        """Text at design px (x, y) inside a holder (transform id, w, h)."""
        g = self.g
        tr, pw, ph = holder
        self.text(style, g.v2(round(x / pw, 6), round(y / ph, 6)), anchor=g.v2(ax, ay),
                  arg=arg, literal=literal, layer=layer, parent=tr)

    # -- glass ---------------------------------------------------------------
    def glass(self, x, y, w, h, layer, tint=GLASS_TINT, c=CUT, blur=True):
        """Apex plate over the 3D scene: blur cut to the plate, dark tint, outline."""
        self.plate(self.root(), x, y, w, h, layer, c=c, blur=self.c_white if blur else None,
                   fill=self.col(C_GLASS, tint), edge=self.c_stroke)

    def glass_quad(self, prefix, tint_arg, layer, blur_arg=None):
        """Arg-placed glass: blur and tint share the <prefix>TL/TR/BL corners."""
        self.quad_args(prefix, self.acol(blur_arg) if blur_arg else self.c_white, layer, art=self.blur)
        self.quad_args(prefix, self.acol(tint_arg), layer + 1)

    def magnifier(self, x, y, col, bg, layer):
        g = self.g
        self.r(x, y, 11, 11, col, layer, art=self.circle)
        self.r(x + 1.8, y + 1.8, 7.4, 7.4, bg, layer + 1, art=self.circle)
        self.quad(g.px(d(x + 8.6), d(y + 9.8)), g.px(d(x + 10.0), d(y + 8.4)), g.px(d(x + 13.6), d(y + 14.8)), col, layer + 1)


# ---------------------------------------------------------------------------
# Shared geometry. Content starts under the VGUI tab row.
# ---------------------------------------------------------------------------
TOP = 128.0
BOTTOM = 844.0
LEFT_X, LEFT_W = 56.0, 200.0
RIGHT_EDGE = 1544.0
N_BG = 5


def text_button_layout(labels, size, x0, gap, bold=True):
    out = []
    x = x0
    for label in labels:
        w = text_w(label, size, bold=bold)
        out.append((label, x, w))
        x += w + gap
    return out


# Glass columns per main-menu tab, design px (canvas artboards). The shell draws up to
# GLASS_BOXES of them; the script places the set for the open tab.
GLASS_BOXES = 4
TOP_TABS = ["PLAY", "PLAYLISTS", "STATS", "BENCHMARKS", "SETTINGS"]
TOP_MARK_X, TOP_CY = 40.0, 42.0
TOP_WORD = ("FLOWSTATE", "AIM TRAINER")
TOP_WORD_SIZE, TOP_TAB_SIZE, TOP_TAB_GAP = 24, 20, 44.0
TOP_ART = (1544.0 - 196.0, 24.0, 196.0, 36.0)


def top_word_x():
    return TOP_MARK_X + 46.0


def top_tab_layout():
    """(label, text x, text width) for every top tab, left to right after the wordmark."""
    x = top_word_x() + text_w(" ".join(TOP_WORD), TOP_WORD_SIZE, head=True) + 56.0
    out = []
    for label in TOP_TABS:
        w = text_w(label, TOP_TAB_SIZE, head=True)
        out.append((label, x, w))
        x += w + TOP_TAB_GAP
    return out


def top_tab_rect(i):
    label, x, w = top_tab_layout()[i]
    return x - 16.0, 8.0, w + 32.0, 68.0
GLASS_TABS = {
    "PLAY": [(40, 108, 232, 756), (284, 108, 772, 756), (1084, 108, 476, 756)],
    "PL": [(40, 108, 316, 756), (372, 108, 719, 756), (1107, 108, 453, 756)],
    "STATS": [(40, 108, 692, 756), (764, 108, 796, 756)],
    "SET": [(40, 108, 232, 756), (284, 108, 752, 756), (1064, 108, 496, 756)],
    "BENCH": [(40, 108, 232, 756), (284, 108, 1276, 756)],
}
ED_GLASS = [(40, 104, 232, 760), (284, 104, 832, 760), (1144, 104, 416, 760)]


def build_shell():
    """Every tab's glass plates, drawn once; the script lights the open tab's set through
    gl<TAB>Blur / gl<TAB>Tint / gl<TAB>Edge. Over loading-screen art the blur stays off."""
    h = AimtHud()
    sp = h.root()
    h.grad(0, 0, 1600, 200.0 / S, h.col(C_DARK, 0.78), 1, flip=True)
    h.para(sp, TOP_MARK_X, TOP_CY - 16.0, 32.0, 32.0, 10.0, h.col(C_ACCENT), 3)
    wx = top_word_x()
    h.t(h.head("w0", TOP_WORD_SIZE, h.c_white), wx, TOP_CY, literal=TOP_WORD[0], layer=4)
    h.t(h.head("w1", TOP_WORD_SIZE, h.col(C_ACCENT)), wx + text_w(TOP_WORD[0] + " ", TOP_WORD_SIZE, head=True), TOP_CY,
        literal=TOP_WORD[1], layer=4)
    for i, (label, x, w) in enumerate(top_tab_layout()):
        h.t(h.head("tt%d" % i, TOP_TAB_SIZE, h.acol("topText%d" % i)), x + w / 2.0, TOP_CY, 0.5, 0.5, literal=label, layer=4)
        h.para(sp, x - 4.0, 70.0, w + 8.0, 3.0, 1.5, h.acol("topLine%d" % i), 4)
    h.r(40.0, 84.0, 1520.0, 1.0, h.col(WHITE, 0.10), 3)
    ax_, ay_, aw_, ah_ = TOP_ART
    h.btn(sp, ax_, ay_, aw_, ah_, "art", "", 3)
    h.t(h.head("art", 13, h.acol("artText")), ax_ + aw_ / 2.0, ay_ + ah_ / 2.0, 0.5, 0.5, literal="NEW BACKGROUND", layer=5)
    for tab, rects in GLASS_TABS.items():
        for (x, y, w, hh) in rects:
            h.plate(sp, x, y, w, hh, 2, blur=h.acol("gl%sBlur" % tab), fill=h.acol("gl%sTint" % tab),
                    edge=h.acol("gl%sEdge" % tab))
    h.quad_args("toast", h.acol("toastBg"), 30)
    h.quad_args("toastTag", h.acol("toastTagCol"), 31)
    h.t_at(h.body("toast", 15, h.acol("toastText"), True), "toastPos", 0.0, 0.5, arg="toastMsg", layer=32)
    return h.save("fs_aimt_shell")


# ---------------------------------------------------------------------------
# PLAY rail: search, disciplines, sources, difficulty, import, key hints
# ---------------------------------------------------------------------------
SEARCH_Y, SEARCH_H = TOP, 40.0
DISC_Y0, DISC_STEP = 202.0, 38.0
SOURCES = [("Built-in", 0), ("Local files", 2), ("Mod packs", 3)]
SRC_Y0, SRC_STEP = 470.0, 34.0
FAV_Y = SRC_Y0 + len(SOURCES) * SRC_STEP
DIFF_Y = FAV_Y + SRC_STEP + 30.0
NEWSCN_Y = 744.0
IMPORT_Y = 792.0
HINT_Y = 882.0
HINTS = [("Enter", "Play"), ("Tab", "Switch mode"), ("F", "Favorite"), ("LB", ""), ("RB", "Discipline")]
ITEM_INSET = 4.0


def disc_rows():
    return [(i, LEFT_X, DISC_Y0 + i * DISC_STEP, LEFT_W, DISC_STEP) for i in range(len(DISC_ORDER))]


def src_rows():
    return [(i, LEFT_X, SRC_Y0 + i * SRC_STEP, LEFT_W, SRC_STEP) for i in range(len(SOURCES))]


def diff_layout():
    return [(LEFT_X + i * 40.0, DIFF_Y + 14.0, 36.0, 40.0) for i in range(5)]


def hint_layout():
    out = []
    x = LEFT_X
    for key, label in HINTS:
        kw = max(18.0, text_w(key, 13, bold=True) + 10.0)
        out.append((key, label, x, kw))
        x += kw + (8.0 + text_w(label, 14) + 26.0 if label else 4.0)
    return out


def rail_highlights(h, prefix, w, hh):
    """A light 'picked' plate and a faint hover plate, each moved by a position arg."""
    sel = h.holder_at(prefix + "SelPos")
    h.plate(sel, 0.0, 0.0, w, hh, 1, c=CUT_S, fill=h.acol(prefix + "SelCol"), tint=h.acol(prefix + "SelHi"))
    hov = h.holder_at(prefix + "HovPos")
    h.plate(hov, 0.0, 0.0, w, hh, 1, c=CUT_S, fill=h.acol(prefix + "HovCol"))


def check_box(h, sp, x, cy, key, layer):
    h.outline(sp, x, cy - 7.0, 14.0, 14.0, 0.0, h.c_stroke2, layer, tl=False, br=False)
    h.sp_rect(sp, x, cy - 7.0, 14.0, 14.0, h.acol(key + "Box"), layer)
    h.sp_seg(sp, x + 2.5, cy, x + 6.0, cy + 3.5, 2.0, h.acol(key + "Tick"), layer + 1)
    h.sp_seg(sp, x + 5.5, cy + 3.8, x + 11.5, cy - 3.5, 2.0, h.acol(key + "Tick"), layer + 1)


def build_play():
    h = AimtHud()
    g = h.g
    sp = h.root()
    h.plate(sp, LEFT_X, SEARCH_Y, LEFT_W, SEARCH_H, 1, c=CUT_S, br=False, fill=h.col(C_DARK, 0.34), edge=h.acol("searchEdge"))
    h.magnifier(LEFT_X + 12.0, SEARCH_Y + 13.0, h.c_dim, h.col(C_DARK), 4)
    h.t(h.body("shint", 16, h.acol("searchTextCol")), LEFT_X + 34.0, SEARCH_Y + SEARCH_H / 2.0, arg="searchHint", layer=4)

    st_cap = h.head("cap", 11, h.c_dim)
    h.t(st_cap, LEFT_X, DISC_Y0 - 12.0, literal="DISCIPLINE", layer=4)
    rail_highlights(h, "disc", LEFT_W + 2.0 * ITEM_INSET, DISC_STEP - 4.0)
    for i, x, y, w, hh in disc_rows():
        cy = y + hh / 2.0
        h.diamond(sp, x + 8.0, cy, 4.5, h.acol("dDia%d" % i) if i == 0 else h.col(DISC[DISC_ORDER[i]]), 3)
        h.t(h.body("d%d" % i, 17, h.acol("dText%d" % i)), x + 22.0, cy, literal=DISC_LABELS[i], layer=4)
        h.t(h.head("dc%d" % i, 13, h.acol("dCountCol%d" % i)), x + w - 4.0, cy, 1.0, 0.5, arg="dCount%d" % i, layer=4)

    h.t(st_cap, LEFT_X, SRC_Y0 - 12.0, literal="SOURCE", layer=4)
    rows = src_rows() + [(len(SOURCES), LEFT_X, FAV_Y, LEFT_W, SRC_STEP)]
    for i, x, y, w, hh in rows:
        cy = y + hh / 2.0
        fav = i == len(SOURCES)
        key = "fav" if fav else "src%d" % i
        check_box(h, sp, x, cy, key, 3)
        h.t(h.body("s" + key, 16, h.acol(key + "Text")), x + 24.0, cy, literal="Favorites only" if fav else SOURCES[i][0], layer=4)
        if fav:
            h.r(x + w - 16.0, cy - 7.0, 14.0, 14.0, h.col(C_GOLD), 4, art=h.star)
        else:
            h.t(h.head("sc%d" % i, 13, h.c_faint), x + w - 4.0, cy, 1.0, 0.5, arg="srcCount%d" % i, layer=4)

    h.t(st_cap, LEFT_X, DIFF_Y, literal="DIFFICULTY", layer=4)
    for i, (x, y, w, hh) in enumerate(diff_layout()):
        h.para(sp, x, y + 7.0, w, hh - 14.0, 6.0, h.acol("diffBg%d" % i), 3)
        h.t(h.head("diff%d" % i, 15, h.acol("diffText%d" % i)), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=str(i + 1), layer=4)

    h.btn(sp, LEFT_X, NEWSCN_Y, LEFT_W, 40.0, "newScn", "", 3)
    h.t(h.head("newscn", 15, h.acol("newScnText")), LEFT_X + LEFT_W / 2.0, NEWSCN_Y + 20.0, 0.5, 0.5, literal="NEW SCENARIO", layer=6)
    h.btn(sp, LEFT_X, IMPORT_Y, LEFT_W, 36.0, "import", "", 3)
    h.t(h.head("imp", 14, h.acol("importText")), LEFT_X + LEFT_W / 2.0, IMPORT_Y + 18.0, 0.5, 0.5, literal="IMPORT FROM CODE", layer=6)

    st_lbl = h.body("hl", 14, h.c_label)
    for key, label, x, kw in hint_layout():
        h.keycap(sp, x, HINT_Y, key, 6)
        if label:
            h.t(st_lbl, x + kw + 8.0, HINT_Y, literal=label, layer=6)
    h.t(h.body("ver", 14, h.c_faint), RIGHT_EDGE, HINT_Y, 1.0, 0.5, arg="versionText", layer=6)
    g.args["versionText"] = "Flowstate Aim Trainer 2.0 - Made by CafeFPS"
    return h.save("fs_aimt_play")


# ---------------------------------------------------------------------------
# PLAY table
# ---------------------------------------------------------------------------
TBL_X, TBL_W = 300.0, 740.0
TBL_HEAD_Y, TBL_HEAD_H = TOP, 36.0
TBL_ROWS = 15
TBL_ROW_Y0, TBL_ROW_H = TOP + TBL_HEAD_H, 44.0
TBL_COLS = {
    "star": (312.0, 22.0),
    "name": (348.0, 282.0),
    "author": (644.0, 120.0),
    "diff": (778.0, 76.0),
    "best": (868.0, 90.0),
    "plays": (972.0, 56.0),
}


def row_frames(h, prefix, w, hh, layer=1):
    """The picked row (accent outline and tint, top-left cut) and the hover row, each moved by a position arg."""
    sel = h.holder_at(prefix + "SelPos")
    h.plate(sel, 0.0, 0.0, w, hh, layer, c=CUT_S, br=False, fill=h.acol(prefix + "SelTint"), edge=h.acol(prefix + "SelEdge"), edge_px=2.0,
            tint=h.acol(prefix + "SelGrad"))
    hov = h.holder_at(prefix + "HovPos")
    h.sp_rect(hov, 0.0, 0.0, w, hh, h.acol(prefix + "HovCol"), layer)


def build_table():
    h = AimtHud()
    sp = h.root()
    st_h = h.head("th", 11, h.c_faint)
    for key, label, right in (("name", "SCENARIO", False), ("author", "AUTHOR", False), ("diff", "DIFFICULTY", False),
                              ("best", "BEST", True), ("plays", "PLAYS", True)):
        x, w = TBL_COLS[key]
        h.t(st_h, x + (w if right else 0.0), TBL_HEAD_Y + TBL_HEAD_H / 2.0, 1.0 if right else 0.0, 0.5, literal=label, layer=3)
    h.rule(sp, TBL_X, TBL_ROW_Y0 - 1.0, TBL_W, h.c_stroke, 3, t=1.0)
    row_frames(h, "row", TBL_W, TBL_ROW_H)
    st_name = h.body("tname", 17, h.c_text)
    st_sub = h.body("tsub", 15, h.c_dim)
    st_zero = h.head("tz", 17, h.c_zero)
    for i in range(TBL_ROWS):
        y = TBL_ROW_Y0 + i * TBL_ROW_H
        cy = y + TBL_ROW_H / 2.0
        sx, _ = TBL_COLS["star"]
        h.r(sx, cy - 7.0, 14.0, 14.0, h.acol("rowStar%d" % i), 4, art=h.star)
        nx, _ = TBL_COLS["name"]
        h.diamond(sp, nx + 4.0, cy, 4.5, h.acol("rowBar%d" % i), 4)
        h.t(h.body("tname%d" % i, 17, h.acol("rowNameCol%d" % i)), nx + 18.0, cy, arg="rowName%d" % i, layer=5)
        ax, _ = TBL_COLS["author"]
        h.t(st_sub, ax, cy, arg="rowAuthor%d" % i, layer=5)
        dx, _ = TBL_COLS["diff"]
        for p in range(5):
            h.para(sp, dx + p * 13.0, cy - 6.0, 10.0, 12.0, 3.0, h.acol("rowPip%d_%d" % (i, p)), 4)
        bx, bw = TBL_COLS["best"]
        h.num(sp, h.head("tbest%d" % i, 17, h.acol("rowBestCol%d" % i)), st_zero, bx + bw, cy, "rowBest%d" % i, "rowBestZ%d" % i, layer=5)
        px_, pw = TBL_COLS["plays"]
        h.t(h.head("tp", 16, h.c_dim), px_ + pw, cy, 1.0, 0.5, arg="rowPlays%d" % i, layer=5)
    cx = TBL_X + TBL_W / 2.0
    h.t(h.head("empty", 22, h.c_white), cx, 250.0, 0.5, 0.5, arg="emptyTitle", layer=6)
    h.t(h.body("emptys", 15, h.c_desc), cx, 280.0, 0.5, 0.5, arg="emptyText", layer=6)
    h.quad_args("scroll", h.acol("scrollCol"), 6)
    return h.save("fs_aimt_table")


# ---------------------------------------------------------------------------
# PLAY detail column
# ---------------------------------------------------------------------------
DET_X, DET_W = 1100.0, RIGHT_EDGE - 1100.0
DET_IX = DET_X
DET_IW = DET_W
DET_STATS_Y = 318.0
DET_STATS = ["BEST", "LAST", "PLAYS", "SESSION"]
HIST_Y, HIST_H = 420.0, 112.0
HIST_BARS = 20
MODE_Y, MODE_H = 650.0, 52.0
MODES = ["CHALLENGE", "FREEPLAY"]
PLAYBTN_Y, PLAYBTN_H = 712.0, 60.0
SMALL_Y, SMALL_H = 782.0, 36.0
SMALL_BTNS = ["Add to playlist", "Copy code", "Edit"]
DET_TAGS = [("disc", 92.0), ("diff", 80.0), ("src", 100.0), ("wpn", 126.0)]


def mode_layout():
    w = (DET_W - 6.0) / 2.0
    return [(MODES[i], DET_X + i * (w + 6.0), w) for i in range(2)]


def small_layout():
    w = (DET_W - 12.0) / 3.0
    return [(SMALL_BTNS[i], DET_X + i * (w + 6.0), SMALL_Y, w, SMALL_H) for i in range(3)]


def hist_bar_rect(i):
    w = (DET_IW - 3.0 * (HIST_BARS - 1)) / HIST_BARS
    return DET_IX + i * (w + 3.0), w


def build_detail():
    h = AimtHud()
    g = h.g
    sp = h.root()
    x = DET_X
    for key, w in DET_TAGS:
        h.tag2(key + "Tag", None, 3)
    h.pips("diffPip", 6)
    h.t(h.head("name", 34, h.c_white), DET_X, 164.0, arg="nameText", layer=4)
    h.t(h.body("desc", 16, h.c_desc), DET_X, 190.0, 0.0, 0.0, arg="descText", layer=4)
    h.rule(sp, DET_X, 300.0, DET_W, h.acol("ruleCol"), 4)
    st_cap = h.head("scap", 11, h.c_dim)
    st_zero = h.head("sz", 28, h.c_zero)
    sw = DET_W / 4.0
    for i, label in enumerate(DET_STATS):
        sx = DET_X + i * sw
        h.t(st_cap, sx, DET_STATS_Y, literal=label, layer=4)
        h.num(sp, h.head("sv%d" % i, 28, h.acol("statCol%d" % i)), st_zero, sx, DET_STATS_Y + 28.0, "stat%d" % i, "statZ%d" % i, ax=0.0, layer=4)

    h.t(st_cap, DET_X, HIST_Y - 20.0, literal="LAST 20 RUNS", layer=4)
    h.rule(sp, RIGHT_EDGE - 150.0, HIST_Y - 20.0, 14.0, h.col(C_GOLD), 4)
    h.t(h.body("lb", 13, h.c_gold), RIGHT_EDGE - 132.0, HIST_Y - 20.0, literal="Best", layer=4)
    h.r(RIGHT_EDGE - 90.0, HIST_Y - 25.0, 10.0, 10.0, h.col(WHITE, 0.75), 4)
    h.t(h.body("ls", 13, h.c_text), RIGHT_EDGE - 74.0, HIST_Y - 20.0, literal="This session", layer=4)
    h.r(DET_X, HIST_Y + HIST_H, DET_W, 1.0, h.c_stroke, 3)
    for i in range(HIST_BARS):
        h.quad_args("hb%d" % i, h.acol("hbCol%d" % i), 4)
    for key in ("best", "sess"):
        hold = h.holder(key + "LinePos", DET_IW, 1.0)
        h.dashed_h(0.0, 0.0, DET_IW, h.acol(key + "LineCol"), 5, dash=8.0, gap=6.0, t=1.5, parent=hold)
    h.t(h.body("hempty", 14, h.c_dim), DET_X + DET_W / 2.0, HIST_Y + HIST_H / 2.0, 0.5, 0.5, arg="histEmpty", layer=6)

    for i, (label, x, w) in enumerate(mode_layout()):
        h.btn(sp, x, MODE_Y, w, MODE_H, "mode", str(i), 4)
        h.t(h.head("mode%d" % i, 17, h.acol("modeText%d" % i)), x + w / 2.0, MODE_Y + MODE_H / 2.0, 0.5, 0.5, literal=label, layer=7)
    kh = h.holder_at("modeKeyPos")
    h.sp_rect(kh, 0.0, -9.0, 30.0, 18.0, h.acol("modeKeyBg"), 7)
    h.sp_text(kh, h.body("mkey", 12, h.acol("modeKeyText"), True), 15.0, 0.0, 0.5, 0.5, literal="Tab", layer=8)
    h.btn(sp, DET_X, PLAYBTN_Y, DET_W, PLAYBTN_H, "play", "", 4, c=10.0, lr=True, stripes=True)
    h.t(h.head("play", 30, h.c_white), DET_X + DET_W / 2.0 - 20.0, PLAYBTN_Y + PLAYBTN_H / 2.0, 0.5, 0.5, arg="playText", layer=7)
    h.keycap(sp, DET_X + DET_W / 2.0 + 38.0, PLAYBTN_Y + PLAYBTN_H / 2.0, "Enter", 7)
    g.args["playText"] = "PLAY"
    for i, (label, x, y, w, hh) in enumerate(small_layout()):
        h.btn(sp, x, y, w, hh, "small", str(i), 4)
        h.t(h.head("sm%d" % i, 13, h.acol("smallText%d" % i)), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="smallLabel%d" % i, layer=7)
        g.args["smallLabel%d" % i] = label.upper()
    return h.save("fs_aimt_detail")


# ---------------------------------------------------------------------------
# PLAYLISTS: list + options (fs_aimt_pl), entries (fs_aimt_ple)
# ---------------------------------------------------------------------------
# The rail: New / Import side by side, then playlist cards (raised plate, discipline tab on
# the bottom edge, accent outline and tint when picked) that scroll with the wheel.
PL_RAIL_X, PL_RAIL_W = 56.0, 284.0
PL_BTN_Y, PL_BTN_H, PL_BTN_GAP = 124.0, 32.0, 8.0
PL_CARDS = 7
PL_CARD_Y0, PL_CARD_H, PL_CARD_STEP = 190.0, 84.0, 94.0
PL_TAB_W, PL_TAB_H = 112.0, 22.0
PL_STRIP_SEGS, PL_STRIP_H = 4, 5.0
PL_MID_X, PL_MID_W = 388.0, 687.0
PL_ROWS = 9
PL_ROW_Y0, PL_ROW_H = 196.0, 54.0
PL_SIDE_X = 1123.0
PL_SIDE_W = RIGHT_EDGE - PL_SIDE_X
PL_PROG_Y = TOP
PL_ORDER_Y = 248.0
PL_SKIP_Y = 300.0
PL_SHARE_Y = 352.0
PL_EDIT_Y = 412.0
PL_CTA_Y, PL_CTA_H = 732.0, 60.0
PL_RESTART_Y = 798.0
PL_COL_NUM, PL_COL_DOT, PL_COL_NAME = 418.0, 440.0, 460.0
PL_COL_STATE_R = 785.0
PL_PLAYS_L, PL_PLAYS_R = 799.0, 929.0
PL_COL_BEST_R = 1025.0
PL_RM_X, PL_RM_W = 1039.0, 36.0
PL_ADD_W, PL_ADD_H = 220.0, 48.0
STEP_ARROW_W = 36.0


def stepper_rects(x_right, value_w, y, hh=44.0):
    """(prev, value-centre-x, next) for a < value > stepper ending at x_right."""
    nx = x_right - STEP_ARROW_W
    vx = nx - value_w
    px = vx - STEP_ARROW_W
    return (px, y, STEP_ARROW_W, hh), vx + value_w / 2.0, (nx, y, STEP_ARROW_W, hh)


def pl_order_stepper():
    return stepper_rects(RIGHT_EDGE, 140.0, PL_ORDER_Y)


def pl_btn_rects():
    w = (PL_RAIL_W - PL_BTN_GAP) / 2.0
    return (PL_RAIL_X, PL_BTN_Y, w, PL_BTN_H), (PL_RAIL_X + w + PL_BTN_GAP, PL_BTN_Y, w, PL_BTN_H)


def pl_card_rect(i):
    return PL_RAIL_X, PL_CARD_Y0 + i * PL_CARD_STEP, PL_RAIL_W, PL_CARD_H


def pl_row_rect(i):
    return PL_MID_X, PL_ROW_Y0 + i * PL_ROW_H, PL_MID_W, PL_ROW_H


def pl_plays_buttons(i):
    x, y, w, hh = pl_row_rect(i)
    by = y + (hh - 44.0) / 2.0
    return (PL_PLAYS_L, by, 32.0, 44.0), (PL_PLAYS_R - 32.0, by, 32.0, 44.0)


def pl_edit_layout():
    return [("Rename", PL_SIDE_X, 140.0), ("Delete", PL_SIDE_X + 150.0, 140.0)]


def pl_copy_rect():
    return RIGHT_EDGE - 64.0, PL_SHARE_Y + 4.0, 64.0, 36.0


def pl_skip_rect():
    return RIGHT_EDGE - 95.0, PL_SKIP_Y + 4.0, 95.0, 36.0


def build_pl():
    h = AimtHud()
    g = h.g
    sp = h.root()
    st_cap = h.head("cap", 11, h.c_dim)
    (nx, ny, nw, nh), (ix, iy, iw, ih) = pl_btn_rects()
    h.btn(sp, nx, ny, nw, nh, "new", "", 3, lr=True)
    h.t(h.head("new", 13, h.acol("newText")), nx + nw / 2.0, ny + nh / 2.0, 0.5, 0.5, literal="NEW PLAYLIST", layer=6)
    h.btn(sp, ix, iy, iw, ih, "imp", "", 3)
    h.t(h.head("imp", 13, h.acol("impText")), ix + iw / 2.0, iy + ih / 2.0, 0.5, 0.5, literal="IMPORT CODE", layer=6)
    h.t(st_cap, PL_RAIL_X, PL_CARD_Y0 - 16.0, literal="PLAYLISTS", layer=4)
    st_lo = h.head("cnlo", 22, h.c_faint)
    for i in range(PL_CARDS):
        x, y, w, hh = pl_card_rect(i)
        clip = h.cut_clip(sp, x, y, w, hh, 10.0, br=False)
        body = h.sp_box(sp, x, y, w, hh)
        h.image(body, h.acol("cardBg%d" % i), 2, clip=clip)
        h.grad_uv(h.image(body, h.acol("cardGrA%d" % i), 3, art=h.grad_lr, clip=clip), lr=True)
        h.grad_uv(h.image(body, h.acol("cardGrB%d" % i), 3, art=h.grad_lr, clip=clip), lr=True, flip=True)
        h.outline(sp, x, y, w, hh, 10.0, h.acol("cardEdge%d" % i), 4, br=False, px=2.0)
        h.t(h.head("cn%d" % i, 17, h.acol("cardText%d" % i)), x + 14.0, y + 24.0, arg="cardName%d" % i, layer=5)
        h.num(sp, st_lo, h.head("cnum%d" % i, 22, h.acol("cardNumCol%d" % i)), x + w - 14.0, y + 24.0,
              "cardTotal%d" % i, "cardDone%d" % i, layer=5)
        h.t(h.body("ccap%d" % i, 13, h.acol("cardCapCol%d" % i)), x + 14.0, y + hh - 22.0, arg="cardCap%d" % i, layer=5)
        for k in range(PL_STRIP_SEGS):
            h.quad_args("cardSeg%d_%d" % (i, k), h.acol("cardSegCol%d_%d" % (i, k)), 5)
    h.quad_args("cardScroll", h.acol("cardScrollCol"), 4)

    X = PL_SIDE_X
    h.t(st_cap, X, PL_PROG_Y, literal="PROGRESS", layer=4)
    h.t(h.head("prog", 56, h.c_white), X, PL_PROG_Y + 46.0, arg="progText", layer=4)
    h.t(h.body("progs", 15, h.c_dim), RIGHT_EDGE, PL_PROG_Y + 54.0, 1.0, 0.5, arg="progSub", layer=4)
    h.r(X, PL_PROG_Y + 82.0, PL_SIDE_W, 6.0, h.col(WHITE, 0.12), 3)
    h.quad_args("progFill", h.acol("progFillCol"), 4)
    h.quad_args("progNext", h.acol("progNextCol"), 4)
    h.rule(sp, X, PL_ORDER_Y - 14.0, PL_SIDE_W, h.c_stroke, 3, t=1.0)

    st_lab = h.body("lab", 17, h.c_dim)
    cy = PL_ORDER_Y + 22.0
    h.t(st_lab, X, cy, literal="Order", layer=4)
    prev, vcx, nxt = pl_order_stepper()
    h.chev(sp, prev[0] + prev[2] / 2.0, cy, True, h.acol("ordPrevCol"), 4)
    h.chev(sp, nxt[0] + nxt[2] / 2.0, cy, False, h.acol("ordNextCol"), 4)
    h.t(h.head("ordv", 15, h.c_white), vcx, cy, 0.5, 0.5, arg="orderText", layer=4)

    cy = PL_SKIP_Y + 22.0
    h.t(st_lab, X, cy, literal="Skip results between runs", layer=4)
    sx, sy, sw, shh = pl_skip_rect()
    h.seg_toggle(sp, sx, cy, "skip", 4)

    cy = PL_SHARE_Y + 22.0
    h.t(st_lab, X, cy, literal="Share code", layer=4)
    h.plate(sp, X + 110.0, PL_SHARE_Y + 4.0, PL_SIDE_W - 110.0 - 72.0, 36.0, 2, c=CUT_S, br=False, fill=h.col(C_DARK, 0.34), edge=h.c_stroke)
    h.t(h.head("share", 13, h.c_text), X + 122.0, cy, 0.0, 0.5, arg="shareText", layer=4)
    cx_, cy_, cw_, ch_ = pl_copy_rect()
    h.btn(sp, cx_, cy_, cw_, ch_, "copy", "", 2)
    h.t(h.head("copy", 13, h.acol("copyText")), cx_ + cw_ / 2.0, cy, 0.5, 0.5, literal="COPY", layer=5)

    for key, (label, x, w) in zip(("rename", "delete"), pl_edit_layout()):
        h.btn(sp, x, PL_EDIT_Y + 4.0, w, 36.0, key, "", 2)
        h.t(h.head(key, 13, h.acol(key + "Text")), x + w / 2.0, PL_EDIT_Y + 22.0, 0.5, 0.5, literal=label.upper(), layer=5)

    h.t(h.body("resume", 15, h.c_desc), X, PL_CTA_Y - 20.0, arg="resumeText", layer=4)
    h.btn(sp, X, PL_CTA_Y, PL_SIDE_W, PL_CTA_H, "cta", "", 2, c=10.0, lr=True, stripes=True)
    h.t(h.head("cta", 26, h.c_white), X + PL_SIDE_W / 2.0, PL_CTA_Y + PL_CTA_H / 2.0, 0.5, 0.5, arg="ctaText", layer=5)
    h.t(h.head("rs", 13, h.acol("restartText")), X + PL_SIDE_W / 2.0, PL_RESTART_Y + 22.0, 0.5, 0.5, arg="restartLabel", layer=4)
    return h.save("fs_aimt_pl")


def build_ple():
    h = AimtHud()
    sp = h.root()
    X, W = PL_MID_X, PL_MID_W
    h.t(h.head("pn", 38, h.c_white), X, TOP + 18.0, arg="plName", layer=4)
    h.t(h.body("pp", 15, h.c_desc), X + W, TOP + 22.0, 1.0, 0.5, arg="plProgress", layer=4)
    h.rule(sp, X, PL_ROW_Y0 - 14.0, W, h.acol("plRuleCol"), 3)
    row_frames(h, "e", W, PL_ROW_H - 2.0)
    st_zero = h.head("ez", 18, h.c_zero)
    st_tag = h.head("etag", 11, h.c_white)
    for i in range(PL_ROWS):
        x, y, w, hh = pl_row_rect(i)
        cy = y + hh / 2.0
        for a in range(3):
            h.r(x + 6.0, cy - 5.0 + a * 4.5, 10.0, 1.5, h.acol("eGrip%d" % i), 2)
        h.num(sp, h.head("en%d" % i, 18, h.acol("eNumCol%d" % i)), st_zero, PL_COL_NUM + 18.0, cy, "eNum%d" % i, "eNumZ%d" % i, layer=4)
        h.diamond(sp, PL_COL_DOT + 4.0, cy, 4.0, h.acol("eBar%d" % i), 3)
        h.t(h.body("ename%d" % i, 17, h.acol("eText%d" % i)), PL_COL_NAME, cy, arg="eName%d" % i, layer=4)
        h.tag(sp, PL_COL_STATE_R - 64.0, cy - 10.0, 64.0, 20.0, h.acol("eStateBg%d" % i), st_tag, 4, arg="eState%d" % i)
        minus, plus = pl_plays_buttons(i)
        h.chev(sp, minus[0] + minus[2] / 2.0, cy, True, h.acol("eMinusCol%d" % i), 3, w=5.0, hh=10.0)
        h.chev(sp, plus[0] + plus[2] / 2.0, cy, False, h.acol("ePlusCol%d" % i), 3, w=5.0, hh=10.0)
        h.t(h.head("eplays", 18, h.c_white), (PL_PLAYS_L + PL_PLAYS_R) / 2.0, cy, 0.5, 0.5, arg="ePlays%d" % i, layer=4)
        h.num(sp, h.head("ebest%d" % i, 18, h.acol("eBestCol%d" % i)), st_zero, PL_COL_BEST_R, cy, "eBest%d" % i, "eBestZ%d" % i, layer=4)
        rx = PL_RM_X + PL_RM_W / 2.0
        h.sp_seg(sp, rx - 5.0, cy - 5.0, rx + 5.0, cy + 5.0, 2.0, h.acol("eRmCol%d" % i), 4)
        h.sp_seg(sp, rx + 5.0, cy - 5.0, rx - 5.0, cy + 5.0, 2.0, h.acol("eRmCol%d" % i), 4)
    hold = h.holder_at("addPos")
    add_col = h.acol("addText")
    h.plate(hold, 0.0, 0.0, PL_ADD_W, PL_ADD_H, 2, c=CUT_S, fill=h.acol("addBg"), edge=h.c_stroke2)
    h.sp_rect(hold, 18.0, PL_ADD_H / 2.0 - 1.0, 12.0, 2.0, add_col, 5)
    h.sp_rect(hold, 23.0, PL_ADD_H / 2.0 - 6.0, 2.0, 12.0, add_col, 5)
    h.sp_text(hold, h.head("add", 14, add_col), 40.0, PL_ADD_H / 2.0, 0.0, 0.5, literal="ADD SCENARIOS", layer=5)
    h.t(h.body("eEmpty", 16, h.c_desc), X + W / 2.0, PL_ROW_Y0 + 100.0, 0.5, 0.5, arg="entriesEmpty", layer=4)
    h.quad_args("plScroll", h.acol("plScrollCol"), 4)
    h.t(h.body("ef", 14, h.c_faint), X, 836.0, arg="footText", layer=4)
    return h.save("fs_aimt_ple")


# ---------------------------------------------------------------------------
# STATS: summary, discipline time, most played, scenario column (fs_aimt_stats);
# activity heatmap (fs_aimt_heat). Score lines use fs_aimt_line.
# ---------------------------------------------------------------------------
ST_LEFT_X, ST_LEFT_W = LEFT_X, 660.0
ST_TILES = ["RUNS", "TIME PLAYED", "SCENARIOS PLAYED", "NEW BESTS THIS WEEK"]
ST_TILE_Y, ST_TILE_H = 150.0, 70.0
HEAT_Y = 256.0
HEAT_COLS, HEAT_ROWS = 26, 7
HEAT_GRID_Y, HEAT_CELL_H, HEAT_GAP = 274.0, 16.0, 4.0
ST_COL_W = 306.0
ST_DISC_X = ST_LEFT_X
ST_MOST_X = ST_LEFT_X + ST_COL_W + 48.0
ST_DISC_Y = 452.0
ST_DISC_STEP = 46.0
ST_MOST_ROWS = 6
ST_RIGHT_X = 780.0
ST_RIGHT_W = RIGHT_EDGE - ST_RIGHT_X
ST_PILLS = ["Score", "Accuracy", "Kills", "Damage efficiency", "Skill"]
ST_PILL_Y = 262.0
ST_CHART_Y, ST_CHART_H = 316.0, 214.0
ST_RUNS = 6
ST_RUNS_HEAD_Y = 560.0
ST_RUNS_Y0, ST_RUNS_STEP = 576.0, 40.0
ST_RUN_COLS = [("RECENT RUNS", 0.0), ("SCORE", 0.30), ("ACCURACY", 0.50), ("KILLS", 0.68), ("VERSION", 0.84)]
ST_STAT_SLOTS = [("BEST", ST_RIGHT_X), ("LAST 10 AVERAGE", ST_RIGHT_X + 250.0), ("BEST ACCURACY", ST_RIGHT_X + 500.0)]


def heat_cell(c, r):
    cw = (ST_LEFT_W - (HEAT_COLS - 1) * HEAT_GAP) / HEAT_COLS
    return ST_LEFT_X + c * (cw + HEAT_GAP), HEAT_GRID_Y + r * (HEAT_CELL_H + HEAT_GAP), cw, HEAT_CELL_H


def st_chart_rect():
    return ST_RIGHT_X, ST_CHART_Y, ST_RIGHT_W, ST_CHART_H


def st_pill_layout():
    out = []
    x = ST_RIGHT_X
    for label in ST_PILLS:
        w = text_w(label, 14, bold=True) + 34.0
        out.append((label, x, ST_PILL_Y, w, 32.0))
        x += w + 6.0
    return out


def st_scn_button():
    return ST_RIGHT_X, TOP, 560.0, 44.0


def build_stats():
    h = AimtHud()
    sp = h.root()
    st_cap = h.head("cap", 11, h.c_dim)
    h.t(h.head("ttl", 22, h.c_white), ST_LEFT_X, TOP + 4.0, literal="YOUR TRAINING", layer=3)
    tw = (ST_LEFT_W - 3 * 10.0) / 4.0
    for i, label in enumerate(ST_TILES):
        x = ST_LEFT_X + i * (tw + 10.0)
        h.plate(sp, x, ST_TILE_Y, tw, ST_TILE_H, 1, c=8.0, br=False, fill=h.c_plate2, edge=h.c_stroke)
        h.t(st_cap, x + 12.0, ST_TILE_Y + 18.0, literal=label, layer=4)
        h.t(h.head("sum%d" % i, 26, h.c_gold if i == 3 else h.c_white), x + 12.0, ST_TILE_Y + 46.0, arg="tile%d" % i, layer=4)

    h.t(st_cap, ST_DISC_X, ST_DISC_Y, literal="TIME BY DISCIPLINE", layer=3)
    st_dn = h.body("dn", 16, h.c_text)
    st_dp = h.head("dp", 15, h.c_white)
    for i in range(5):
        y = ST_DISC_Y + 32.0 + i * ST_DISC_STEP
        h.diamond(sp, ST_DISC_X + 4.0, y, 4.0, h.col(DISC[DISC_ORDER[i + 1]]), 3)
        h.t(st_dn, ST_DISC_X + 16.0, y, literal=DISC_LABELS[i + 1], layer=3)
        h.t(st_dp, ST_DISC_X + ST_COL_W, y, 1.0, 0.5, arg="discPct%d" % i, layer=3)
        h.r(ST_DISC_X, y + 14.0, ST_COL_W, 5.0, h.col(WHITE, 0.10), 2)
        h.quad_args("discFill%d" % i, h.col(DISC[DISC_ORDER[i + 1]]), 3)

    h.t(st_cap, ST_MOST_X, ST_DISC_Y, literal="MOST PLAYED", layer=3)
    st_mn = h.body("mname", 16, h.c_text)
    for i in range(ST_MOST_ROWS):
        cy = ST_DISC_Y + 38.0 + i * 40.0
        h.diamond(sp, ST_MOST_X + 4.0, cy, 4.0, h.acol("mostBar%d" % i), 2)
        h.t(st_mn, ST_MOST_X + 16.0, cy, arg="mostName%d" % i, layer=3)
        h.t(st_dp, ST_MOST_X + ST_COL_W, cy, 1.0, 0.5, arg="mostRuns%d" % i, layer=3)
    h.t(h.body("mempty", 15, h.c_desc), ST_MOST_X, ST_DISC_Y + 38.0, arg="mostEmpty", layer=3)

    X = ST_RIGHT_X
    bx, by, bw, bh = st_scn_button()
    h.plate(sp, bx, by, bw, bh, 1, c=CUT_S, br=False, fill=h.col(C_DARK, 0.34), edge=h.acol("scnEdge"))
    h.diamond(sp, bx + 16.0, by + bh / 2.0, 4.5, h.acol("scnDia"), 4)
    h.t(h.body("sn", 17, h.c_white, True), bx + 30.0, by + bh / 2.0, arg="scnName", layer=4)
    h.chev(sp, bx + bw - 18.0, by + bh / 2.0, False, h.c_dim, 4, w=6.0, hh=10.0)
    st_zero = h.head("svz", 30, h.c_zero)
    for i, (label, lx) in enumerate(ST_STAT_SLOTS):
        h.t(st_cap, lx, 196.0, literal=label, layer=3)
        h.num(sp, h.head("sv%d" % i, 30, h.c_gold if i == 0 else h.c_white), st_zero, lx, 226.0, "scnStat%d" % i, "scnStatZ%d" % i, ax=0.0, layer=3)
    for i, (label, x, y, w, hh) in enumerate(st_pill_layout()):
        h.para(sp, x, y, w, hh, 8.0, h.acol("pillBg%d" % i), 3)
        h.t(h.body("pill%d" % i, 14, h.acol("pillText%d" % i), True), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)
    cx, cy, cw, ch = st_chart_rect()
    for k in (0, 1, 2, 3, 4):
        h.r(cx, cy + ch * k / 4.0 - (1.0 if k == 4 else 0.0), cw, 1.0, h.c_fill8, 2)
    hold = h.holder("bestLinePos", cw, 2.0)
    h.dashed_h(0.0, 0.0, cw, h.acol("bestLineCol"), 4, dash=10.0, gap=8.0, t=1.5, parent=hold)
    h.t_at(h.head("blab", 12, h.acol("bestLineCol")), "bestLabelPos", 1.0, 1.0, literal="BEST", layer=4)
    h.t(h.body("cempty", 15, h.c_desc), cx + cw / 2.0, cy + ch / 2.0, 0.5, 0.5, arg="chartEmpty", layer=4)
    st_rh = h.head("rh", 11, h.c_faint)
    for label, fx in ST_RUN_COLS:
        h.t(st_rh, X + fx * ST_RIGHT_W, ST_RUNS_HEAD_Y, literal=label, layer=3)
    h.r(X, ST_RUNS_Y0 - 2.0, ST_RIGHT_W, 1.0, h.c_stroke, 3)
    st_rc = h.body("rc", 16, h.c_text)
    st_rv = h.body("rv", 15, h.c_dim)
    for i in range(ST_RUNS):
        y = ST_RUNS_Y0 + i * ST_RUNS_STEP + ST_RUNS_STEP / 2.0
        for c, (label, fx) in enumerate(ST_RUN_COLS):
            if c == 1:
                st = h.head("rs%d" % i, 17, h.acol("runScoreCol%d" % i))
            elif c == 4:
                st = st_rv
            elif c in (2, 3):
                st = h.head("rnum", 17, h.c_white)
            else:
                st = st_rc
            h.t(st, X + fx * ST_RIGHT_W, y, arg="run%d_%d" % (i, c), layer=3)
    return h.save("fs_aimt_stats")


def build_heat():
    h = AimtHud()
    h.t(h.head("cap", 11, h.c_dim), ST_LEFT_X, HEAT_Y, literal="LAST 26 WEEKS", layer=3)
    for c in range(HEAT_COLS):
        for r in range(HEAT_ROWS):
            x, y, w, hh = heat_cell(c, r)
            h.r(x, y, w, hh, h.acol("hc%d_%d" % (c, r)), 2)
    st = h.body("leg", 13, h.c_dim)
    right = ST_LEFT_X + ST_LEFT_W
    h.t(st, right, HEAT_Y, 1.0, 0.5, literal="More", layer=3)
    sq0 = right - 44.0 - 4 * 16.0
    for i, a in enumerate((0.08, 0.35, 0.65, 1.0)):
        col = h.col(WHITE, 0.08) if i == 0 else h.col(C_ACCENT, a)
        h.r(sq0 + i * 16.0, HEAT_Y - 6.0, 12.0, 12.0, col, 2)
    h.t(st, sq0 - 8.0, HEAT_Y, 1.0, 0.5, literal="Less", layer=3)
    return h.save("fs_aimt_heat")


# ---------------------------------------------------------------------------
# BENCHMARKS: benchmark + tier rail, overall rank header, scenario table
# ---------------------------------------------------------------------------
BM_RAIL_Y0, BM_RAIL_STEP, BM_RAIL_ROWS = 160.0, 56.0, 6
BM_TIER_CAP_Y = 520.0
BM_TIER_Y0, BM_TIER_STEP, BM_TIERS = 540.0, 40.0, 4
BM_BOARD_Y, BM_BOARD_H = 712.0, 40.0
BM_ONLINE_Y = 770.0
BM_X = 300.0
BM_HEAD_Y = 150.0
BM_RANKBAR_X, BM_RANKBAR_W, BM_RANKBAR_Y = RIGHT_EDGE - 440.0 + 96.0, 440.0 - 96.0 - 20.0, TOP + 82.0
BM_TABLE_HEAD_Y = 258.0
BM_ROWS = 18
BM_ROW_Y0, BM_ROW_H = 276.0, 32.0
BM_COL_CAT, BM_COL_SCN, BM_COL_BEST, BM_COL_RANK = BM_X, 476.0, 1010.0, 1040.0
BM_BAR_X, BM_BAR_W = 1176.0, 200.0
BM_HEADS = [("Category", BM_COL_CAT, 0.0), ("Scenario", BM_COL_SCN, 0.0), ("Best", BM_COL_BEST, 1.0),
            ("Rank", BM_COL_RANK, 0.0), ("Progress", BM_BAR_X, 0.0), ("Energy", RIGHT_EDGE, 1.0)]


def bm_rail_rect(i):
    return LEFT_X, BM_RAIL_Y0 + i * BM_RAIL_STEP, LEFT_W, BM_RAIL_STEP


def bm_tier_rect(i):
    return LEFT_X, BM_TIER_Y0 + i * BM_TIER_STEP, LEFT_W, BM_TIER_STEP


def bm_board_rect():
    return LEFT_X, BM_BOARD_Y, LEFT_W, BM_BOARD_H


def bm_row_rect(i):
    return BM_X - 8.0, BM_ROW_Y0 + i * BM_ROW_H, RIGHT_EDGE - BM_X + 16.0, BM_ROW_H


BM_RANK_PLATE = (RIGHT_EDGE - 440.0, TOP, 440.0, 116.0)


def build_bench():
    h = AimtHud()
    sp = h.root()
    cap = h.head("cap", 11, h.c_dim)
    h.t(cap, LEFT_X, TOP + 8.0, literal="BENCHMARKS", layer=3)
    rail_highlights(h, "bm", LEFT_W + 2.0 * ITEM_INSET, BM_RAIL_STEP - 6.0)
    for i in range(BM_RAIL_ROWS):
        x, y, w, hh = bm_rail_rect(i)
        h.t(h.body("bmn%d" % i, 16, h.acol("bmCol%d" % i), True), x + 8.0, y + hh / 2.0, arg="bm%d" % i, layer=3)
    h.t(cap, LEFT_X, BM_TIER_CAP_Y, literal="TIER", layer=3)
    rail_highlights(h, "tier", LEFT_W + 2.0 * ITEM_INSET, BM_TIER_STEP - 4.0)
    for i in range(BM_TIERS):
        x, y, w, hh = bm_tier_rect(i)
        h.diamond(sp, x + 8.0, y + hh / 2.0, 4.5, h.acol("tierDia%d" % i), 3)
        h.t(h.body("tier%d" % i, 16, h.acol("tierCol%d" % i), True), x + 22.0, y + hh / 2.0, arg="tier%d" % i, layer=3)
        h.t(h.head("tierr%d" % i, 13, h.acol("tierRankCol%d" % i)), x + w - 4.0, y + hh / 2.0, 1.0, 0.5, arg="tierRank%d" % i, layer=3)
    bx, by, bw, bh = bm_board_rect()
    h.t(cap, LEFT_X, BM_BOARD_Y - 12.0, literal="COMPARE WITH", layer=3)
    cw = (bw - 4.0) / 2.0
    for k, label in enumerate(("MY BESTS", "ONLINE")):
        h.para(sp, bx + k * (cw + 4.0), by + 6.0, cw, bh - 12.0, 7.0, h.acol("board%dBg" % k), 3)
        h.t(h.head("brd%d" % k, 13, h.acol("board%dText" % k)), bx + k * (cw + 4.0) + cw / 2.0, by + bh / 2.0, 0.5, 0.5, literal=label, layer=4)
    h.t(h.body("onl", 14, h.c_desc), LEFT_X, BM_ONLINE_Y, 0.0, 0.0, arg="onlineText", layer=3)

    h.t(h.head("bn", 36, h.c_white), BM_X, BM_HEAD_Y, arg="bmName", layer=3)
    h.t(h.body("bd", 15, h.c_desc), BM_X, BM_HEAD_Y + 40.0, arg="bmDesc", layer=3)
    h.t(h.body("gl", 15, h.acol("globalCol"), True), BM_X, BM_HEAD_Y + 68.0, arg="globalText", layer=3)
    px, py, pw, ph = BM_RANK_PLATE
    h.plate(sp, px, py, pw, ph, 1, c=CUT, fill=h.c_plate2, edge=h.acol("rankEdge"), edge_px=2.0, tint=h.acol("rankGrad"))
    h.diamond(sp, px + 48.0, py + ph / 2.0, 30.0, h.acol("rankCol"), 3)
    h.diamond(sp, px + 48.0, py + ph / 2.0, 26.0, h.acol("rankInner"), 4)
    h.t(h.head("rkl", 20, h.c_white), px + 48.0, py + ph / 2.0, 0.5, 0.5, arg="rankLetter", layer=5)
    h.t(cap, px + 96.0, py + 22.0, literal="OVERALL RANK", layer=3)
    h.t(h.head("rk", 28, h.c_white), px + 96.0, py + 48.0, arg="rankName", layer=3)
    h.t(h.head("en", 15, h.c_white), px + pw - 16.0, py + 48.0, 1.0, 0.5, arg="energyText", layer=3)
    h.r(BM_RANKBAR_X, BM_RANKBAR_Y, BM_RANKBAR_W, 6.0, h.col(WHITE, 0.14), 2)
    h.quad_args("rankFill", h.acol("rankFillCol"), 3)
    h.t(h.body("nx", 13, h.c_dim), BM_RANKBAR_X, BM_RANKBAR_Y + 18.0, 0.0, 0.5, arg="nextText", layer=3)
    return h.save("fs_aimt_bench")


def build_benchrows():
    h = AimtHud()
    sp = h.root()
    hd = h.head("hd", 11, h.c_faint)
    for i, (label, x, ax) in enumerate(BM_HEADS):
        h.t(hd, x, BM_TABLE_HEAD_Y, ax, 0.5, arg="head%d" % i, layer=3)
    rx, ry, rw, rh = bm_row_rect(0)
    h.r(rx, BM_ROW_Y0 - 3.0, rw, 1.0, h.c_stroke, 3)
    row_frames(h, "bmr", rw, BM_ROW_H)
    st_zero = h.head("bz", 16, h.c_zero)
    en = h.head("en", 16, h.c_white)
    for i in range(BM_ROWS):
        x, y, w, hh = bm_row_rect(i)
        cy = y + hh / 2.0
        h.diamond(sp, BM_COL_CAT + 4.0, cy, 4.0, h.acol("catDia%d" % i), 3)
        h.t(h.body("c%d" % i, 14, h.acol("catCol%d" % i)), BM_COL_CAT + 16.0, cy, arg="cat%d" % i, layer=3)
        h.t(h.body("s%d" % i, 16, h.acol("scnCol%d" % i)), BM_COL_SCN, cy, arg="scn%d" % i, layer=3)
        h.num(sp, h.head("best%d" % i, 16, h.acol("bestCol%d" % i)), st_zero, BM_COL_BEST, cy, "best%d" % i, "bestZ%d" % i, layer=3)
        h.diamond(sp, BM_COL_RANK + 7.0, cy, 6.0, h.acol("rankDia%d" % i), 3)
        h.t(h.head("r%d" % i, 14, h.acol("rankCol%d" % i)), BM_COL_RANK + 20.0, cy, arg="rank%d" % i, layer=3)
        h.quad_args("track%d" % i, h.acol("trackCol%d" % i), 2)
        h.quad_args("fill%d" % i, h.acol("fillCol%d" % i), 3)
        h.t(en, RIGHT_EDGE, cy, 1.0, 0.5, arg="en%d" % i, layer=3)
    h.t(h.body("empty", 16, h.c_desc), (BM_X + RIGHT_EDGE) / 2.0, 560.0, 0.5, 0.5, arg="emptyText", layer=4)
    return h.save("fs_aimt_benchrows")


# ---------------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------------
SET_SECTIONS = ["Runs", "HUD", "Sound", "Targets", "Results", "Practice tools"]
SET_SEC_Y0, SET_SEC_STEP = TOP, 44.0
SET_APEX_Y = 760.0
SET_ROW_X, SET_ROW_W = 300.0, 720.0
SET_ROWS = 6
SET_ROW_Y0, SET_ROW_H = TOP + 56.0, 60.0
SET_CTRL_R = SET_ROW_X + SET_ROW_W - 16.0
SET_SWITCH_X = SET_CTRL_R - 44.0
SET_CHOICE_W = 140.0
SET_SLIDER_X, SET_SLIDER_W = SET_CTRL_R - 92.0 - 140.0, 140.0
SET_PREV_X = 1080.0
SET_PREV_W = RIGHT_EDGE - SET_PREV_X
SET_PREV_Y, SET_PREV_H = TOP, 208.0
SP_NODES = 4
SP_NODE_W, SP_NODE_H, SP_ARROW = 96.0, 70.0, 24.0
SP_TITLE_Y = SET_PREV_Y + SET_PREV_H + 30.0
SP_DESC_Y = SP_TITLE_Y + 24.0
SP_KV_Y0, SP_KV_STEP, SP_KV = 470.0, 34.0, 3
SP_KEY_Y = 806.0
SET_BTN_Y = 800.0
SET_BTNS = ["Restore defaults", "Restore all settings"]
# custom target colour picker (Settings > Targets, right column)
PK_X, PK_Y, PK_W = 1080.0, 560.0, RIGHT_EDGE - 1080.0
PK_BAR_X = PK_X + 80.0
PK_BAR_W = RIGHT_EDGE - PK_BAR_X
PK_HUE_Y, PK_SHADE_Y, PK_BAR_H = PK_Y + 112.0, PK_Y + 152.0, 20.0
PK_HUE_SEGS, PK_SHADE_SEGS = 12, 8
PK_SW_Y, PK_SW, PK_SW_GAP = PK_Y + 192.0, 44.0, 12.0
PK_SWATCHES = [(240, 72, 72), (240, 138, 44), (245, 197, 24), (63, 191, 131), (56, 214, 240), (76, 141, 240), (165, 122, 240), (242, 244, 248)]
PK_ENTRY = (PK_X + 88.0, PK_Y + 48.0, 200.0, 36.0)


def set_row_rect(i):
    return SET_ROW_X, SET_ROW_Y0 + i * SET_ROW_H, SET_ROW_W, SET_ROW_H


def set_choice(i):
    x, y, w, hh = set_row_rect(i)
    return stepper_rects(SET_CTRL_R, SET_CHOICE_W, y + (hh - 44.0) / 2.0)


def set_buttons():
    return [(label, x, SET_BTN_Y, w, 44.0) for label, x, w in text_button_layout(SET_BTNS, 15, SET_ROW_X, 28.0)]


def set_toggle_x():
    return SET_CTRL_R - 95.0


def set_button_rects():
    return [("Restore defaults", SET_ROW_X, SET_BTN_Y, 220.0, 40.0), ("Restore all settings", SET_ROW_X + 232.0, SET_BTN_Y, 220.0, 40.0)]


def build_settings():
    h = AimtHud()
    g = h.g
    sp = h.root()
    h.t(h.head("seccap", 11, h.c_dim), LEFT_X, SET_SEC_Y0 - 10.0, literal="SECTIONS", layer=4)
    rail_highlights(h, "sec", LEFT_W + 2.0 * ITEM_INSET, SET_SEC_STEP - 6.0)
    for i, label in enumerate(SET_SECTIONS):
        y = SET_SEC_Y0 + i * SET_SEC_STEP + SET_SEC_STEP / 2.0
        h.t(h.body("sec%d" % i, 17, h.acol("secText%d" % i)), LEFT_X + 8.0, y, literal=label, layer=4)
    h.plate(sp, LEFT_X - 4.0, SET_APEX_Y - 10.0, LEFT_W + 8.0, 100.0, 2, c=8.0, br=False, fill=h.c_plate2,
            edge=h.col(C_GOLD, 0.40), tint=h.col(C_GOLD, 0.14))
    h.t(h.body("info", 14, h.c_text), LEFT_X + 8.0, SET_APEX_Y, 0.0, 0.0,
        literal="Sensitivity, FOV, crosshair and\nADS follow your Apex settings.", layer=5)
    h.btn(sp, LEFT_X + 8.0, SET_APEX_Y + 46.0, LEFT_W - 16.0, 32.0, "apex", "", 5)
    h.t(h.head("infob", 13, h.acol("apexText")), LEFT_X + LEFT_W / 2.0, SET_APEX_Y + 62.0, 0.5, 0.5, literal="OPEN APEX SETTINGS", layer=8)

    h.t(h.head("sttl", 34, h.c_white), SET_ROW_X, TOP + 18.0, arg="sectionTitle", layer=4)
    row_frames(h, "set", SET_ROW_W, SET_ROW_H - 4.0)
    st_val = h.head("slv", 18, h.c_white)
    for i in range(SET_ROWS):
        x, y, w, hh = set_row_rect(i)
        cy = y + hh / 2.0
        h.t(h.body("rl%d" % i, 17, h.acol("rowLabelCol%d" % i)), x + 16.0, cy, arg="rowLabel%d" % i, layer=4)
        h.seg_toggle(sp, set_toggle_x(), cy, "tg%d" % i, 4)
        prev, vcx, nxt = set_choice(i)
        h.chev(sp, prev[0] + prev[2] / 2.0, cy, True, h.acol("chPrevCol%d" % i), 3)
        h.chev(sp, nxt[0] + nxt[2] / 2.0, cy, False, h.acol("chNextCol%d" % i), 3)
        h.t(h.head("chv%d" % i, 15, h.acol("chTextCol%d" % i)), vcx, cy, 0.5, 0.5, arg="chValue%d" % i, layer=4)
        h.r(SET_SLIDER_X, cy - 1.0, SET_SLIDER_W, 2.0 * PX, h.acol("slTrack%d" % i), 2)
        h.quad_args("slFill%d" % i, h.acol("slFillCol%d" % i), 3)
        h.quad_args("slKnob%d" % i, h.acol("slKnobCol%d" % i), 4)
        h.t(st_val, SET_CTRL_R, cy, 1.0, 0.5, arg="slValue%d" % i, layer=4)
    h.t(h.body("chip", 15, h.c_gold), SET_ROW_X + 16.0, SET_ROW_Y0 + SET_ROWS * SET_ROW_H + 24.0, arg="chipText", layer=4)
    for i, (label, x, y, w, hh) in enumerate(set_button_rects()):
        h.btn(sp, x, y, w, hh, "btn", str(i), 2)
        h.t(h.head("btn%d" % i, 13, h.acol("btnText%d" % i)), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label.upper(), layer=5)

    X, W = SET_PREV_X, SET_PREV_W
    cx = X + W / 2.0
    h.t(h.head("ptime", 26, h.c_white), cx, SET_PREV_Y + 26.0, 0.5, 0.5, arg="prevTimer", layer=4)
    h.r(cx - 100.0, SET_PREV_Y + 46.0, 200.0, 6.0, h.acol("prevBarTrack"), 3)
    h.r(cx - 100.0, SET_PREV_Y + 46.0, 128.0, 6.0, h.acol("prevBarFill"), 4)
    h.r(cx - 100.0 + 164.0, SET_PREV_Y + 43.0, 3.0, 12.0, h.acol("prevBarMark"), 5)
    h.r(cx - 13.0, SET_PREV_Y + SET_PREV_H / 2.0 - 13.0, 26.0, 26.0, h.acol("prevCrossCol"), 4, art=g.asset("rui/hud/crosshairs/crosshair_circle"))
    tx, ty = X + W * 0.58, SET_PREV_Y + SET_PREV_H * 0.40
    h.r(tx - 6.0, ty - 6.0, 46.0, 46.0, h.acol("prevOutline"), 3, art=h.circle)
    h.r(tx, ty, 34.0, 34.0, h.acol("prevTarget"), 4, art=h.circle)
    h.t(h.head("pdmg", 22, h.acol("prevDmgCol")), tx + 44.0, ty - 4.0, arg="prevDmg", layer=5)
    h.t(h.head("pst", 16, h.acol("prevStatsText")), X + W - 14.0, SET_PREV_Y + 14.0, 1.0, 0.0, arg="prevStats", layer=5)

    # custom colour picker: every widget keys off pkAlpha colours so the script can hide it
    h.t(h.body("pkcap", 15, h.acol("pkLabelCol")), PK_X, PK_Y + 8.0, arg="pkCaption", layer=4)
    h.r(PK_X, PK_Y + 28.0, 72.0, 72.0, h.acol("pkChip"), 3)
    h.t(h.body("pkrgb", 16, h.acol("pkLabelCol"), True), PK_ENTRY[0] + 10.0, PK_ENTRY[1] + PK_ENTRY[3] / 2.0, arg="pkRgb", layer=4)
    h.r(PK_ENTRY[0], PK_ENTRY[1], PK_ENTRY[2], PK_ENTRY[3], h.acol("pkEntryBg"), 2)
    h.t(h.body("pkhl", 14, h.acol("pkLabelCol")), PK_X, PK_HUE_Y + PK_BAR_H / 2.0, arg="pkHueLabel", layer=4)
    h.t(h.body("pksl", 14, h.acol("pkLabelCol")), PK_X, PK_SHADE_Y + PK_BAR_H / 2.0, arg="pkShadeLabel", layer=4)
    for i in range(PK_HUE_SEGS):
        h.quad_args("pkHue%d" % i, h.acol("pkHueCol%d" % i), 3)
    h.quad_args("pkHueKnob", h.acol("pkKnobCol"), 5)
    for i in range(PK_SHADE_SEGS):
        h.quad_args("pkShade%d" % i, h.acol("pkShadeCol%d" % i), 3)
    h.quad_args("pkShadeKnob", h.acol("pkKnobCol"), 5)
    for i in range(len(PK_SWATCHES)):
        h.quad_args("pkSw%d" % i, h.acol("pkSwCol%d" % i), 3)
        h.quad_args("pkSwRing%d" % i, h.acol("pkSwRingCol%d" % i), 2)
    return h.save("fs_aimt_settings")


def sp_node_rect(k):
    x0 = SET_PREV_X + (SET_PREV_W - SP_NODES * SP_NODE_W - (SP_NODES - 1) * SP_ARROW) / 2.0
    return x0 + k * (SP_NODE_W + SP_ARROW), SET_PREV_Y + (SET_PREV_H - SP_NODE_H) / 2.0, SP_NODE_W, SP_NODE_H


def build_setprev():
    """Settings preview panel: the stage (backdrop art, or a run-flow diagram for timing settings),
    then the hovered setting's name, help, now/default/related rows and its keys."""
    h = AimtHud()
    sp = h.root()
    X, W = SET_PREV_X, SET_PREV_W
    h.t(h.head("pcap", 11, h.c_dim), X, SET_PREV_Y - 10.0, literal="PREVIEW", layer=4)
    clip = h.cut_clip(sp, X, SET_PREV_Y, W, SET_PREV_H, 12.0, br=False)
    stage = h.sp_box(sp, X, SET_PREV_Y, W, SET_PREV_H)
    h.image(stage, h.col(C_DARK), 0, clip=clip)
    h.image(stage, h.acol("prevImgCol"), 1, art=h.image_arg("prevImg"), clip=clip)
    h.image(stage, h.acol("prevShade"), 2, clip=clip)
    h.outline(sp, X, SET_PREV_Y, W, SET_PREV_H, 12.0, h.c_stroke, 3, br=False)
    st_cap = h.head("ncap", 11, h.c_text)
    for k in range(SP_NODES):
        x, y, w, hh = sp_node_rect(k)
        h.plate(sp, x, y, w, hh, 4, c=8.0, fill=h.acol("nodeBg%d" % k), edge=h.acol("nodeEdge%d" % k), tint=h.acol("nodeHi%d" % k))
        h.t(h.head("nc%d" % k, 11, h.acol("nodeCapCol%d" % k)), x + w / 2.0, y + 24.0, 0.5, 0.5, arg="nodeCap%d" % k, layer=7)
        h.t(h.head("nv%d" % k, 18, h.acol("nodeValCol%d" % k)), x + w / 2.0, y + 48.0, 0.5, 0.5, arg="nodeVal%d" % k, layer=7)
        if k < SP_NODES - 1:
            ax = x + w + 3.0
            ay = y + hh / 2.0
            h.sp_rect(sp, ax, ay - PX, SP_ARROW - 8.0, 2.0 * PX, h.acol("arrowCol%d" % k), 6)
            h.image(h.sp_pin(sp, (ax + SP_ARROW - 12.0, ay - 4.0), (ax + SP_ARROW - 6.0, ay), (ax + SP_ARROW - 12.0, ay + 4.0)),
                    h.acol("arrowCol%d" % k), 6)
    h.t(h.head("ptitle", 25, h.c_white), X, SP_TITLE_Y, arg="prevTitle", layer=4)
    h.t(h.body("pdesc", 17, h.c_text), X, SP_DESC_Y, 0.0, 0.0, arg="prevDesc", layer=4)
    for k in range(SP_KV):
        y = SP_KV_Y0 + k * SP_KV_STEP
        h.t(h.body("kvl%d" % k, 16, h.c_dim), X, y + SP_KV_STEP / 2.0, arg="kvL%d" % k, layer=4)
        h.t(h.head("kvv%d" % k, 18, h.acol("kvValCol%d" % k)), X + W, y + SP_KV_STEP / 2.0, 1.0, 0.5, arg="kvV%d" % k, layer=4)
        h.r(X, y + SP_KV_STEP, W, 1.0, h.acol("kvRule%d" % k), 3)
    for k in range(2):
        kh = h.holder_at("key%dPos" % k)
        h.sp_rect(kh, 0.0, -9.0, 48.0, 18.0, h.acol("keyBg%d" % k), 5)
        h.sp_text(kh, h.body("kk%d" % k, 12, h.c_ink, True), 24.0, 0.0, 0.5, 0.5, arg="keyCap%d" % k, layer=6)
        h.sp_text(kh, h.body("kl%d" % k, 15, h.c_text), 56.0, 0.0, 0.0, 0.5, arg="keyLabel%d" % k, layer=6)
    return h.save("fs_aimt_setprev")


# ---------------------------------------------------------------------------
# EDITOR (own menu): fs_aimt_editor
# ---------------------------------------------------------------------------
ED_BAR_H = 88.0
ED_TOP = 120.0
ED_SEC_ROWS = 10
ED_SEC_Y0, ED_SEC_STEP = ED_TOP, 40.0
ED_ADD_Y = ED_SEC_Y0 + ED_SEC_ROWS * ED_SEC_STEP + 12.0
ED_MID_X, ED_MID_W = 300.0, 800.0
ED_FIELDS = 16
ED_FIELD_Y0, ED_FIELD_STEP = 164.0, 82.0
ED_RIGHT_X = 1160.0
ED_RIGHT_W = RIGHT_EDGE - ED_RIGHT_X
ED_CHECKS = 4
ED_HELP_Y = 248.0
ED_PREV_Y, ED_PREV_H = 352.0, 170.0
ED_FILE_Y = 540.0
ED_BACK_X = 132.0
ED_NAME_X = 264.0
ED_TOP_TEXT = [("delete", "Delete"), ("copy", "Copy code"), ("saveas", "Save a copy"), ("save", "Save")]
ED_REMOVE_Y = ED_TOP + 2.0
ED_FIELD_STEP_W = 40.0
ED_PLAY_W = 128.0


def ed_field_rect(i):
    col = i % 2
    row = i // 2
    fw = (ED_MID_W - 28.0) / 2.0
    x = ED_MID_X + col * (fw + 28.0)
    y = ED_FIELD_Y0 + row * ED_FIELD_STEP
    return x, y, fw


ED_TOP_BTNS = [("delete", "DELETE", 96.0), ("copy", "COPY CODE", 112.0), ("saveas", "SAVE A COPY", 122.0),
               ("playtest", "TEST IT", 104.0), ("save", "SAVE", 96.0)]


def ed_top_buttons():
    out = []
    x = RIGHT_EDGE
    for key, label, w in reversed(ED_TOP_BTNS):
        x -= w
        out.append((key, label, x, 24.0, w, 40.0))
        x -= 8.0
    return list(reversed(out))


def build_editor():
    h = AimtHud()
    g = h.g
    sp = h.root()
    h.r(0, 0, 1600, 900, h.acol("bgBlur"), 0, art=h.blur)
    h.r(0, 0, 1600, 900, h.col(C_DARK, 0.45), 0)
    h.grad(0, 0, 1600, 160, h.col(C_DARK, 0.6), 1, flip=True)
    for x, y, w, hh in ED_GLASS:
        h.plate(sp, x, y, w, hh, 2, fill=h.col(C_GLASS, 0.62), edge=h.c_stroke)
    cy = 44.0
    h.para(sp, TOP_MARK_X, TOP_CY - 16.0, 32.0, 32.0, 10.0, h.col(C_ACCENT), 6)
    h.chev(sp, ED_BACK_X + 4.0, cy, True, h.acol("backText"), 6, w=6.0, hh=12.0)
    h.t(h.head("back", 15, h.acol("backText")), ED_BACK_X + 16.0, cy, literal="SCENARIOS", layer=6)
    h.r(ED_NAME_X - 20.0, cy - 14.0, 1.0, 28.0, h.c_stroke, 6)
    h.t(h.head("en", 32, h.c_white), ED_NAME_X, cy, arg="scnName", layer=6)
    uns = h.holder_at("unsavedPos")
    h.tag(uns, 0.0, -10.0, 92.0, 20.0, h.col(C_ORANGE), h.head("uns", 11, h.c_white), 7, arg="unsavedText")
    for key, label, x, y, w, hh in ed_top_buttons():
        h.plate(sp, x, y, w, hh, 5, c=CUT_S, fill=h.acol("btnBg_" + key), edge=h.acol("btnEdge_" + key))
        h.t(h.head("tb_" + key, 14, h.acol("btnText_" + key)), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=8)

    h.t(h.head("scap", 11, h.c_dim), LEFT_X, ED_SEC_Y0 - 8.0, literal="SECTIONS", layer=4)
    rail_highlights(h, "sec", LEFT_W + 2.0 * ITEM_INSET, ED_SEC_STEP - 4.0)
    for i in range(ED_SEC_ROWS):
        cy = ED_SEC_Y0 + i * ED_SEC_STEP + ED_SEC_STEP / 2.0
        h.diamond(sp, LEFT_X + 6.0, cy, 4.0, h.acol("secDot%d" % i), 3)
        h.t(h.body("sl%d" % i, 16, h.acol("secText%d" % i)), LEFT_X + 18.0, cy, arg="secLabel%d" % i, layer=4)
        h.t(h.body("sk%d" % i, 13, h.acol("secKindCol%d" % i)), LEFT_X + LEFT_W - 4.0, cy, 1.0, 0.5, arg="secKind%d" % i, layer=4)
    h.plate(sp, LEFT_X, ED_ADD_Y, LEFT_W, 40.0, 3, c=CUT_S, fill=h.acol("addBg"), edge=h.c_stroke2)
    h.t(h.head("add", 12, h.acol("addText")), LEFT_X + LEFT_W / 2.0, ED_ADD_Y + 20.0, 0.5, 0.5, literal="ADD A TARGET OR PATTERN", layer=6)

    h.t(h.body("ban", 15, h.c_dim), ED_MID_X, ED_TOP + 16.0, arg="bannerText", layer=4)
    h.t(h.head("rmsec", 13, h.acol("removeText")), ED_MID_X + ED_MID_W, ED_TOP + 16.0, 1.0, 0.5, arg="removeLabel", layer=4)
    h.r(ED_MID_X, ED_TOP + 32.0, ED_MID_W, 1.0, h.c_stroke, 4)

    X, W = ED_RIGHT_X, ED_RIGHT_W
    for i in range(ED_CHECKS):
        cy = ED_TOP + 16.0 + i * 28.0
        h.diamond(sp, X + 4.0, cy, 4.0, h.acol("chkDot%d" % i), 3)
        h.t(h.body("chk", 15, h.c_text), X + 16.0, cy, arg="chkText%d" % i, layer=4)
    h.t(h.body("ver", 14, h.c_dim), X, ED_TOP + 16.0 + ED_CHECKS * 28.0, arg="hashText", layer=4)
    h.t(h.body("help", 15, h.c_desc), X, ED_HELP_Y, 0.0, 0.0, arg="helpText", layer=4)
    h.plate(sp, X, ED_PREV_Y, W, ED_PREV_H, 1, c=8.0, br=False, fill=h.col(C_DARK, 0.30), edge=h.c_stroke)
    h.t(h.head("pcap", 11, h.c_faint), X + 12.0, ED_PREV_Y + 14.0, arg="prevCaption", layer=4)
    # target preview: body quad, two end caps (capsule), head (humanoid); script sizes them
    h.quad_args("pvBody", h.acol("pvCol"), 4)
    h.quad_args("pvCapA", h.acol("pvCapCol"), 4, art=h.circle)
    h.quad_args("pvCapB", h.acol("pvCapCol"), 4, art=h.circle)
    h.quad_args("pvHead", h.acol("pvHeadCol"), 4, art=h.circle)
    h.plate(sp, X, ED_FILE_Y, W, BOTTOM - ED_FILE_Y, 1, c=8.0, br=False, fill=h.col(C_DARK, 0.40), edge=h.c_stroke)
    h.t(h.style("mono", "CourierNew", 18, h.c_desc), X + 14.0, ED_FILE_Y + 12.0, 0.0, 0.0, arg="fileText", layer=4)
    return h.save("fs_aimt_editor")


def ed_field_steps(i):
    x, y, fw = ed_field_rect(i)
    return (x, y + 20.0, ED_FIELD_STEP_W, 40.0), (x + fw - ED_FIELD_STEP_W, y + 20.0, ED_FIELD_STEP_W, 40.0)


def build_edf():
    """The editor field grid: label, range, box, value, < > steppers, note."""
    h = AimtHud()
    sp = h.root()
    st_k = h.body("fk", 14, h.c_label)
    st_r = h.body("fr", 13, h.c_faint)
    for i in range(ED_FIELDS):
        x, y, fw = ed_field_rect(i)
        h.t(st_k, x, y + 8.0, arg="fKey%d" % i, layer=4)
        h.t(st_r, x + fw, y + 8.0, 1.0, 0.5, arg="fRange%d" % i, layer=4)
        h.plate(sp, x, y + 20.0, fw, 40.0, 1, c=CUT_S, br=False, fill=h.acol("fBg%d" % i))
        h.r(x, y + 58.0, fw, 2.0, h.acol("fLine%d" % i), 3)
        prev, nxt = ed_field_steps(i)
        h.chev(sp, prev[0] + prev[2] / 2.0, y + 40.0, True, h.acol("fPrevCol%d" % i), 4)
        h.chev(sp, nxt[0] + nxt[2] / 2.0, y + 40.0, False, h.acol("fNextCol%d" % i), 4)
        h.t(h.body("fv%d" % i, 16, h.acol("fValCol%d" % i), True), x + fw / 2.0, y + 40.0, 0.5, 0.5, arg="fVal%d" % i, layer=4)
        h.t(h.body("fn%d" % i, 13, h.acol("fNoteCol%d" % i)), x, y + 70.0, arg="fNote%d" % i, layer=4)
    return h.save("fs_aimt_edf")


# ---------------------------------------------------------------------------
# RESULTS (own menu): fs_aimt_results + fs_aimt_rhist; lines via fs_aimt_line
# ---------------------------------------------------------------------------
RS_L = (40.0, 54.0, 984.0, 792.0)
RS_RP = (1040.0, 54.0, 520.0, 792.0)
RS_X = 68.0
RS_R = 1532.0
RS_TABS = ["RUN", "SCORE BREAKDOWN", "HISTORY"]
RS_TAB_Y, RS_TAB_H = 296.0, 44.0
RS_PILLS = [("Score", "GOLD"), ("Accuracy", "RARE"), ("Anti-mirror sync", "FLOW"), ("Kills", "GREEN"), ("Damage eff.", "EPIC"),
            ("Sens scale", "ORANGE")]
RS_PILL_Y = 358.0
RS_CHART = (RS_X, 412.0, 928.0, 320.0)
RS_CHART_SK_H = 226.0
RS_GRID = 5
RS_SK_Y, RS_SK_H, RS_SK_GAP = 676.0, 92.0, 10.0
RS_SKILLS = 3
RS_SPARK_W, RS_SPARK_H = 120.0, 34.0
RS_CALC_ROWS = 9
RS_CALC_Y0, RS_CALC_H = 358.0, 44.0
RS_CALC_W = 720.0
RS_HIST = (RS_X, 386.0, 928.0, 346.0)
RS_STATS_X = 1068.0
RS_STAT_ROWS = 8
RS_STATS_Y0, RS_STATS_STEP = 92.0, 46.0
RS_BOARD = (1060.0, 494.0, 480.0, 92.0)
RS_PLAY_W = 480.0


def rs_tab_layout():
    out = []
    x = RS_X
    for label in RS_TABS:
        w = text_w(label, 20, head=True) + 8.0
        out.append((label, x, RS_TAB_Y, w, RS_TAB_H))
        x += w + 28.0
    return out


def rs_pill_w(label):
    return 34.0 + text_w(label, 14, bold=True)


def rs_pill_layout():
    out = []
    x = RS_X
    for label, key in RS_PILLS:
        w = rs_pill_w(label)
        out.append((label, key, x, RS_PILL_Y, w, 32.0))
        x += w + 6.0
    return out


def rs_skill_rect(k):
    w = (RS_CHART[2] - RS_SK_GAP * (RS_SKILLS - 1)) / RS_SKILLS
    return RS_X + k * (w + RS_SK_GAP), RS_SK_Y, w, RS_SK_H


def rs_buttons():
    return [("replay", 1060.0, 668.0, RS_PLAY_W, 64.0), ("next", 1060.0, 744.0, 236.0, 44.0),
            ("freeplay", 1304.0, 744.0, 236.0, 44.0), ("back", 1060.0, 798.0, 480.0, 36.0)]


def build_results():
    h = AimtHud()
    g = h.g
    sp = h.root()
    for x, y, w, hh in (RS_L, RS_RP):
        h.plate(sp, x, y, w, hh, 1, blur=h.c_white, fill=h.col(C_GLASS, 0.70), edge=h.c_stroke)
    h.mode_tag("modeTag", h.head("modeTag", 13, h.acol("modeTagCol")), 4)
    for key in ("disc", "diff"):
        h.tag2(key + "Tag", None, 4)
    h.pips("diffPip", 7)
    h.t(h.body("sub", 15, h.c_dim), RS_L[0] + RS_L[2] - 28.0, 92.0, 1.0, 0.5, arg="subText", layer=4)
    h.t(h.head("name", 36, h.c_white), RS_X, 132.0, arg="nameText", layer=4)
    # big score: dim padding zeros, then the value, then the delta block glued to its right
    zt = g.arg_str("scoreZ")
    zs = g.node("Text Size", "Text Render")
    g.link(zt, "Value", zs, "text")
    g.link(h.head("scorez", 104, h.c_zero), "Style", zs, "Style_0")
    ztr = g.node("Transform 2", "Transform")
    g.link(h.ROOT, "Out", ztr, "Parent")
    g.link(h.sp_pt(sp, RS_X - 4.0, 218.0), "Value", ztr, "Val_0")
    g.link(g.v2(0.0, 0.5), "Value", ztr, "Val_3")
    g.link(zs, "Size", ztr, "Size")
    zn = g.node("Text Render", "Text Render", Layer=4)
    g.link(zs, "Text Data", zn, "Data")
    g.link(ztr, "Out", zn, "Parent")
    g.widgets += 1
    g.transforms += 1
    vt = g.arg_str("scoreText")
    vs = g.node("Text Size", "Text Render")
    g.link(vt, "Value", vs, "text")
    g.link(h.head("score", 104, h.c_white), "Style", vs, "Style_0")
    vtr = g.node("Transform 2", "Transform")
    g.link(ztr, "Out", vtr, "Parent")
    g.link(g.v2(1.0, 0.5), "Value", vtr, "Val_0")
    g.link(g.v2(0.0, 0.5), "Value", vtr, "Val_3")
    g.link(vs, "Size", vtr, "Size")
    vn = g.node("Text Render", "Text Render", Layer=4)
    g.link(vs, "Text Data", vn, "Data")
    g.link(vtr, "Out", vn, "Parent")
    g.widgets += 1
    g.transforms += 1
    side = h.transform(g.v2(1.0, 0.5), g.size(d(360.0), d(80.0)), anchor=g.v2(0.0, 0.5), parent=vtr)
    sd = (side, 360.0, 80.0)
    h.plate(sd, 24.0, 12.0, 112.0, 28.0, 4, c=5.0, fill=h.acol("newBestBg"), tint=h.acol("newBestHi"))
    h.sp_text(sd, h.head("nb", 14, h.acol("newBestText")), 80.0, 26.0, 0.5, 0.5, arg="newBestLabel", layer=6)
    h.sp_text(sd, h.body("delta", 16, h.acol("deltaCol"), True), 24.0, 58.0, 0.0, 0.5, arg="deltaText", layer=5)

    h.r(RS_X, RS_TAB_Y + RS_TAB_H - 1.0, 928.0, 1.0, h.c_stroke, 4)
    for i, (label, x, y, w, hh) in enumerate(rs_tab_layout()):
        h.t(h.head("tab%d" % i, 20, h.acol("tabText%d" % i)), x + 4.0, y + hh / 2.0, literal=label, layer=5)
        h.para(sp, x, y + hh - 3.0, w, 3.0, 1.5, h.acol("tabLine%d" % i), 5)
    for i, (label, key, x, y, w, hh) in enumerate(rs_pill_layout()):
        hold = h.holder_at("pill%dPos" % i)
        h.para(hold, 0.0, 0.0, w, hh, 8.0, h.acol("pillBg%d" % i), 4)
        h.diamond(hold, 16.0, hh / 2.0, 4.0, h.acol("pillDot%d" % i), 5)
        st = h.body("pill%d" % i, 14, h.acol("pillText%d" % i), True)
        if key == "FLOW":
            h.sp_text(hold, st, 26.0, hh / 2.0, 0.0, 0.5, arg="pillLabel%d" % i, layer=5)
        else:
            h.sp_text(hold, st, 26.0, hh / 2.0, 0.0, 0.5, literal=label, layer=5)
    for k in range(RS_GRID):
        h.quad_args("grid%d" % k, h.acol("gridCol"), 4)
    st_ax = h.head("ax", 12, h.c_faint)
    h.t_at(st_ax, "axisLPos", 0.0, 0.5, arg="axisL", layer=5)
    h.t_at(st_ax, "axisRPos", 1.0, 0.5, arg="axisR", layer=5)
    for i in range(RS_CALC_ROWS):
        y = RS_CALC_Y0 + i * RS_CALC_H
        h.r(RS_X, y, RS_CALC_W, 1.0, h.acol("calcRule%d" % i), 4)
        h.t(h.body("cl%d" % i, 17, h.acol("calcLabelCol%d" % i)), RS_X, y + RS_CALC_H / 2.0, arg="calcLabel%d" % i, layer=5)
        h.t(h.body("cm", 15, h.c_dim), RS_X + RS_CALC_W - 160.0, y + RS_CALC_H / 2.0, 1.0, 0.5, arg="calcMath%d" % i, layer=5)
        h.t(h.head("cv%d" % i, 24, h.acol("calcValCol%d" % i)), RS_X + RS_CALC_W, y + RS_CALC_H / 2.0, 1.0, 0.5, arg="calcVal%d" % i, layer=5)
    h.t(h.body("note", 15, h.c_dim), RS_X, 790.0, arg="noteText", layer=5)

    h.t(h.head("rscap", 11, h.c_dim), RS_STATS_X, 76.0, literal="RUN STATS", layer=4)
    h.t_at(h.head("skcap", 11, h.acol("skillCapCol")), "skillCapPos", 0.0, 0.5, literal="SKILLS", layer=4)
    for i in range(RS_STAT_ROWS):
        cy = RS_STATS_Y0 + i * RS_STATS_STEP + RS_STATS_STEP / 2.0
        h.t(h.body("sl%d" % i, 17, h.c_dim), RS_STATS_X, cy, arg="statL%d" % i, layer=4)
        h.t(h.head("sv%d" % i, 26, h.c_white), RS_R, cy, 1.0, 0.5, arg="tile%d" % i, layer=4)
        h.r(RS_STATS_X, RS_STATS_Y0 + (i + 1) * RS_STATS_STEP, RS_R - RS_STATS_X, 1.0, h.acol("statRule%d" % i), 4)
    bx, by, bw, bh = RS_BOARD
    h.plate(sp, bx, by, bw, bh, 3, c=8.0, br=False, fill=h.c_plate2, edge=h.acol("boardEdge"), tint=h.acol("boardTint"))
    h.t(h.head("bcap", 11, h.c_dim), bx + 16.0, by + 20.0, literal="ONLINE BOARD", layer=6)
    h.t(h.head("glob", 30, h.acol("globalCol")), bx + 16.0, by + 56.0, arg="globalText", layer=6)
    h.diamond(sp, bx + bw - 100.0, by + bh / 2.0, 4.5, h.acol("globalSideCol"), 6)
    h.t(h.body("gside", 15, h.acol("globalSideCol")), bx + bw - 90.0, by + bh / 2.0, 0.0, 0.5, arg="globalSide", layer=6)

    for key, x, y, w, hh in rs_buttons():
        if key == "replay":
            h.btn(sp, x, y, w, hh, "replay", "", 3, c=10.0, lr=True, stripes=True)
            h.t(h.head("b_replay", 30, h.c_white), x + w / 2.0 - 16.0, y + hh / 2.0, 0.5, 0.5, literal="PLAY AGAIN", layer=6)
            h.keycap(sp, x + w / 2.0 + 104.0, y + hh / 2.0, "R", 6)
        elif key == "next":
            h.btn(sp, x, y, w, hh, "next", "", 3)
            h.t(h.head("b_next", 15, h.acol("nextText")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="nextLabel", layer=6)
        elif key == "freeplay":
            h.btn(sp, x, y, w, hh, "free", "", 3)
            h.t(h.head("b_free", 15, h.acol("freeText")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal="OPEN IN FREEPLAY", layer=6)
        else:
            h.t(h.head("b_back", 14, h.acol("backText")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal="BACK TO MENU", layer=6)
    return h.save("fs_aimt_results")


def build_rskill():
    """The three skill cards under the results chart; sparklines are fs_aimt_line hosts."""
    h = AimtHud()
    sp = h.root()
    for k in range(RS_SKILLS):
        x, y, w, hh = rs_skill_rect(k)
        h.plate(sp, x, y, w, hh, 2, c=10.0, fill=h.acol("skBg%d" % k), edge=h.acol("skEdge%d" % k), tint=h.acol("skTint%d" % k))
        h.t(h.head("skc%d" % k, 17, h.acol("skCapCol%d" % k)), x + 14.0, y + 18.0, arg="skCap%d" % k, layer=6)
        h.t(h.head("skv%d" % k, 28, h.acol("skValCol%d" % k)), x + 14.0, y + 50.0, arg="skVal%d" % k, layer=6)
        h.t(h.body("sks%d" % k, 12, h.acol("skSubCol%d" % k)), x + 14.0, y + 77.0, arg="skSub%d" % k, layer=6)
    return h.save("fs_aimt_rskill")


def build_rhist():
    h = AimtHud()
    x, y, w, hh = RS_HIST
    h.t(h.head("hl", 11, h.c_dim), x, y - 18.0, arg="histTitle", layer=4)
    h.t(h.body("hb", 13, h.c_gold), x + w - 120.0, y - 18.0, 1.0, 0.5, literal="Best", layer=4)
    h.t(h.body("hs", 13, h.c_text), x + w, y - 18.0, 1.0, 0.5, literal="Session best", layer=4)
    for i in range(20):
        h.quad_args("hb%d" % i, h.acol("hbCol%d" % i), 4)
    for key in ("best", "sess"):
        hold = h.holder(key + "LinePos", w, 1.5)
        h.dashed_h(0.0, 0.0, w, h.acol(key + "LineCol"), 5, dash=12.0, gap=10.0, t=1.5, parent=hold)
    h.t(h.body("he", 16, h.c_desc), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="histEmpty", layer=6)
    return h.save("fs_aimt_rhist")


# ---------------------------------------------------------------------------
# PAUSE + FREEPLAY MANAGER (own menu): fs_aimt_pause (nav, frame, roster),
# fs_aimt_insp (target header, quick setup, shape tiles, colours, section list),
# fs_aimt_rows (seven generic setting rows), fs_aimt_addtgt (add a target)
# ---------------------------------------------------------------------------
PA_MENU = [("Resume", "Esc"), ("Restart", "F5"), ("Switch mode", "Tab"), ("Freeplay manager", ""), ("Settings", ""), ("Quit to menu", "")]
PA_NAV = (40.0, 40.0, 242.0, 820.0)
PA_MAN = (295.0, 40.0, 933.0, 820.0)
PA_X, PA_W = 58.0, 206.0
PA_MENU_Y0, PA_MENU_H = 196.0, 40.0
PA_HDR_Y = 100.0
PA_FOOT_Y = 806.0
PA_TABS = [("TARGETS", 150.0), ("LOADOUT", 116.0), ("WORLD", 100.0)]
PA_TAB_X = 556.0
PA_RX, PA_RW = 313.0, 289.0
PA_RY0, PA_RSTEP, PA_RH = 132.0, 66.0, 60.0
PA_BOTS = 6
PA_IX, PA_IW = 640.0, 568.0
PA_QUICK = 5
PA_QUICK_Y = 190.0
PA_ROWS = 7
PA_ROW_Y0, PA_ROW_H = 254.0, 44.0
PA_CTRL_X = 150.0
PA_SUMS = 5
PA_SUM_Y0, PA_SUM_STEP = 572.0, 42.0
PA_TILES = 10
PA_SWATCHES = 9
PA_CHIPS = 4
PA_SL_X, PA_SL_W = PA_CTRL_X + 6.0, 300.0


def pa_menu_rect(i):
    return PA_X - 6.0, PA_MENU_Y0 + i * PA_MENU_H, PA_W + 12.0, PA_MENU_H - 4.0


def pa_tab_rects():
    out = []
    x = PA_TAB_X
    for label, w in PA_TABS:
        out.append((label, x, 40.0, w, 60.0))
        x += w + 8.0
    return out


def pa_row_rect(i):
    return PA_RX, PA_RY0 + i * PA_RSTEP, PA_RW, PA_RH


def pa_row_parts(i):
    """select area, minus, plus, delete hit boxes for roster row i"""
    x, y, w, hh = pa_row_rect(i)
    return ((x, y, 178.0, hh), (x + 180.0, y + 2.0, 26.0, 34.0), (x + 232.0, y + 2.0, 26.0, 34.0),
            (x + 263.0, y + 12.0, 26.0, 36.0))


def pa_head_buttons():
    out = []
    x = PA_IX + PA_IW
    for key, label, w in (("remove", "REMOVE", 86.0), ("dup", "DUPLICATE", 100.0), ("respawn", "RESPAWN", 90.0)):
        x -= w
        out.append((key, label, x, 120.0, w, 32.0))
        x -= 6.0
    return out


def pa_quick_rect(k):
    w = (PA_IW - 4.0 * (PA_QUICK - 1)) / PA_QUICK
    return PA_IX + k * (w + 4.0), PA_QUICK_Y, w, 26.0


def pa_row_y(i):
    return PA_ROW_Y0 + i * PA_ROW_H


def pa_chip_rect(i, k):
    w = (PA_IW - PA_CTRL_X - 3.0 * (PA_CHIPS - 1)) / PA_CHIPS
    return PA_IX + PA_CTRL_X + k * (w + 3.0), pa_row_y(i) + 9.0, w, 26.0


def pa_step_rects(i):
    y = pa_row_y(i)
    return (PA_IX + 410.0, y + 4.0, 36.0, 36.0), PA_IX + 494.0, (PA_IX + 532.0, y + 4.0, 36.0, 36.0)


def pa_toggle_x():
    return PA_IX + PA_IW - 95.0


def pa_btn_rects(i):
    y = pa_row_y(i) + 7.0
    return (PA_IX + 324.0, y, 120.0, 30.0), (PA_IX + 450.0, y, 118.0, 30.0)


def pa_tile_rect(k):
    return PA_IX + PA_CTRL_X + k * 42.0, pa_row_y(1) + 8.0, 40.0, 72.0


def pa_swatch_rect(k):
    return PA_IX + PA_CTRL_X + k * 38.0, pa_row_y(3) + 8.0, 32.0, 28.0


def pa_sum_rect(k):
    return PA_IX, PA_SUM_Y0 + k * PA_SUM_STEP, PA_IW, PA_SUM_STEP - 4.0


def pa_foot_buttons():
    return [("save", "SAVE AS SCENARIO", PA_RX, PA_FOOT_Y + 12.0, 196.0, 32.0),
            ("reset", "RESTORE SCENARIO DEFAULTS", PA_RX + 204.0, PA_FOOT_Y + 12.0, 250.0, 32.0)]


def tgt_icon(h, sp, cx, cy, prefix, layer):
    """Target icon from two script-placed quads: a block and a round part."""
    h.quad_args(prefix + "A", h.acol(prefix + "Col"), layer)
    h.quad_args(prefix + "B", h.acol(prefix + "Col"), layer, art=h.circle)


def build_pause():
    h = AimtHud()
    g = h.g
    sp = h.root()
    x, y, w, hh = PA_NAV
    h.plate(sp, x, y, w, hh, 1, blur=h.c_white, fill=h.c_glass, edge=h.c_stroke)
    mh = h.holder_at("modeChipPos")
    h.sp_rect(mh, 0.0, -9.0, 4.0 * PX, 18.0, h.acol("modeTagCol"), 4)
    h.sp_text(mh, h.head("mtag", 12, h.acol("modeTagCol")), 10.0, 0.0, 0.0, 0.5, arg="modeChipText", layer=4)
    h.t(h.head("name", 30, h.c_white), PA_X, 116.0, arg="nameText", layer=4)
    rail_highlights(h, "menu", PA_W + 12.0, PA_MENU_H - 4.0)
    for i, (label, key) in enumerate(PA_MENU):
        cy = PA_MENU_Y0 + i * PA_MENU_H + (PA_MENU_H - 4.0) / 2.0
        h.t(h.body("m%d" % i, 17, h.acol("mText%d" % i)), PA_X, cy, arg="mLabel%d" % i, layer=4)
        g.args["mLabel%d" % i] = label
        if key:
            kw = max(18.0, text_w(key, 13, bold=True) + 10.0)
            h.keycap(sp, PA_X + PA_W - kw, cy, key, 4)
    h.t(h.head("sscap", 11, h.c_dim), PA_X, 760.0, literal="THIS SESSION", layer=4)
    for k, label in enumerate(("Accuracy", "Kills", "Played")):
        sx = PA_X + k * 70.0
        h.t(h.head("ss%d" % k, 22, h.c_white), sx, 790.0, arg="sess%d" % k, layer=4)
        h.t(h.body("ssl", 11, h.c_dim), sx, 812.0, literal=label, layer=4)

    x, y, w, hh = PA_MAN
    h.plate(sp, x, y, w, hh, 1, blur=h.c_white, fill=h.c_glass, edge=h.c_stroke)
    h.t(h.head("ttl", 24, h.c_white), PA_RX, 70.0, literal="FREEPLAY MANAGER", layer=4)
    for i, (label, tx, ty, tw, th) in enumerate(pa_tab_rects()):
        h.t(h.head("tab%d" % i, 17, h.acol("tabText%d" % i)), tx + tw / 2.0, ty + th / 2.0, 0.5, 0.5, arg="tabLabel%d" % i, layer=4)
        g.args["tabLabel%d" % i] = label
        h.para(sp, tx + 8.0, ty + th - 3.0, tw - 16.0, 3.0, 1.5, h.acol("tabLine%d" % i), 4)
    h.r(x, PA_HDR_Y, w, 1.0, h.c_stroke, 3)
    h.r(x, PA_FOOT_Y, w, 1.0, h.c_stroke, 3)
    h.r(PA_IX - 20.0, PA_HDR_Y, 1.0, PA_FOOT_Y - PA_HDR_Y, h.c_stroke, 3)
    for key, label, bx, by, bw, bh in pa_foot_buttons():
        h.btn(sp, bx, by, bw, bh, key, "", 3)
        h.t(h.head("fb_" + key, 12, h.acol(key + "Text")), bx + bw / 2.0, by + bh / 2.0, 0.5, 0.5, literal=label, layer=6)
    kw = h.keycap(sp, x + w - 112.0, PA_FOOT_Y + 28.0, "Esc", 4)
    h.t(h.body("resume", 14, h.c_dim), x + w - 112.0 + kw + 8.0, PA_FOOT_Y + 28.0, literal="Resume", layer=4)

    h.t(h.head("rcap", 11, h.c_dim), PA_RX, 118.0, arg="rosterCap", layer=4)
    h.t(h.head("rall", 11, h.acol("removeAllText")), PA_RX + PA_RW, 118.0, 1.0, 0.5, literal="REMOVE ALL", layer=4)
    st_zero = h.head("rz", 18, h.c_zero)
    for i in range(PA_BOTS):
        rx, ry, rw, rh = pa_row_rect(i)
        h.plate(sp, rx, ry, rw, rh, 2, c=8.0, br=False, fill=h.acol("tgtFill%d" % i), edge=h.acol("tgtEdge%d" % i),
                edge_px=2.0, tint=h.acol("tgtGrad%d" % i))
        tgt_icon(h, sp, rx + 22.0, ry + rh / 2.0, "tgtIco%d" % i, 5)
        rcy = ry + rh / 2.0
        h.t(h.head("tn%d" % i, 18, h.acol("tgtNameCol%d" % i)), rx + 46.0, rcy, arg="tgtName%d" % i, layer=5)
        sel, minus, plus, dele = pa_row_parts(i)
        h.chev(sp, minus[0] + minus[2] / 2.0, rcy, True, h.acol("tgtMinusCol%d" % i), 5, w=5.0, hh=10.0)
        h.chev(sp, plus[0] + plus[2] / 2.0, rcy, False, h.acol("tgtPlusCol%d" % i), 5, w=5.0, hh=10.0)
        h.t(h.head("tc%d" % i, 18, h.acol("tgtCountCol%d" % i)), (minus[0] + minus[2] + plus[0]) / 2.0, rcy, 0.5, 0.5,
            arg="tgtCount%d" % i, layer=5)
        dx = dele[0] + dele[2] / 2.0
        h.sp_seg(sp, dx - 5.0, ry + rh / 2.0 - 5.0, dx + 5.0, ry + rh / 2.0 + 5.0, 2.0, h.acol("tgtDelCol%d" % i), 5)
        h.sp_seg(sp, dx + 5.0, ry + rh / 2.0 - 5.0, dx - 5.0, ry + rh / 2.0 + 5.0, 2.0, h.acol("tgtDelCol%d" % i), 5)
    add = h.holder_at("addPos")
    h.btn(add, 0.0, 0.0, PA_RW, 46.0, "add", "", 2, c=8.0)
    h.sp_rect(add, 96.0, 22.0, 12.0, 2.0, h.acol("addText"), 5)
    h.sp_rect(add, 101.0, 17.0, 2.0, 12.0, h.acol("addText"), 5)
    h.sp_text(add, h.head("add", 15, h.acol("addText")), 116.0, 23.0, 0.0, 0.5, literal="ADD A TARGET", layer=5)
    h.t(h.body("alive", 13, h.c_dim), PA_RX, 786.0, arg="aliveText", layer=4)

    h.r(PA_MAN[0], PA_HDR_Y, PA_MAN[2], PA_FOOT_Y - PA_HDR_Y, h.acol("lockShade"), 9)
    h.t(h.body("lock", 16, h.c_white), PA_MAN[0] + PA_MAN[2] / 2.0, 450.0, 0.5, 0.5, arg="lockText", layer=10)
    return h.save("fs_aimt_pause")


def build_insp():
    h = AimtHud()
    g = h.g
    sp = h.root()
    X, W = PA_IX, PA_IW
    h.plate(sp, X, 112.0, 48.0, 48.0, 2, c=8.0, br=False, fill=h.acol("icoBoxBg"), edge=h.acol("icoBoxEdge"))
    tgt_icon(h, sp, X + 24.0, 136.0, "hdrIco", 5)
    h.t(h.head("iname", 28, h.c_white), X + 62.0, 136.0, arg="inspName", layer=4)
    for key, label, bx, by, bw, bh in pa_head_buttons():
        h.btn(sp, bx, by, bw, bh, "hb_" + key, "", 3)
        h.t(h.head("hb_" + key, 12, h.acol("hb_" + key + "Text")), bx + bw / 2.0, by + bh / 2.0, 0.5, 0.5, literal=label, layer=6)
    h.t(h.head("qcap", 11, h.acol("quickCapCol")), X, PA_QUICK_Y - 10.0, literal="QUICK SETUP", layer=4)
    for k in range(PA_QUICK):
        qx, qy, qw, qh = pa_quick_rect(k)
        h.btn(sp, qx, qy, qw, qh, "q%d" % k, "", 3)
        h.t(h.body("q%d" % k, 12, h.acol("q%dText" % k), True), qx + qw / 2.0, qy + qh / 2.0, 0.5, 0.5, arg="quick%d" % k, layer=4)
    h.rule(sp, X, 226.0, W, h.acol("ruleCol"), 3)
    h.t(h.head("sect", 15, h.c_white), X, 240.0, arg="sectionTitle", layer=4)

    for k in range(PA_TILES):
        tx, ty, tw, th = pa_tile_rect(k)
        h.plate(sp, tx, ty, tw, th, 2, c=6.0, br=False, fill=h.acol("tile%dBg" % k))
        tgt_icon(h, sp, tx + tw / 2.0, ty + th / 2.0, "tile%dIco" % k, 4)
    for k in range(PA_SWATCHES):
        sx, sy, sw_, sh = pa_swatch_rect(k)
        h.para(sp, sx, sy, sw_, sh, 7.0, h.acol("sw%dCol" % k), 3)
    cx_, cy_, cw_, ch_ = pa_swatch_rect(PA_SWATCHES - 1)
    h.sp_rect(sp, cx_ + cw_ / 2.0 - 5.0, cy_ + ch_ / 2.0 - 1.0, 10.0, 2.0, h.acol("swPlusCol"), 4)
    h.sp_rect(sp, cx_ + cw_ / 2.0 - 1.0, cy_ + ch_ / 2.0 - 5.0, 2.0, 10.0, h.acol("swPlusCol"), 4)
    ring = h.holder_at("swRingPos")
    h.outline(ring, -3.0, -3.0, 38.0, 34.0, 0.0, h.acol("swRingCol"), 4, tl=False, br=False, px=2.0)
    h.t(h.body("swv", 14, h.c_white, True), X + W, pa_row_y(3) + 22.0, 1.0, 0.5, arg="swValue", layer=4)

    st_cap = h.head("sumc", 12, h.c_white)
    st_txt = h.body("sumt", 13, h.c_text)
    for k in range(PA_SUMS):
        sx, sy, sw_, sh = pa_sum_rect(k)
        h.plate(sp, sx, sy, sw_, sh, 2, c=6.0, br=False, fill=h.acol("sum%dBg" % k), edge=h.acol("sum%dEdge" % k),
                tint=h.acol("sum%dHi" % k))
        h.t(st_cap, sx + 12.0, sy + sh / 2.0, literal=None, arg="sumCap%d" % k, layer=4)
        h.t(st_txt, sx + 130.0, sy + sh / 2.0, arg="sumText%d" % k, layer=4)
        h.chev(sp, sx + sw_ - 16.0, sy + sh / 2.0, False, h.acol("sum%dChev" % k), 4, w=5.0, hh=10.0)

    h.t(h.head("tabt", 30, h.c_white), X, 140.0, arg="tabTitle", layer=4)
    h.t(h.body("tabd", 14, h.c_desc), X, 178.0, 0.0, 0.0, arg="tabDesc", layer=4)
    return h.save("fs_aimt_insp")


def build_rows():
    h = AimtHud()
    sp = h.root()
    for i in range(PA_ROWS):
        y = pa_row_y(i)
        cy = y + PA_ROW_H / 2.0
        h.t(h.body("rl%d" % i, 15, h.acol("rLabCol%d" % i)), PA_IX, cy, arg="rLabel%d" % i, layer=4)
        for k in range(PA_CHIPS):
            cx, cyy, cw, ch = pa_chip_rect(i, k)
            h.para(sp, cx, cyy, cw, ch, 7.0, h.acol("rc%d_%dBg" % (i, k)), 3)
            hi = h.image(h.sp_pin(sp, (cx + 7.0, cyy), (cx + cw, cyy), (cx, cyy + ch)), h.acol("rc%d_%dHi" % (i, k)), 3, art=h.grad_ud)
            h.grad_uv(hi, flip=True)
            h.t(h.body("rc%d_%d" % (i, k), 12, h.acol("rc%d_%dTx" % (i, k)), True), cx + cw / 2.0, cyy + ch / 2.0, 0.5, 0.5,
                arg="rc%d_%d" % (i, k), layer=4)
        prev, vcx, nxt = pa_step_rects(i)
        h.chev(sp, prev[0] + prev[2] / 2.0, cy, True, h.acol("rsP%dCol" % i), 4)
        h.chev(sp, nxt[0] + nxt[2] / 2.0, cy, False, h.acol("rsN%dCol" % i), 4)
        h.t(h.head("rsv%d" % i, 15, h.acol("rStepCol%d" % i)), vcx, cy, 0.5, 0.5, arg="rStep%d" % i, layer=4)
        h.r(PA_IX + PA_SL_X, cy - 1.0, PA_SL_W, 2.0 * PX, h.acol("rTrack%d" % i), 3)
        h.quad_args("rFill%d" % i, h.acol("rFillCol%d" % i), 4)
        h.quad_args("rKnob%d" % i, h.acol("rKnobCol%d" % i), 5)
        h.t(h.head("rv%d" % i, 16, h.c_white), PA_IX + PA_IW, cy, 1.0, 0.5, arg="rVal%d" % i, layer=4)
        h.t(h.body("ri%d" % i, 15, h.acol("rInfoCol%d" % i)), PA_IX + PA_CTRL_X, cy, 0.0, 0.5, arg="rInfo%d" % i, layer=4)
        h.seg_toggle(sp, pa_toggle_x(), cy, "rt%d" % i, 4)
        for key, (bx, by, bw, bh) in zip(("A", "B"), pa_btn_rects(i)):
            h.plate(sp, bx, by, bw, bh, 3, c=CUT_S, fill=h.acol("rb%s%dBg" % (key, i)))
            h.t(h.head("rb%s%d" % (key, i), 12, h.acol("rb%s%dTx" % (key, i))), bx + bw / 2.0, by + bh / 2.0, 0.5, 0.5,
                arg="rb%s%d" % (key, i), layer=5)
    return h.save("fs_aimt_rows")


# Add a target: fake players, shapes, ready-made setups
AT_X, AT_Y, AT_W, AT_H = 283.0, 92.0, 1034.0, 716.0
AT_FAKE = [("dummy", "DUMMY", "Stands still or strafes in place"), ("strafer", "STRAFING DUMMY", "Strafes on its own, you set the pattern"),
           ("legend", "LEGEND BOT", "Any legend's body and hitbox")]
AT_SHAPES = ["sphere", "box", "pillar", "plate", "wide_plate", "tall_plate", "capsule", "fat_capsule", "tall_capsule", "humanoid"]
AT_SHAPE_LABELS = ["Sphere", "Box", "Pillar", "Plate", "Wide plate", "Tall plate", "Capsule", "Fat capsule", "Tall capsule", "Humanoid"]
AT_SETUPS = [("static_flick", "Static flick"), ("smooth_tracking", "Smooth tracking"), ("reactive", "Reactive"), ("micro_flick", "Micro flick"),
             ("popcorn", "Popcorn"), ("easy_strafe", "Easy strafe"), ("hard_strafe", "Hard strafe"), ("turret", "Turret that shoots back"),
             ("duel", "1v1 duel")]


def at_fake_rect(k):
    w = (AT_W - 60.0 - 2 * 10.0) / 3.0
    return AT_X + 30.0 + k * (w + 10.0), AT_Y + 150.0, w, 100.0


def at_shape_rect(k):
    w = (AT_W - 60.0 - 4 * 8.0) / 5.0
    return AT_X + 30.0 + (k % 5) * (w + 8.0), AT_Y + 310.0 + (k // 5) * 96.0, w, 88.0


def at_setup_rects():
    out = []
    x = AT_X + 30.0
    y = AT_Y + 556.0
    for key, label in AT_SETUPS:
        w = text_w(label, 13, bold=True) + 34.0
        if x + w > AT_X + AT_W - 30.0:
            x = AT_X + 30.0
            y += 36.0
        out.append((key, label, x, y, w, 30.0))
        x += w + 6.0
    return out


def at_cancel_rect():
    return AT_X + AT_W - 30.0 - 120.0, AT_Y + AT_H - 52.0, 120.0, 34.0


def build_addtgt():
    h = AimtHud()
    g = h.g
    sp = h.root()
    h.r(0, 0, 1600, 900, h.c_white, 0, art=h.blur)
    h.r(0, 0, 1600, 900, h.col(C_DARK, 0.55), 0)
    h.plate(sp, AT_X, AT_Y, AT_W, AT_H, 1, c=16.0, fill=h.col(C_GLASS, 0.94), edge=h.c_stroke)
    h.t(h.head("t", 34, h.c_white), AT_X + 30.0, AT_Y + 52.0, literal="ADD A TARGET", layer=4)
    h.rule(sp, AT_X + 30.0, AT_Y + 96.0, AT_W - 60.0, h.col(C_ACCENT), 3)
    st_cap = h.head("cap", 13, h.c_white)
    h.t(st_cap, AT_X + 30.0, AT_Y + 128.0, literal="FAKE PLAYERS", layer=4)
    st_tag = h.head("tg", 10, h.c_white)
    for k, (key, label, desc) in enumerate(AT_FAKE):
        x, y, w, hh = at_fake_rect(k)
        h.plate(sp, x, y, w, hh, 2, c=10.0, br=False, fill=h.acol("fk%dBg" % k), edge=h.acol("fk%dEdge" % k),
                tint=h.acol("fk%dGrad" % k))
        h.quad_args("fk%dIcoA" % k, h.col(C_DESC), 4)
        h.quad_args("fk%dIcoB" % k, h.col(C_DESC), 4, art=h.circle)
        h.t(h.head("fkn", 18, h.c_white), x + 70.0, y + 38.0, literal=label, layer=4)
        h.tag(sp, x + 70.0, y + 56.0, 104.0, 18.0, h.col(C_ACCENT), st_tag, 4, literal="CAN SHOOT BACK")
    h.t(st_cap, AT_X + 30.0, AT_Y + 288.0, literal="SHAPES", layer=4)
    for k, label in enumerate(AT_SHAPE_LABELS):
        x, y, w, hh = at_shape_rect(k)
        h.plate(sp, x, y, w, hh, 2, c=8.0, br=False, fill=h.acol("sh%dBg" % k), edge=h.c_stroke)
        h.quad_args("sh%dIcoA" % k, h.col(C_DESC), 4)
        h.quad_args("sh%dIcoB" % k, h.col(C_DESC), 4, art=h.circle)
        h.t(h.body("shn", 13, h.c_white, True), x + w / 2.0, y + hh - 14.0, 0.5, 0.5, literal=label, layer=4)
    h.t(st_cap, AT_X + 30.0, AT_Y + 534.0, literal="START FROM A SETUP", layer=4)
    for k, (key, label, x, y, w, hh) in enumerate(at_setup_rects()):
        h.para(sp, x, y, w, hh, 8.0, h.acol("su%dBg" % k), 3)
        h.t(h.body("su%d" % k, 13, h.col(C_GOLD), True), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)
    h.r(AT_X + 30.0, AT_Y + AT_H - 68.0, AT_W - 60.0, 1.0, h.c_stroke, 3)
    h.t(h.body("cnt", 14, h.c_dim), AT_X + 30.0, AT_Y + AT_H - 35.0, arg="countText", layer=4)
    cx, cy, cw, ch = at_cancel_rect()
    h.plate(sp, cx, cy, cw, ch, 3, c=CUT_S, fill=h.acol("cancelBg"), edge=h.c_stroke2)
    h.t(h.head("cancel", 13, h.c_white), cx + cw / 2.0, cy + ch / 2.0, 0.5, 0.5, literal="CANCEL", layer=6)
    kw = h.keycap(sp, cx - 100.0, cy + ch / 2.0, "Esc", 4)
    h.t(h.body("esc", 13, h.c_dim), cx - 100.0 + kw + 6.0, cy + ch / 2.0, literal="Close", layer=4)
    return h.save("fs_aimt_addtgt")


# ---------------------------------------------------------------------------
# HUD (client): fs_aimt_hud. Every group hangs off a holder the script places, so the
# Top / Corners / Minimal presets move whole groups; the fly-and-place overlay is fixed.
# The HUD keeps solid plates (no blur), the way the Apex HUD reads over gameplay.
# ---------------------------------------------------------------------------
HUD_BAR_W = 440.0
HUD_PLATE_W, HUD_PLATE_H = 534.0, 48.0
HUD_TIMER_W, HUD_TIMER_H = 150.0, 47.0
HUD_NAME_W, HUD_NAME_H = 350.0, 74.0
HUD_TS_W = 317.0
HUD_TS_ROWS = ["Kills", "Accuracy", "Damage", "Headshots", "Best"]
HUD_KILLS = srgb("ff6b5e")
HUD_TS_COLS = [HUD_KILLS, srgb("3db2ff"), srgb("ff9a3c"), srgb("c27bff"), srgb(PAL["GOLD"])]
HUD_TS_Y0, HUD_TS_STEP = 50.0, 28.0
HUD_TS_H = HUD_TS_Y0 + len(HUD_TS_ROWS) * HUD_TS_STEP + 10.0
HUD_HINT_W, HUD_HINT_H = 112.0, 32.0
HUD_PLACE_KEYS = 6
HUD_PLACE_PTS = 8


def build_hud():
    h = AimtHud()
    g = h.g
    sp = h.root()
    hud_fill = h.col(C_HUD, 0.74)
    blur = h.acol("hudBlur")
    hud_edge = h.c_stroke

    tg = h.holder_at("timerGrp")
    h.plate(tg, 0.0, 0.0, HUD_PLATE_W, HUD_PLATE_H, 0, c=10.0, blur=blur, fill=hud_fill, edge=hud_edge, tint=h.col(C_ACCENT, 0.16))
    h.sp_rect(tg, 10.0, HUD_PLATE_H - 3.0, HUD_PLATE_W - 20.0, 3.0, h.col(C_ACCENT, 0.9), 2)
    tbx = (HUD_PLATE_W - HUD_TIMER_W) / 2.0
    h.plate(tg, tbx, HUD_PLATE_H - 1.0, HUD_TIMER_W, HUD_TIMER_H, 0, c=8.0, blur=blur, fill=hud_fill, edge=hud_edge)
    h.sp_text(tg, h.head("timer", 32, h.acol("timerCol")), HUD_PLATE_W / 2.0, HUD_PLATE_H - 1.0 + HUD_TIMER_H / 2.0, 0.5, 0.5, arg="timerText", layer=3)
    h.sp_text(tg, h.head("hscap", 13, h.col(C_GOLD)), 20.0, HUD_PLATE_H / 2.0, 0.0, 0.5, arg="scoreLabel", layer=3)
    g.args["scoreLabel"] = "SCORE"
    h.num(tg, h.head("score", 30, h.acol("scoreCol")), h.head("scorez", 30, h.c_zero), 164.0, HUD_PLATE_H / 2.0, "scoreText", "scoreZ", layer=3)
    h.para(tg, 176.0, HUD_PLATE_H / 2.0 - 9.0, 96.0, 18.0, 6.0, h.acol("paceBg"), 3)
    h.sp_text(tg, h.head("pace", 10, h.c_white), 224.0, HUD_PLATE_H / 2.0, 0.5, 0.5, arg="paceText", layer=4)
    h.sp_text(tg, h.head("kills", 30, h.col(HUD_KILLS)), HUD_PLATE_W - 66.0, HUD_PLATE_H / 2.0, 1.0, 0.5, arg="killsText", layer=3)
    h.sp_text(tg, h.head("hkcap", 13, h.col(HUD_KILLS)), HUD_PLATE_W - 20.0, HUD_PLATE_H / 2.0, 1.0, 0.5, arg="killsLabel", layer=3)
    g.args["killsLabel"] = "KILLS"
    h.quad_args("barTrack", h.acol("barTrackCol"), 1)
    h.quad_args("barFill", h.acol("barFillCol"), 2)
    h.quad_args("barSess", h.c_white, 3)
    h.quad_args("barBest", h.c_gold, 3)
    h.t_at(h.head("bs", 10, h.acol("barSessText")), "barSessPos", 0.5, 0.0, literal="SESSION", layer=4)
    h.t_at(h.head("bb", 10, h.acol("barBestText")), "barBestPos", 0.5, 0.0, literal="BEST", layer=4)

    ng = h.holder_at("nameGrp")
    h.plate(ng, 0.0, 0.0, HUD_NAME_W, HUD_NAME_H, 0, c=10.0, blur=blur, fill=hud_fill, edge=hud_edge)
    h.sp_rect(ng, 0.0, 10.0, 3.0, HUD_NAME_H - 10.0, h.col(C_ACCENT, 0.95), 2)
    h.mode_tag("modeTag", h.head("modeTag", 12, h.acol("modeTagCol")), 2)
    h.tag2("discTag", None, 2)
    h.sp_text(ng, h.head("name", 23, h.c_white), 15.0, 52.0, 0.0, 0.5, arg="nameText", layer=3)

    stg = h.holder_at("statsGrp")
    h.plate(stg, 0.0, 0.0, HUD_TS_W, HUD_TS_H, 0, c=12.0, blur=blur, fill=hud_fill, edge=hud_edge, tint=h.col(C_GOLD, 0.10))
    h.sp_rect(stg, 17.0, 42.0, HUD_TS_W - 34.0, 2.0, h.col(C_GOLD, 0.8), 2)
    h.sp_text(stg, h.head("tstitle", 23, h.c_gold), 17.0, 24.0, 0.0, 0.5, literal="TRAINING STATS", layer=3)
    for k, label in enumerate(HUD_TS_ROWS):
        cy = HUD_TS_Y0 + k * HUD_TS_STEP + HUD_TS_STEP / 2.0
        best = label == "Best"
        if best:
            h.sp_rect(stg, 17.0, HUD_TS_Y0 + k * HUD_TS_STEP, HUD_TS_W - 34.0, PX, h.col(WHITE, 0.10), 2)
        rc = h.col(HUD_TS_COLS[k])
        h.diamond(stg, 22.0, cy, 4.0, rc, 3)
        h.sp_text(stg, h.body("tsl%d" % k, 14, h.c_gold if best else h.c_text), 33.0, cy, 0.0, 0.5, literal=label, layer=3)
        h.sp_text(stg, h.head("tsv%d" % k, 18, rc), HUD_TS_W - 17.0, cy, 1.0, 0.5, arg="ts%d" % k, layer=3)

    hg = h.holder_at("hintGrp")
    for k in range(2):
        x = k * (HUD_HINT_W + 7.0)
        h.plate(hg, x, 0.0, HUD_HINT_W, HUD_HINT_H, 0, c=7.0, blur=blur, fill=hud_fill)
        h.sp_rect(hg, x + 13.0, 7.0, 30.0, 18.0, h.c_lightc, 2)
        h.sp_text(hg, h.body("hk%d" % k, 12, h.c_ink, True), x + 28.0, 16.0, 0.5, 0.5, arg="hintKey%d" % k, layer=3)
        h.sp_text(hg, h.head("hl%d" % k, 13, h.c_text), x + 51.0, 16.0, 0.0, 0.5, arg="hintLabel%d" % k, layer=3)

    cx = 800.0
    h.glass_quad("mbsBg", "mbsTint", 0, blur_arg="hudBlur")
    h.t(h.head("mbs", 30, h.acol("mbsTextCol")), cx, 708.0, 0.5, 0.5, arg="mbsText", layer=3)
    for i in range(3):
        h.para(sp, cx - 96.0 + i * 65.0, 730.0, 62.0, 5.0, 2.0, h.acol("mbsSeg%d" % i), 2)
    h.t(h.head("mbsl", 15, h.acol("mbsLabelCol")), cx, 752.0, 0.5, 0.5, arg="mbsLabel", layer=3)

    for i in range(2):
        h.quad_args("wBg%d" % i, h.acol("wBg%d" % i), 0)
        h.t_at(h.body("wv%d" % i, 14, h.acol("wValCol%d" % i)), "wPos%d" % i, 0.0, 0.5, arg="wVal%d" % i, layer=3)

    h.t(h.head("cd", 140, h.acol("cdCol")), cx, 420.0, 0.5, 0.5, arg="cdText", layer=5)
    h.t(h.head("cdn", 30, h.acol("cdCol")), cx, 500.0, 0.5, 0.5, arg="cdName", layer=5)

    h.quad_args("toast", h.acol("toastBg"), 6)
    h.quad_args("toastTag", h.acol("toastTagCol"), 7)
    h.t_at(h.body("toast", 15, h.acol("toastText"), True), "toastPos", 0.0, 0.5, arg="toastMsg", layer=8)

    # fly and place: banner, mode panel, points list, key bar, crosshair
    pa = h.acol("placeA")
    h.para(sp, 566.0, 26.0, 468.0, 28.0, 12.0, h.acol("placeBannerBg"), 10)
    h.t(h.head("pbn", 14, h.acol("placeBannerText")), 1010.0, 40.0, 1.0, 0.5, arg="placeBanner", layer=11)
    h.r(552.0, 56.0, 496.0, 3.0, h.acol("placeRule"), 10)
    h.para(sp, 566.0, 61.0, 468.0, 46.0, -14.0, h.acol("placeTitleBg"), 10)
    h.diamond(sp, 640.0, 84.0, 6.0, h.acol("placeDot"), 11)
    h.t(h.head("ptt", 26, h.acol("placeTitleCol")), 800.0, 84.0, 0.5, 0.5, arg="placeTitle", layer=11)
    h.para(sp, 690.0, 112.0, 220.0, 26.0, 10.0, h.acol("placeSubBg"), 10)
    h.t(h.head("pst", 13, h.acol("placeSubText")), 800.0, 125.0, 0.5, 0.5, arg="placeSub", layer=11)

    h.plate(sp, 34.0, 26.0, 330.0, 132.0, 9, c=10.0, br=False, fill=h.acol("placePanelBg"), edge=h.acol("placePanelEdge"))
    h.t(h.head("pmc", 11, h.acol("placeCapCol")), 50.0, 44.0, literal="FLY AND PLACE", layer=12)
    for k, label in enumerate(("PLACE POINTS", "FLY A ROUTE")):
        h.para(sp, 50.0 + k * 150.0, 58.0, 146.0, 28.0, 7.0, h.acol("placeMode%dBg" % k), 12)
        h.t(h.head("pmt%d" % k, 13, h.acol("placeMode%dText" % k)), 50.0 + k * 150.0 + 73.0, 72.0, 0.5, 0.5, literal=label, layer=13)
    h.t(h.body("phelp", 13, h.acol("placeHelpCol")), 50.0, 96.0, 0.0, 0.0, arg="placeHelp", layer=12)

    h.plate(sp, 1270.0, 26.0, 296.0, 76.0 + HUD_PLACE_PTS * 26.0, 9, c=10.0, br=False, fill=h.acol("placePanelBg"),
            edge=h.acol("placePanelEdge"))
    h.t(h.head("ppc", 11, h.acol("placeCapCol")), 1286.0, 44.0, arg="placeListCap", layer=12)
    for k in range(HUD_PLACE_PTS):
        y = 66.0 + k * 26.0
        h.diamond(sp, 1294.0, y, 6.0, h.acol("placePt%dCol" % k), 12)
        h.t(h.body("ppt%d" % k, 13, h.c_white), 1310.0, y, 0.0, 0.5, arg="placePt%d" % k, layer=12)
    h.t(h.body("ppn", 12, h.acol("placeCapCol")), 1286.0, 82.0 + HUD_PLACE_PTS * 26.0, arg="placeListNote", layer=12)

    for k in range(HUD_PLACE_KEYS):
        x = 34.0 + k * 196.0
        h.para(sp, x, 838.0, 188.0, 32.0, 9.0, h.acol("placeKeyBg"), 9)
        h.sp_rect(sp, x + 16.0, 845.0, 52.0, 18.0, h.acol("placeCapBg"), 10)
        h.t(h.body("pk%d" % k, 12, h.c_ink, True), x + 42.0, 854.0, 0.5, 0.5, arg="placeKey%d" % k, layer=11)
        h.t(h.head("pkl%d" % k, 13, h.c_text), x + 76.0, 854.0, 0.0, 0.5, arg="placeKeyLabel%d" % k, layer=11)
    for x, y, w, hh in ((799.0, 440.0, 2.0, 7.0), (799.0, 453.0, 2.0, 7.0), (790.0, 449.0, 7.0, 2.0), (803.0, 449.0, 7.0, 2.0)):
        h.r(x, y, w, hh, pa, 12)
    h.para(sp, 836.0, 422.0, 150.0, 24.0, 7.0, h.acol("placeReadBg"), 11)
    h.t(h.head("prd", 13, h.c_white), 911.0, 434.0, 0.5, 0.5, arg="placeReadout", layer=12)
    return h.save("fs_aimt_hud")


# ---------------------------------------------------------------------------
# DIALOG (shared popup): fs_aimt_dialog
# ---------------------------------------------------------------------------
DG_W, DG_H = 680.0, 656.0
DG_X, DG_Y = 800.0 - DG_W / 2.0, 450.0 - DG_H / 2.0
DG_PAD = 32.0
DG_ROWS = 8
DG_ENTRY_Y = DG_Y + 128.0
DG_ROW_Y0, DG_ROW_H = DG_Y + 188.0, 44.0


def dg_row_rect(i):
    return DG_X + DG_PAD - 12.0, DG_ROW_Y0 + i * DG_ROW_H, DG_W - 2.0 * DG_PAD + 24.0, DG_ROW_H


def dg_buttons():
    y = DG_Y + DG_H - DG_PAD - 52.0
    sw = text_w("CANCEL", 16, bold=True) + 24.0
    pw = 200.0
    px = DG_X + DG_W - DG_PAD - pw
    return [("secondary", px - 16.0 - sw, y, sw, 52.0), ("primary", px, y, pw, 52.0)]


def build_dialog():
    h = AimtHud()
    sp = h.root()
    h.r(0, 0, 1600, 900, h.acol("dlgBlur"), 0, art=h.blur)
    h.r(0, 0, 1600, 900, h.col(C_DARK, 0.6), 0)
    h.plate(sp, DG_X, DG_Y, DG_W, DG_H, 1, c=16.0, fill=h.col(C_GLASS, 0.95), edge=h.c_stroke)
    h.t(h.head("title", 30, h.c_white), DG_X + DG_PAD, DG_Y + 46.0, arg="titleText", layer=4)
    h.t(h.body("body", 15, h.c_desc), DG_X + DG_PAD, DG_Y + 72.0, 0.0, 0.0, arg="bodyText", layer=4)
    h.plate(sp, DG_X + DG_PAD, DG_ENTRY_Y, DG_W - 2.0 * DG_PAD, 48.0, 2, c=CUT_S, br=False, fill=h.acol("entryBg"))
    h.r(DG_X + DG_PAD, DG_ENTRY_Y + 46.0, DG_W - 2.0 * DG_PAD, 2.0, h.acol("entryLine"), 4)
    h.magnifier(DG_X + DG_PAD + 12.0, DG_ENTRY_Y + 17.0, h.acol("searchIcon"), h.col(C_DARK), 4)
    h.t(h.body("ehint", 16, h.acol("entryHintCol")), DG_X + DG_PAD + 36.0, DG_ENTRY_Y + 24.0, arg="entryHint", layer=5)
    h.quad_args("dscroll", h.acol("dscrollCol"), 3)
    for i in range(DG_ROWS):
        x, y, w, hh = dg_row_rect(i)
        h.plate(sp, x, y + 2.0, w, hh - 4.0, 2, c=CUT_S, br=False, fill=h.acol("rowBg%d" % i))
        h.diamond(sp, x + 16.0, y + hh / 2.0, 4.5, h.acol("rowBar%d" % i), 4)
        h.t(h.body("rn%d" % i, 17, h.acol("rowNameCol%d" % i)), x + 30.0, y + hh / 2.0, arg="rowName%d" % i, layer=5)
        h.t(h.head("rm", 13, h.c_dim), x + w - 12.0, y + hh / 2.0, 1.0, 0.5, arg="rowMeta%d" % i, layer=5)
    h.t(h.body("err", 14, h.acol("errCol"), True), DG_X + DG_PAD, DG_Y + DG_H - DG_PAD - 52.0 - 18.0, arg="errText", layer=4)
    for key, x, y, w, hh in dg_buttons():
        h.plate(sp, x, y, w, hh, 2, c=CUT_S, fill=h.acol(key + "Bg"), edge=h.acol(key + "Edge"))
        h.t(h.head("b_" + key, 16, h.acol(key + "TextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg=key + "Text", layer=5)
    return h.save("fs_aimt_dialog")


LINE_SEGS = 60


def build_line():
    """One polyline of LINE_SEGS segments; each is a 3-pin quad the script places."""
    h = AimtHud()
    col = h.acol("lineCol")
    for i in range(LINE_SEGS):
        h.quad_args("s%d" % i, col, 2)
    return h.save("fs_aimt_line")


# ---------------------------------------------------------------------------
# .menu files: RUI panels plus invisible hit buttons over what they draw.
# Respawn pin offsets are negated: a positive inset from TOP_LEFT is -x, -y.
# ---------------------------------------------------------------------------
def _px(v):
    return int(round(d(v)))


def res_button(name, x, y, w, hh, z=50, visible=True, right_click=False):
    rc = "\t\t\trightClickEvents\t1\n" if right_click else ""
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tRuiButton\n\t\t\txpos\t%d\n\t\t\typos\t%d\n\t\t\twide\t%d\n\t\t\ttall\t%d\n"
            "\t\t\tzpos\t%d\n\t\t\tvisible\t%d\n\t\t\tenabled\t1\n\t\t\trui\t\"ui/invisible.rpak\"\n"
            "\t\t\tsound_focus\t\"UI_Menu_Focus_Small\"\n\t\t\tsound_accept\t\"UI_Menu_Accept\"\n%s"
            "\t\t\tcursorVelocityModifier\t\"0.7\"\n"
            "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
            % (name, -_px(x), -_px(y), _px(w), _px(hh), z, 1 if visible else 0, rc))


def res_rui(name, rui, z, visible=True):
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tRuiPanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t1920\n\t\t\ttall\t1080\n"
            "\t\t\tzpos\t%d\n\t\t\tvisible\t%d\n\t\t\tenabled\t1\n\t\t\trui\t\"%s\"\n"
            "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
            % (name, z, 1 if visible else 0, rui))


def res_entry(name, x, y, w, hh, maxchars, title, desc, z=70, font_h=20, visible=True, color="233 237 242 0"):
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tTextEntry\n\t\t\tzpos\t%d\n"
            "\t\t\txpos\t%d\n\t\t\typos\t%d\n\t\t\twide\t%d\n\t\t\ttall\t%d\n"
            "\t\t\tallowRightClickMenu\t0\n\t\t\tallowSpecialCharacters\t0\n\t\t\tunicode\t0\n"
            "\t\t\tvisible\t%d\n\t\t\tenabled\t1\n\t\t\ttextHidden\t0\n\t\t\teditable\t1\n\t\t\tmaxchars\t%d\n"
            "\t\t\ttextAlignment\t\"west\"\n\t\t\truiFont\tTitleRegularFont\n\t\t\truiFontHeight\t%d\n"
            "\t\t\truiMinFontHeight\t14\n\t\t\tbgcolor_override\t\"0 0 0 0\"\n\t\t\tpaintbackground\t0\n"
            "\t\t\tfgcolor_override\t\"%s\"\n\t\t\tkeyboardTitle\t\"%s\"\n"
            "\t\t\tkeyboardDescription\t\"%s\"\n\t\t\tcursorPriority\t20\n"
            "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
            % (name, z, -_px(x), -_px(y), _px(w), _px(hh), 1 if visible else 0, maxchars, font_h, color, title, desc))


def menu_head(path_name, dark=True, cover=120):
    # the retail menu background (Lab, inventory): engine screen blur of the room, a black cover, vignette.
    # A child named ScreenBlur is what makes UpdateMenuBlur put the menu above the engine blur pass;
    # without it no blurred frame exists and every SCREENBLUR (-4) widget in the menu's RUIs draws nothing.
    darken = ("\t\tVignette\n\t\t{\n\t\t\tControlName\tImagePanel\n\t\t\tInheritProperties\tMenuVignette\n\t\t}\n\n"
              "\t\tScreenBlur\n\t\t{\n\t\t\tControlName\tLabel\n\t\t\tlabelText\t\"\"\n\t\t}\n\n"
              "\t\tBlur\n\t\t{\n\t\t\tControlName\tRuiPanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t%100\n\t\t\ttall\t%100\n"
              "\t\t\tzpos\t0\n\t\t\tvisible\t1\n\t\t\tenabled\t1\n\t\t\tscaleImage\t1\n\t\t\trui\t\"ui/screen_blur.rpak\"\n"
              "\t\t\tdrawColor\t\"255 255 255 255\"\n\t\t}\n\n"
              "\t\tCover\n\t\t{\n\t\t\tControlName\tImagePanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t%100\n\t\t\ttall\t%100\n"
              "\t\t\tzpos\t0\n\t\t\tvisible\t1\n\t\t\tenabled\t1\n\t\t\tscaleImage\t1\n\t\t\timage\t\"vgui/HUD/white\"\n"
              "\t\t\tdrawColor\t\"0 0 0 COVER_A\"\n\t\t}\n\n").replace("COVER_A", str(cover)) if dark else ""
    return ("resource/ui/menus/%s\n{\n\tmenu\n\t{\n"
            "\t\tControlName\tFrame\n\t\txpos\t0\n\t\typos\t0\n\t\tzpos\t3\n\t\twide\tf0\n\t\ttall\tf0\n"
            "\t\tautoResize\t0\n\t\tpinCorner\t0\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tPaintBackgroundType\t0\n"
            "\t\tinfocus_bgcolor_override\t\"0 0 0 0\"\n\t\toutoffocus_bgcolor_override\t\"0 0 0 0\"\n\n"
            "%s"
            "\t\tFrame\n\t\t{\n\t\t\tControlName\tLabel\n\t\t\txpos\tc-960\n\t\t\typos\t0\n\t\t\twide\t1920\n"
            "\t\t\ttall\t1080\n\t\t\tlabelText\t\"\"\n\t\t\tvisible\t1\n\t\t\tzpos\t1\n\t\t}\n\n" % (path_name, darken))


MENU_TAIL = ("\t\tFooterButtons\n\t\t{\n\t\t\tControlName\tCNestedPanel\n"
             "\t\t\tcontrolSettingsFile\t\"resource/ui/menus/panels/footer_buttons.res\"\n"
             "\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\tzpos\t20\n\t\t\twide\tf0\n\t\t\ttall\t36\n\t\t\tvisible\t0\n"
             "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tBOTTOM\n\t\t\tpin_to_sibling_corner\tBOTTOM\n\t\t}\n"
             "\t}\n}\n")


def dialog_controls():
    out = [res_rui("DialogRui", "ui/fs_aimt_dialog.rpak", 90, visible=False),
           res_button("DlgBackdrop", 0.0, 0.0, 1600.0, 900.0, z=91, visible=False)]
    for i in range(DG_ROWS):
        x, y, w, hh = dg_row_rect(i)
        out.append(res_button("DlgRow%d" % i, x, y, w, hh, z=95, visible=False))
    for key, x, y, w, hh in dg_buttons():
        out.append(res_button("Dlg_" + key, x, y, w, hh, z=95, visible=False))
    out.append(res_entry("DlgEntry", DG_X + DG_PAD + 36.0, DG_ENTRY_Y, DG_W - 2.0 * DG_PAD - 48.0, 48.0, 4000, "Aim Trainer", "Text", z=96, visible=False))
    return out


def write_menu(path, text):
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("menu -> %s" % path)


def res_menu_art():
    """Full-screen loading-screen art over the blurred room; script shows it once its pak is resident."""
    art = ("\t\tMenuArt\n\t\t{\n\t\t\tControlName\tRuiPanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t%100\n\t\t\ttall\t%100\n"
           "\t\t\tzpos\t1\n\t\t\tvisible\t0\n\t\t\tenabled\t1\n\t\t\tscaleImage\t1\n\t\t\trui\t\"ui/custom_loadscreen_image.rpak\"\n\t\t}\n\n")
    shade = ("\t\tMenuArtShade\n\t\t{\n\t\t\tControlName\tImagePanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t%100\n\t\t\ttall\t%100\n"
             "\t\t\tzpos\t1\n\t\t\tvisible\t0\n\t\t\tenabled\t1\n\t\t\tscaleImage\t1\n\t\t\timage\t\"vgui/HUD/white\"\n"
             "\t\t\tdrawColor\t\"0 0 0 110\"\n\t\t}\n\n")
    return art + shade


def build_main_menu(path):
    out = [menu_head("aimt_main.menu")]
    out.append(res_menu_art())
    out.append(res_rui("ShellRui", "ui/fs_aimt_shell.rpak", 2))
    for name, rui in (("PlayRui", "fs_aimt_play"), ("TableRui", "fs_aimt_table"), ("DetailRui", "fs_aimt_detail"),
                      ("PlRui", "fs_aimt_pl"), ("PleRui", "fs_aimt_ple"), ("StatsRui", "fs_aimt_stats"),
                      ("HeatRui", "fs_aimt_heat"), ("SettingsRui", "fs_aimt_settings"), ("SetPrevRui", "fs_aimt_setprev"),
                      ("BenchRui", "fs_aimt_bench"), ("BenchRowsRui", "fs_aimt_benchrows")):
        out.append(res_rui(name, "ui/%s.rpak" % rui, 3 if name == "SetPrevRui" else 4, visible=False))
    out.append(res_rui("StatsLineRui", "ui/fs_aimt_line.rpak", 6, visible=False))
    for i in range(len(TOP_TABS)):
        out.append(res_button("Tab%d" % i, *top_tab_rect(i)))
    out.append(res_button("ArtBtn", *TOP_ART))
    for i, x, y, w, hh in disc_rows():
        out.append(res_button("Disc%d" % i, x, y, w, hh, visible=False))
    out.append(res_entry("SearchEntry", LEFT_X + 32.0, SEARCH_Y, LEFT_W - 36.0, SEARCH_H, 40, "Search scenarios", "Name, author or tag", visible=False))
    for i, x, y, w, hh in src_rows():
        out.append(res_button("Src%d" % i, x, y, w, hh, visible=False))
    for i, (x, y, w, hh) in enumerate(diff_layout()):
        out.append(res_button("Diff%d" % i, x, y, w, hh, visible=False))
    out.append(res_button("FavToggle", LEFT_X, FAV_Y, LEFT_W, SRC_STEP, visible=False))
    out.append(res_button("ImportBtn", LEFT_X, IMPORT_Y, LEFT_W, 36.0, visible=False))
    out.append(res_button("NewScn", LEFT_X, NEWSCN_Y, LEFT_W, 40.0, visible=False))
    star_w = TBL_COLS["name"][0] - 4.0 - TBL_X
    for i in range(TBL_ROWS):
        y = TBL_ROW_Y0 + i * TBL_ROW_H
        out.append(res_button("Star%d" % i, TBL_X, y, star_w, TBL_ROW_H, visible=False))
        out.append(res_button("Row%d" % i, TBL_X + star_w, y, TBL_W - star_w, TBL_ROW_H, visible=False, right_click=True))
    for i, (label, x, w) in enumerate(mode_layout()):
        out.append(res_button("Mode%d" % i, x, MODE_Y, w, MODE_H, visible=False))
    out.append(res_button("PlayBtn", DET_X, PLAYBTN_Y, DET_W, PLAYBTN_H, visible=False))
    for i, (label, x, y, w, hh) in enumerate(small_layout()):
        out.append(res_button("Small%d" % i, x, y, w, hh, visible=False))
    for i in range(PL_CARDS):
        out.append(res_button("Card%d" % i, *pl_card_rect(i), visible=False))
    new_r, imp_r = pl_btn_rects()
    out.append(res_button("NewPl", *new_r, visible=False))
    out.append(res_button("ImportPl", *imp_r, visible=False))
    for i in range(PL_ROWS):
        x, y, w, hh = pl_row_rect(i)
        out.append(res_button("Entry%d" % i, x, y, PL_PLAYS_L - x - 8.0, hh, z=50, visible=False, right_click=True))
        minus, plus = pl_plays_buttons(i)
        out.append(res_button("EntryMinus%d" % i, *minus, z=55, visible=False))
        out.append(res_button("EntryPlus%d" % i, *plus, z=55, visible=False))
        out.append(res_button("EntryRemove%d" % i, PL_RM_X, y + (hh - 44.0) / 2.0, PL_RM_W, 44.0, z=55, visible=False))
    out.append(res_button("AddScn", PL_MID_X, 0.0, PL_ADD_W, PL_ADD_H, visible=False))
    prev, vcx, nxt = pl_order_stepper()
    out.append(res_button("OrderPrev", *prev, visible=False))
    out.append(res_button("OrderNext", *nxt, visible=False))
    out.append(res_button("SkipToggle", *pl_skip_rect(), visible=False))
    out.append(res_button("CopyCode", *pl_copy_rect(), visible=False))
    out.append(res_entry("ShareCodeEntry", PL_SIDE_X + 118.0, PL_SHARE_Y + 4.0, PL_SIDE_W - 118.0 - 80.0, 36.0, 4000, "Share code", "Select and copy",
                         font_h=15, visible=False))
    for name, (label, x, w) in zip(("RenamePl", "DeletePl"), pl_edit_layout()):
        out.append(res_button(name, x, PL_EDIT_Y + 4.0, w, 36.0, visible=False))
    out.append(res_button("CtaPl", PL_SIDE_X, PL_CTA_Y, PL_SIDE_W, PL_CTA_H, visible=False))
    rw = text_w("Start over from the first scenario", 15, bold=True)
    out.append(res_button("RestartPl", PL_SIDE_X + (PL_SIDE_W - rw) / 2.0, PL_RESTART_Y, rw, 44.0, visible=False))
    out.append(res_button("ScnPick", *st_scn_button(), visible=False))
    for i, (label, x, y, w, hh) in enumerate(st_pill_layout()):
        out.append(res_button("StPill%d" % i, x, y, w, hh, visible=False))
    for i in range(len(SET_SECTIONS)):
        out.append(res_button("Sec%d" % i, LEFT_X, SET_SEC_Y0 + i * SET_SEC_STEP, LEFT_W, SET_SEC_STEP, visible=False))
    out.append(res_button("ApexSettings", LEFT_X + 8.0, SET_APEX_Y + 46.0, LEFT_W - 16.0, 32.0, visible=False))
    for i in range(SET_ROWS):
        x, y, w, hh = set_row_rect(i)
        out.append(res_button("SetRow%d" % i, x, y, w, hh, z=48, visible=False))
        out.append(res_button("SetToggle%d" % i, set_toggle_x() - 4.0, y + 10.0, 103.0, 40.0, visible=False))
        out.append(res_button("SetSlider%d" % i, SET_SLIDER_X - 8.0, y + 8.0, SET_SLIDER_W + 16.0, 44.0, visible=False))
        prev, vcx, nxt = set_choice(i)
        out.append(res_button("SetPrev%d" % i, *prev, visible=False))
        out.append(res_button("SetNext%d" % i, *nxt, visible=False))
    for i, (label, x, y, w, hh) in enumerate(set_button_rects()):
        out.append(res_button("SetBtn%d" % i, x, y, w, hh, visible=False))
    out.append(res_button("PkHue", PK_BAR_X, PK_HUE_Y - 8.0, PK_BAR_W, PK_BAR_H + 16.0, visible=False))
    out.append(res_button("PkShade", PK_BAR_X, PK_SHADE_Y - 8.0, PK_BAR_W, PK_BAR_H + 16.0, visible=False))
    for i in range(len(PK_SWATCHES)):
        out.append(res_button("PkSw%d" % i, PK_X + i * (PK_SW + PK_SW_GAP), PK_SW_Y, PK_SW, PK_SW, visible=False))
    for i in range(BM_RAIL_ROWS):
        out.append(res_button("BmRow%d" % i, *bm_rail_rect(i), visible=False))
    for i in range(BM_TIERS):
        out.append(res_button("BmTier%d" % i, *bm_tier_rect(i), visible=False))
    for i in range(BM_ROWS):
        out.append(res_button("BmScn%d" % i, *bm_row_rect(i), visible=False))
    out.append(res_button("BmBoard", *bm_board_rect(), visible=False))
    out.append(res_entry("PkEntry", PK_ENTRY[0] + 8.0, PK_ENTRY[1], PK_ENTRY[2] - 16.0, PK_ENTRY[3], 11, "Target color", "Red green blue, 0 to 255",
                         font_h=16, visible=False))
    out.extend(dialog_controls())
    out.append(MENU_TAIL)
    write_menu(path, "".join(out))


def build_editor_menu(path):
    out = [menu_head("aimt_editor.menu")]
    out.append(res_rui("EditorRui", "ui/fs_aimt_editor.rpak", 2))
    out.append(res_rui("EdfRui", "ui/fs_aimt_edf.rpak", 3))
    out.append(res_button("Back", ED_BACK_X - 4.0, 22.0, 16.0 + text_w("Scenarios", 16, bold=True) + 8.0, 44.0))
    for key, label, x, y, w, hh in ed_top_buttons():
        out.append(res_button("Btn_" + key, x, y, w, hh))
    for i in range(ED_SEC_ROWS):
        out.append(res_button("Sec%d" % i, LEFT_X, ED_SEC_Y0 + i * ED_SEC_STEP, LEFT_W, ED_SEC_STEP))
    out.append(res_button("AddSection", LEFT_X, ED_ADD_Y, LEFT_W, 40.0))
    rw = text_w("Remove this strafe pattern", 15, bold=True)
    out.append(res_button("RemoveSec", ED_MID_X + ED_MID_W - rw, ED_TOP - 6.0, rw, 44.0))
    for i in range(ED_FIELDS):
        x, y, fw = ed_field_rect(i)
        out.append(res_button("FieldCell%d" % i, x, y + 20.0, fw, 40.0, z=48))
        prev, nxt = ed_field_steps(i)
        out.append(res_button("FieldPrev%d" % i, *prev, z=55))
        out.append(res_button("FieldNext%d" % i, *nxt, z=55))
        out.append(res_entry("Field%d" % i, x + 12.0, y + 20.0, fw - 24.0, 40.0, 200, "Scenario value", "Value", font_h=18))
    out.extend(dialog_controls())
    out.append(MENU_TAIL)
    write_menu(path, "".join(out))


def build_results_menu(path):
    out = [menu_head("aimt_results.menu", cover=110)]
    out.append(res_rui("ResultsRui", "ui/fs_aimt_results.rpak", 2))
    out.append(res_rui("HistRui", "ui/fs_aimt_rhist.rpak", 4, visible=False))
    out.append(res_rui("SkillRui", "ui/fs_aimt_rskill.rpak", 3, visible=False))
    for i in range(len(RS_PILLS) + RS_SKILLS):
        out.append(res_rui("Line%d" % i, "ui/fs_aimt_line.rpak", 5, visible=False))
    for i, (label, x, y, w, hh) in enumerate(rs_tab_layout()):
        out.append(res_button("Tab%d" % i, x, y, w, hh))
    for i, (label, key, x, y, w, hh) in enumerate(rs_pill_layout()):
        out.append(res_button("Pill%d" % i, x, y, w, hh))
    for key, x, y, w, hh in rs_buttons():
        out.append(res_button("Btn_" + key, x, y, w, hh))
    out.append(MENU_TAIL)
    write_menu(path, "".join(out))


def build_pause_menu(path):
    out = [menu_head("aimt_pause.menu", cover=60)]
    out.append(res_rui("PauseRui", "ui/fs_aimt_pause.rpak", 2))
    out.append(res_rui("InspRui", "ui/fs_aimt_insp.rpak", 3))
    out.append(res_rui("RowsRui", "ui/fs_aimt_rows.rpak", 4))
    out.append(res_rui("AddRui", "ui/fs_aimt_addtgt.rpak", 80, visible=False))
    for i in range(len(PA_MENU)):
        out.append(res_button("Menu%d" % i, *pa_menu_rect(i)))
    for i, (label, x, y, w, hh) in enumerate(pa_tab_rects()):
        out.append(res_button("Tab%d" % i, x, y, w, hh))
    for i in range(PA_BOTS):
        sel, minus, plus, dele = pa_row_parts(i)
        out.append(res_button("TgtSel%d" % i, *sel))
        out.append(res_button("TgtMinus%d" % i, *minus, z=55))
        out.append(res_button("TgtPlus%d" % i, *plus, z=55))
        out.append(res_button("TgtDel%d" % i, *dele, z=55))
        x, y, w, hh = pa_row_rect(i)
        out.append(res_button("AddSlot%d" % i, x, y, w, 46.0, z=56, visible=False))
    out.append(res_button("RemoveAll", PA_RX + PA_RW - 90.0, 106.0, 90.0, 24.0))
    for key, label, x, y, w, hh in pa_head_buttons():
        out.append(res_button("Hb_" + key, x, y, w, hh))
    for k in range(PA_QUICK):
        out.append(res_button("Quick%d" % k, *pa_quick_rect(k)))
    for k in range(PA_TILES):
        out.append(res_button("Tile%d" % k, *pa_tile_rect(k), z=56))
    for k in range(PA_SWATCHES):
        out.append(res_button("Sw%d" % k, *pa_swatch_rect(k), z=56))
    for k in range(PA_SUMS):
        out.append(res_button("Sum%d" % k, *pa_sum_rect(k)))
    for i in range(PA_ROWS):
        for k in range(PA_CHIPS):
            out.append(res_button("RChip%d_%d" % (i, k), *pa_chip_rect(i, k)))
        prev, vcx, nxt = pa_step_rects(i)
        out.append(res_button("RPrev%d" % i, *prev))
        out.append(res_button("RNext%d" % i, *nxt))
        y = pa_row_y(i)
        out.append(res_button("RSlider%d" % i, PA_IX + PA_SL_X - 8.0, y + 4.0, PA_SL_W + 16.0, 36.0))
        out.append(res_button("RToggle%d" % i, pa_toggle_x() - 4.0, y + 6.0, 103.0, 32.0))
        for key, rect in zip(("A", "B"), pa_btn_rects(i)):
            out.append(res_button("RBtn%s%d" % (key, i), *rect))
    for key, label, x, y, w, hh in pa_foot_buttons():
        out.append(res_button("Foot_" + key, x, y, w, hh))
    out.append(res_button("AddBackdrop", 0.0, 0.0, 1600.0, 900.0, z=81, visible=False))
    for k in range(len(AT_FAKE)):
        out.append(res_button("AddFake%d" % k, *at_fake_rect(k), z=85, visible=False))
    for k in range(len(AT_SHAPES)):
        out.append(res_button("AddShape%d" % k, *at_shape_rect(k), z=85, visible=False))
    for k, (key, label, x, y, w, hh) in enumerate(at_setup_rects()):
        out.append(res_button("AddSetup%d" % k, x, y, w, hh, z=85, visible=False))
    out.append(res_button("AddCancel", *at_cancel_rect(), z=85, visible=False))
    out.extend(dialog_controls())
    out.append(MENU_TAIL)
    write_menu(path, "".join(out))


# ---------------------------------------------------------------------------
# Layout constants the scripts mirror (design px, 1600x900).
# ---------------------------------------------------------------------------
def layout_consts():
    hb0, hbw = hist_bar_rect(0)
    cx, cy, cw, ch = st_chart_rect()
    rcx, rcy, rcw, rch = RS_CHART
    rhx, rhy, rhw, rhh = RS_HIST
    c = {
        "DESIGN_W": 1600.0, "DESIGN_H": 900.0,
        "TOAST_Y": 90.0, "TOAST_H": 34.0,
        "TBL_ROWS": TBL_ROWS, "TBL_ROW_Y0": TBL_ROW_Y0, "TBL_ROW_H": TBL_ROW_H, "TBL_SCROLL_X": TBL_X + TBL_W - 3.0,
        "DET_IX": DET_IX, "DET_IW": DET_IW, "HIST_Y": HIST_Y, "HIST_H": HIST_H,
        "HIST_BAR_X0": hb0, "HIST_BAR_W": hbw, "HIST_BAR_GAP": 3.0, "HIST_BARS": HIST_BARS,
        "SRC_ROWS": len(SOURCES),
        "PL_CARDS": PL_CARDS, "PL_ROWS": PL_ROWS,
        "PL_CARD_X": PL_RAIL_X, "PL_CARD_Y0": PL_CARD_Y0, "PL_CARD_STEP": PL_CARD_STEP, "PL_CARD_H": PL_CARD_H,
        "PL_RAIL_X": PL_RAIL_X, "PL_RAIL_W": PL_RAIL_W,
        "PL_SKIP_KNOB_X": RIGHT_EDGE - 44.0 + 3.0, "PL_SKIP_KNOB_Y": PL_SKIP_Y + 30.0 - 9.0, "PL_SKIP_TRAVEL": 20.0,
        "SET_ROWS": SET_ROWS, "SET_ROW_X": SET_ROW_X, "SET_ROW_W": SET_ROW_W,
        "SET_ROW_Y0": SET_ROW_Y0, "SET_ROW_H": SET_ROW_H,
        "SET_SWITCH_X": SET_SWITCH_X, "SET_SLIDER_X": SET_SLIDER_X, "SET_SLIDER_W": SET_SLIDER_W,
        "SET_PREV_X": SET_PREV_X, "SET_PREV_Y": SET_PREV_Y, "SET_PREV_H": SET_PREV_H,
        "ST_DISC_X": ST_DISC_X, "ST_DISC_W": ST_COL_W, "ST_DISC_Y": ST_DISC_Y, "ST_DISC_STEP": ST_DISC_STEP,
        "ST_CHART_X": cx, "ST_CHART_Y": cy, "ST_CHART_W": cw, "ST_CHART_H": ch,
        "ST_NAME_X": ST_RIGHT_X, "ST_NAME_Y": TOP + 20.0,
        "ST_MOST_ROWS": ST_MOST_ROWS, "ST_RUNS": ST_RUNS, "HEAT_COLS": HEAT_COLS, "HEAT_ROWS": HEAT_ROWS,
        "RS_CHART_X": rcx, "RS_CHART_Y": rcy, "RS_CHART_W": rcw, "RS_CHART_H": rch,
        "RS_HIST_X": rhx, "RS_HIST_Y": rhy, "RS_HIST_W": rhw, "RS_HIST_H": rhh,
        "RS_CALC_ROWS": RS_CALC_ROWS,
        "LINE_SEGS": LINE_SEGS,
        "PA_BOTS": PA_BOTS, "PA_ROWS": PA_ROWS, "PA_CHIPS": PA_CHIPS, "PA_QUICK": PA_QUICK, "PA_TILES": PA_TILES,
        "PA_SWATCHES": PA_SWATCHES, "PA_SUMS": PA_SUMS, "PA_MENU_N": len(PA_MENU),
        "PA_X": PA_X, "PA_W": PA_W, "PA_MENU_Y0": PA_MENU_Y0, "PA_MENU_H": PA_MENU_H,
        "PA_RX": PA_RX, "PA_RW": PA_RW, "PA_RY0": PA_RY0, "PA_RSTEP": PA_RSTEP, "PA_RH": PA_RH,
        "PA_IX": PA_IX, "PA_IW": PA_IW, "PA_ROW_Y0": PA_ROW_Y0, "PA_ROW_H": PA_ROW_H,
        "PA_SL_X": PA_IX + PA_SL_X, "PA_SL_W": PA_SL_W,
        "PA_TILE_X0": pa_tile_rect(0)[0], "PA_TILE_Y": pa_tile_rect(0)[1], "PA_TILE_W": pa_tile_rect(0)[2],
        "PA_TILE_H": pa_tile_rect(0)[3], "PA_TILE_STEP": pa_tile_rect(1)[0] - pa_tile_rect(0)[0],
        "PA_SW_X0": pa_swatch_rect(0)[0], "PA_SW_Y": pa_swatch_rect(0)[1], "PA_SW_STEP": pa_swatch_rect(1)[0] - pa_swatch_rect(0)[0],
        "PA_ICO_X": PA_IX, "PA_ICO_Y": 112.0,
        "AT_FAKE_X0": at_fake_rect(0)[0], "AT_FAKE_Y": at_fake_rect(0)[1], "AT_FAKE_STEP": at_fake_rect(1)[0] - at_fake_rect(0)[0],
        "AT_SHAPE_X0": at_shape_rect(0)[0], "AT_SHAPE_Y0": at_shape_rect(0)[1], "AT_SHAPE_W": at_shape_rect(0)[2],
        "AT_SHAPE_H": at_shape_rect(0)[3], "AT_SHAPE_STEP_X": at_shape_rect(1)[0] - at_shape_rect(0)[0],
        "AT_SHAPE_STEP_Y": at_shape_rect(5)[1] - at_shape_rect(0)[1], "AT_SETUPS": len(AT_SETUPS),
        "AT_SETUP_IDS": " ".join(k for k, label in AT_SETUPS), "AT_SHAPE_IDS": " ".join(AT_SHAPES),
        "HUD_PLATE_W": HUD_PLATE_W, "HUD_PLATE_H": HUD_PLATE_H, "HUD_TIMER_W": HUD_TIMER_W, "HUD_TIMER_H": HUD_TIMER_H,
        "HUD_NAME_W": HUD_NAME_W, "HUD_NAME_H": HUD_NAME_H, "HUD_PLACE_KEYS": HUD_PLACE_KEYS, "HUD_PLACE_PTS": HUD_PLACE_PTS,
        "SET_TOGGLE_X": set_toggle_x(), "ITEM_INSET": ITEM_INSET, "DISC_Y0": DISC_Y0, "DISC_STEP": DISC_STEP,
        "LEFT_X": LEFT_X, "LEFT_W": LEFT_W, "SET_SEC_Y0": SET_SEC_Y0, "SET_SEC_STEP": SET_SEC_STEP,
        "ED_SEC_Y0": ED_SEC_Y0, "ED_SEC_STEP": ED_SEC_STEP, "BM_X": BM_X,
        "PL_SIDE_X": PL_SIDE_X, "PL_SIDE_W": PL_SIDE_W, "PL_PROG_Y": PL_PROG_Y,
        "TBL_X": TBL_X, "TBL_W": TBL_W, "PL_MID_W": PL_MID_W,
        "HUD_BAR_X": 800.0 - HUD_BAR_W / 2.0, "HUD_BAR_W": HUD_BAR_W, "HUD_BAR_Y": 80.0, "HUD_BAR_H": 6.0,
        "ED_FIELDS": ED_FIELDS, "ED_SEC_ROWS": ED_SEC_ROWS, "ED_CHECKS": ED_CHECKS,
        "DG_ROWS": DG_ROWS, "ED_NAME_X": ED_NAME_X, "ED_BAR_CY": 44.0,
        "ED_FIELD_Y0": ED_FIELD_Y0, "ED_FIELD_STEP": ED_FIELD_STEP, "ED_MID_X": ED_MID_X, "ED_MID_W": ED_MID_W,
        "ED_FIELD_STEP_W": ED_FIELD_STEP_W, "ED_PREV_X": ED_RIGHT_X, "ED_PREV_Y": ED_PREV_Y, "ED_PREV_W": ED_RIGHT_W, "ED_PREV_H": ED_PREV_H,
        "DG_ROW_Y0": DG_ROW_Y0, "DG_ROW_H": DG_ROW_H, "DG_SCROLL_X": DG_X + DG_W - DG_PAD + 6.0,
        "PL_ROW_Y0": PL_ROW_Y0, "PL_ROW_H": PL_ROW_H, "PL_MID_X": PL_MID_X, "PL_SCROLL_X": PL_MID_X + PL_MID_W + 4.0,
        "GLASS_BOXES": GLASS_BOXES, "GLASS_TINT": GLASS_TINT,
        "PK_X": PK_X, "PK_Y": PK_Y, "PK_BAR_X": PK_BAR_X, "PK_BAR_W": PK_BAR_W, "PK_BAR_H": PK_BAR_H,
        "PK_HUE_Y": PK_HUE_Y, "PK_SHADE_Y": PK_SHADE_Y, "PK_HUE_SEGS": PK_HUE_SEGS, "PK_SHADE_SEGS": PK_SHADE_SEGS,
        "PK_SW_Y": PK_SW_Y, "PK_SW": PK_SW, "PK_SW_GAP": PK_SW_GAP, "PK_SWATCHES": len(PK_SWATCHES),
        "PK_SWATCH_RGB": " ".join("%d %d %d" % c for c in PK_SWATCHES),
        "BM_RAIL_ROWS": BM_RAIL_ROWS, "BM_TIERS": BM_TIERS, "BM_ROWS": BM_ROWS,
        "BM_RAIL_Y0": BM_RAIL_Y0, "BM_RAIL_STEP": BM_RAIL_STEP, "BM_TIER_Y0": BM_TIER_Y0, "BM_TIER_STEP": BM_TIER_STEP,
        "BM_ROW_X": bm_row_rect(0)[0], "BM_ROW_W": bm_row_rect(0)[2], "BM_ROW_Y0": BM_ROW_Y0, "BM_ROW_H": BM_ROW_H,
        "BM_BAR_X": BM_BAR_X, "BM_BAR_W": BM_BAR_W,
        "BM_RANKBAR_X": BM_RANKBAR_X, "BM_RANKBAR_W": BM_RANKBAR_W, "BM_RANKBAR_Y": BM_RANKBAR_Y,
        "BM_MARK_X": LEFT_X - 2.0,
        "BM_BOARD_Y": BM_BOARD_Y, "BM_BOARD_H": BM_BOARD_H,
        "DET_X": DET_X, "DET_W": DET_W, "DET_TAG_Y": 120.0, "MODE_Y": MODE_Y, "MODE_H": MODE_H,
        "RS_X": RS_X, "RS_R": RS_R, "RS_TAG_Y": 92.0, "RS_PILL_Y": RS_PILL_Y, "RS_PILLS": len(RS_PILLS),
        "RS_PILL_W": " ".join("%g" % rs_pill_w(label) for label, key in RS_PILLS),
        "RS_CHART_SK_H": RS_CHART_SK_H, "RS_GRID": RS_GRID, "RS_SKILLS": RS_SKILLS,
        "RS_SK_X0": rs_skill_rect(0)[0], "RS_SK_Y": RS_SK_Y, "RS_SK_W": rs_skill_rect(0)[2], "RS_SK_H": RS_SK_H,
        "RS_SK_STEP": rs_skill_rect(1)[0] - rs_skill_rect(0)[0], "RS_SPARK_W": RS_SPARK_W, "RS_SPARK_H": RS_SPARK_H,
        "RS_STAT_ROWS": RS_STAT_ROWS, "RS_STATS_X": RS_STATS_X, "RS_STATS_Y0": RS_STATS_Y0, "RS_STATS_STEP": RS_STATS_STEP,
        "SET_PREV_W": SET_PREV_W, "SP_KV": SP_KV, "SP_KEY_Y": SP_KEY_Y, "SP_NODES": SP_NODES,
        "HUD_TS_W": HUD_TS_W, "HUD_TS_H": HUD_TS_H, "HUD_HINT_W": HUD_HINT_W, "HUD_HINT_H": HUD_HINT_H,
        "PL_STRIP_SEGS": PL_STRIP_SEGS, "PL_STRIP_H": PL_STRIP_H,
    }
    for name, hexv in PAL.items():
        c["C_" + name] = tuple(int(hexv[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    c["A_PLATE"], c["A_PLATE2"], c["A_HUD"], c["A_STROKE"], c["A_STROKE2"] = A_PLATE, A_PLATE2, A_HUD, A_STROKE, A_STROKE2
    # glass rects per tab as "x y w h x y w h ..." (design px)
    for tab, rects in GLASS_TABS.items():
        c["GL_" + tab] = " ".join("%g %g %g %g" % r for r in rects)
    return c


ALPHA_FN = """global function AimTL_Alpha

float function AimTL_S2L( float c )
{
	return c <= 0.04045 ? c / 12.92 : pow( ( c + 0.055 ) / 1.055, 2.4 )
}

float function AimTL_L2S( float c )
{
	return c <= 0.0031308 ? c * 12.92 : 1.055 * pow( c, 1.0 / 2.4 ) - 0.055
}

// Palette alphas are sRGB blends; RUI blends in linear light. Returns the alpha that looks the same
// over the surface the colour sits on (a plate for light colours, the backdrop art for dark ones).
float function AimTL_Alpha( vector srgb, float a )
{
	if ( a <= 0.0 || a >= 1.0 )
		return a
	float lc = 0.2126 * AimTL_S2L( srgb.x ) + 0.7152 * AimTL_S2L( srgb.y ) + 0.0722 * AimTL_S2L( srgb.z )
	float cs = AimTL_L2S( lc )
	float bs = cs >= AIMTL_BLEND_PLATE_BG ? AIMTL_BLEND_PLATE_BG : AIMTL_BLEND_ART_BG
	float lb = AimTL_S2L( bs )
	float den = lc - lb
	if ( den < 0.002 && den > -0.002 )
		return a
	float r = ( AimTL_S2L( bs + a * ( cs - bs ) ) - lb ) / den
	if ( r < 0.0 )
		return 0.0
	return r > 1.0 ? 1.0 : r
}"""


def export_layout(path):
    lines = ["// Generated by SERE tools/gen_fs_aimt.py; edit the generator, not this file.", ""]
    consts = layout_consts()
    for k in sorted(consts):
        v = consts[k]
        if isinstance(v, tuple):
            lines.append("global const vector AIMTL_%s = < %s, %s, %s >" % ((k,) + tuple(repr(round(x, 4)) for x in v)))
        elif isinstance(v, str):
            lines.append("global const string AIMTL_%s = \"%s\"" % (k, v))
        elif isinstance(v, int):
            lines.append("global const int AIMTL_%s = %d" % (k, v))
        else:
            lines.append("global const float AIMTL_%s = %s" % (k, repr(float(round(v, 4)))))
    lines.append("global const float AIMTL_BLEND_PLATE_BG = %r" % BLEND_PLATE_BG)
    lines.append("global const float AIMTL_BLEND_ART_BG = %r" % BLEND_ART_BG)
    lines += ["", ALPHA_FN]
    text = "\n".join(lines) + "\n"
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("layout -> %s" % path)


NAMES = ["fs_aimt_shell", "fs_aimt_play", "fs_aimt_table", "fs_aimt_detail", "fs_aimt_pl", "fs_aimt_ple",
         "fs_aimt_stats", "fs_aimt_heat", "fs_aimt_line", "fs_aimt_settings", "fs_aimt_bench", "fs_aimt_benchrows", "fs_aimt_editor", "fs_aimt_edf",
         "fs_aimt_results", "fs_aimt_rhist", "fs_aimt_rskill", "fs_aimt_setprev", "fs_aimt_pause", "fs_aimt_insp", "fs_aimt_rows", "fs_aimt_addtgt", "fs_aimt_hud",
         "fs_aimt_dialog"]


def defaults(name):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


def build_all():
    out = {}
    for fn in (build_shell, build_play, build_table, build_detail, build_pl, build_ple, build_stats, build_heat,
               build_bench, build_benchrows, build_line, build_settings, build_setprev, build_editor, build_edf, build_results, build_rhist, build_rskill, build_pause, build_insp, build_rows,
               build_addtgt, build_hud, build_dialog):
        fn()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--menus", default=None)
    ap.add_argument("--layout", default=None)
    a = ap.parse_args()
    build_all()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mdir = a.menus or os.path.join(root, "examples", "fs_aimt_shell")
    build_main_menu(os.path.join(mdir, "aimt_main.menu"))
    build_editor_menu(os.path.join(mdir, "aimt_editor.menu"))
    build_results_menu(os.path.join(mdir, "aimt_results.menu"))
    build_pause_menu(os.path.join(mdir, "aimt_pause.menu"))
    export_layout(a.layout or os.path.join(mdir, "sh_aimt_layout.gnut"))
