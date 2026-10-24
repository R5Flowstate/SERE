"""Lobby > Mods tab for the S21 bridge: browse, installed, downloads.

Every view is drawn by fullscreen 1920x1080 RUIs in screen space (the lobby
tab strip owns y 0..84). The generated mods.res places invisible RuiButtons
exactly over what the RUIs draw; ui/lobby_panel_mods.nut recolours args on
hover and selection and writes all text. Layout is authored in the 1920x1080
space of the design canvas, so design px are screen px.

  py -3 gen_fs_mods.py [--res <mods.res>] [--layout <sh_mods_layout.gnut>]
"""

import argparse
import json
import math
import os

from gen_fs_mrec import Hud, srgb, WHITE, CANVAS_W, CANVAS_H

HEAD = "TitanfallBold"
BODY = "DefaultRegularFont"
BOLD = "DefaultBoldFont"
# design CSS px -> RUI font size
FONT = 1.333

INK = srgb('0e0f11')
PANEL_A = 0.55
ASIDE_A = 0.60

# rough glyph advance per CSS px of font size (the engine measures the real width)
ADV_BODY = 0.52
ADV_BOLD = 0.56
ADV_HEAD = 0.50

X0, X1 = 72.0, 1848.0
PANEL_TOP = 84.0
# the design ground (#16181C) over the blurred lobby scene
BACKDROP = (22, 24, 28, 236)


def text_w(label, size, bold=False, head=False):
    adv = ADV_HEAD if head else (ADV_BOLD if bold else ADV_BODY)
    return len(label) * size * adv


class ModsHud(Hud):
    def __init__(self):
        super().__init__()
        g = self.g
        self.c_white = g.color(WHITE)
        self.c_ink = g.color(INK)
        self._colors = {}
        self._meta = {}
        self.circle = g.asset("circle")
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

    def col(self, rgb, a=1.0):
        key = (rgb, a)
        if key not in self._colors:
            self._colors[key] = self.g.color(rgb, a)
        return self._colors[key]

    def w(self, a):
        return self.col(WHITE, a)

    def black(self, a):
        return self.col((0.0, 0.0, 0.0), a)

    def acol(self, name):
        return self.g.arg_color(name)

    def head(self, size, col, key=None):
        sid = self.style("h%s_%s" % (size, key or col), HEAD, round(size * FONT), col)
        self._meta[sid] = (size, True)
        return sid

    def body(self, size, col, bold=False, key=None):
        sid = self.style("%s%s_%s" % ("bb" if bold else "b", size, key or col), BOLD if bold else BODY, round(size * FONT), col)
        self._meta[sid] = (size, False)
        return sid

    def t(self, style, x, y, ax=0.0, ay=0.5, arg=None, literal=None, layer=8):
        g = self.g
        self.text(style, g.px(x, y), anchor=g.v2(ax, ay), arg=arg, literal=literal, layer=layer)

    def t_at(self, style, pos_arg, ax=0.0, ay=0.5, arg=None, literal=None, layer=8):
        self.text(style, self.g.arg_v2(pos_arg), anchor=self.g.v2(ax, ay), arg=arg, literal=literal, layer=layer)

    def r(self, x, y, w, h, col, layer, art=None):
        return self.rect(x, y, w, h, col, layer, art)

    def frame(self, x, y, w, h, col, layer, t=1.0):
        self.r(x, y, w, t, col, layer)
        self.r(x, y + h - t, w, t, col, layer)
        self.r(x, y + t, t, h - 2.0 * t, col, layer)
        self.r(x + w - t, y + t, t, h - 2.0 * t, col, layer)

    def quad_args(self, prefix, col, layer, art=None):
        g = self.g
        tl, tr, bl = (g.arg_v2(prefix + s) for s in ("TL", "TR", "BL"))
        return self.quad(tl, tr, bl, col, layer, art)

    def frame_args(self, prefix, col, layer):
        """Four 1px border quads placed by the script: <prefix>T/B/L/R + TL/TR/BL."""
        for side in "TBLR":
            self.quad_args(prefix + side, col, layer)

    def seg(self, x0, y0, x1, y1, t, col, layer):
        import math
        g = self.g
        dx, dy = x1 - x0, y1 - y0
        ln = max(math.hypot(dx, dy), 0.001)
        nx, ny = -dy / ln * t * 0.5, dx / ln * t * 0.5
        return self.quad(g.px(x0 + nx, y0 + ny), g.px(x1 + nx, y1 + ny), g.px(x0 - nx, y0 - ny), col, layer)

    def chevron(self, cx, cy, up, col, layer, w=14.0, h=8.0, t=2.0):
        tip = cy - h / 2.0 if up else cy + h / 2.0
        back = cy + h / 2.0 if up else cy - h / 2.0
        self.seg(cx - w / 2.0, back, cx, tip, t, col, layer)
        self.seg(cx, tip, cx + w / 2.0, back, t, col, layer)

    def magnifier(self, x, y, col, bg, layer):
        """20px search glyph, top-left at (x, y)."""
        self.r(x, y, 14.0, 14.0, col, layer, art=self.circle)
        self.r(x + 2.0, y + 2.0, 10.0, 10.0, bg, layer + 1, art=self.circle)
        self.seg(x + 11.5, y + 11.5, x + 18.0, y + 18.0, 2.0, col, layer + 1)

    def check(self, x, y, col, layer, s=1.0):
        """Check mark in an s*14 box at (x, y)."""
        self.seg(x + 1.5 * s, y + 7.5 * s, x + 5.5 * s, y + 11.0 * s, 2.0, col, layer)
        self.seg(x + 5.0 * s, y + 11.3 * s, x + 12.5 * s, y + 3.0 * s, 2.0, col, layer)

    def trash(self, x, y, col, layer):
        """18px trash glyph, top-left at (x, y)."""
        self.r(x + 2.0, y + 4.0, 14.0, 2.0, col, layer)
        self.r(x + 6.5, y + 1.0, 5.0, 2.0, col, layer)
        self.r(x + 4.0, y + 7.0, 2.0, 10.0, col, layer)
        self.r(x + 12.0, y + 7.0, 2.0, 10.0, col, layer)
        self.r(x + 4.0, y + 15.0, 10.0, 2.0, col, layer)

    def save(self, name):
        g = self.g
        g.args = {k: v for k, v in g.args.items()}
        return super().save(name)


# ---------------------------------------------------------------------------
# Shell: title, subtitle, view tabs, key hints, toast, state card
# ---------------------------------------------------------------------------
# the lobby emblem covers roughly x < 190, y < 160 of the screen
VIEW_Y, VIEW_H = 168.0, 52.0
VIEWS = [("BROWSE", 128.0), ("INSTALLED", 186.0), ("DOWNLOADS", 190.0)]
VIEW_GAP = 6.0
SUB_Y = VIEW_Y + VIEW_H / 2.0
SUB_X = X0 + sum(w for _, w in VIEWS) + VIEW_GAP * (len(VIEWS) - 1) + 36.0
CONTENT_Y = VIEW_Y + VIEW_H + 24.0
HINT_Y = 1048.0
HINTS = 4
SPIN_DOTS, SPIN_SIZE, SPIN_RADIUS, SPIN_DOT = 10, 72.0, 28.0, 10.0
# the browse grid's centre; the spinner and its label sit there while the catalog first loads
SPIN_X, SPIN_Y = 696.0, 540.0
TOAST_Y, TOAST_H = 960.0, 44.0
STATE_X, STATE_W, STATE_H = X0, 592.0, 420.0
# a state card sits at the top of the content, or under the browse toolbar when that stays up
STATE_YS = [CONTENT_Y, CONTENT_Y + 70.0]
STATE_PAD = 40.0
STATE_BTN_H = 54.0


def view_tabs():
    out = []
    x = X0
    for label, w in VIEWS:
        out.append((label, x, VIEW_Y, w, VIEW_H))
        x += w + VIEW_GAP
    return out


def state_button(slot):
    return STATE_X + STATE_PAD, STATE_YS[slot] + STATE_H - STATE_PAD - STATE_BTN_H, 260.0, STATE_BTN_H


def build_shell():
    h = ModsHud()
    h.check(SUB_X, SUB_Y - 9.0, h.acol("subIcon"), 4, s=1.3)
    h.t_at(h.body(20, h.w(0.6)), "subPos", arg="subText", layer=4)

    for i, (label, x, y, w, hh) in enumerate(view_tabs()):
        h.r(x, y, w, hh, h.acol("tabBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("tabEdge%d" % i), 3)
        tstyle = h.head(22, h.acol("tabText%d" % i), key="tab%d" % i)
        if i == 0:
            h.t(tstyle, x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)
        else:
            h.t(tstyle, x + 26.0, y + hh / 2.0, literal=label, layer=4)
            h.t(h.body(17, h.acol("tabCount%d" % i), True, key="tc%d" % i), x + w - 26.0, y + hh / 2.0, 1.0, 0.5,
                arg="tabCountText%d" % i, layer=4)
    dx = view_tabs()[2][1] + view_tabs()[2][3] - 26.0 - 10.0
    h.r(dx, VIEW_Y + VIEW_H / 2.0 - 5.0, 10.0, 10.0, h.acol("tabDot"), 4)

    for i in range(HINTS):
        h.quad_args("hintKey%d" % i, h.c_white, 6)
        h.t_at(h.body(15, h.c_ink, True), "hintKeyPos%d" % i, 0.5, 0.5, arg="hintKeyText%d" % i, layer=7)
        h.t_at(h.body(19, h.w(0.8)), "hintPos%d" % i, arg="hintText%d" % i, layer=7)

    # loading spinner: a ring of dots the script fades round each frame
    g = h.g
    ring = h.transform(g.arg_v2("spinPos"), g.size(SPIN_SIZE, SPIN_SIZE), anchor=h.anchor_c)
    for i in range(SPIN_DOTS):
        a = 2.0 * math.pi * i / SPIN_DOTS - math.pi / 2.0
        nx = 0.5 + math.cos(a) * SPIN_RADIUS / SPIN_SIZE
        ny = 0.5 + math.sin(a) * SPIN_RADIUS / SPIN_SIZE
        dot = h.transform(g.v2(round(nx, 6), round(ny, 6)), g.size(SPIN_DOT, SPIN_DOT), anchor=h.anchor_c, parent=ring)
        h.image(dot, h.acol("spinDot%d" % i), 20, art=h.circle)
    h.t_at(h.body(18, h.w(0.6), True), "spinLabelPos", 0.5, 0.5, arg="spinLabel", layer=20)

    h.quad_args("toast", h.acol("toastBg"), 30)
    h.t_at(h.body(19, h.acol("toastText"), True), "toastPos", 0.5, 0.5, arg="toastMsg", layer=31)

    h.quad_args("stateCard", h.acol("stateBg"), 10)
    h.frame_args("stateEdge", h.acol("stateEdgeCol"), 11)
    h.quad_args("stateTop", h.acol("stateBar"), 12)
    h.t_at(h.body(17, h.acol("stateKickerCol"), True), "stateKickerPos", arg="stateKicker", layer=12)
    h.t_at(h.head(38, h.acol("stateTitleCol")), "stateTitlePos", arg="stateTitle", layer=12)
    h.t_at(h.body(19, h.acol("stateBodyCol")), "stateBodyPos", 0.0, 0.0, arg="stateBody", layer=12)
    h.quad_args("stateBtn", h.acol("stateBtnBg"), 12)
    h.t_at(h.head(22, h.acol("stateBtnText")), "stateBtnPos", 0.5, 0.5, arg="stateBtnLabel", layer=13)
    return h.save("fs_mods_shell")


# ---------------------------------------------------------------------------
# Browse: search, category chips, sort, 8 cards, pager
# ---------------------------------------------------------------------------
BR_X, BR_R = X0, 1320.0
TOOL_Y, TOOL_H = CONTENT_Y, 52.0
SEARCH_X, SEARCH_W = X0, 400.0
CHIPS = [("ALL", 64.0), ("WEAPONS", 116.0), ("MAPS", 82.0), ("MODES", 92.0), ("COSMETICS", 134.0), ("AUDIO", 90.0)]
CHIP_X0, CHIP_GAP, CHIP_Y, CHIP_H = 484.0, 6.0, CONTENT_Y + 4.0, 44.0
SORT_X, SORT_W = 1110.0, 210.0
CARD_Y0, CARD_W, CARD_H, CARD_GAP = CONTENT_Y + 70.0, 301.0, 248.0, 14.0
CARD_COLS, CARD_ROWS = 4, 2
CARDS = CARD_COLS * CARD_ROWS
TILE_H = 132.0
PAGER_Y, PAGER_H = CARD_Y0 + 2 * 248.0 + 14.0 + 18.0, 48.0
PAGE_PREV_X, PAGE_NEXT_X, PAGE_BTN = 1124.0, 1272.0, 48.0


def chip_rects():
    out = []
    x = CHIP_X0
    for label, w in CHIPS:
        out.append((label, x, CHIP_Y, w, CHIP_H))
        x += w + CHIP_GAP
    return out


def card_rect(i):
    c, r = i % CARD_COLS, i // CARD_COLS
    return BR_X + c * (CARD_W + CARD_GAP), CARD_Y0 + r * (CARD_H + CARD_GAP), CARD_W, CARD_H


def build_browse():
    h = ModsHud()
    sx, sy = SEARCH_X, TOOL_Y
    h.r(sx, sy, SEARCH_W, TOOL_H, h.acol("searchBg"), 2)
    h.frame(sx, sy, SEARCH_W, TOOL_H, h.acol("searchEdge"), 3)
    h.magnifier(sx + 18.0, sy + 16.0, h.acol("searchIcon"), h.col(srgb('101114')), 4)
    h.t(h.body(20, h.w(0.45)), sx + 50.0, sy + TOOL_H / 2.0, arg="searchHint", layer=4)

    for i, (label, x, y, w, hh) in enumerate(chip_rects()):
        h.r(x, y, w, hh, h.acol("chipBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("chipEdge%d" % i), 3)
        h.t(h.head(18, h.acol("chipText%d" % i), key="chip%d" % i), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)

    h.r(SORT_X, TOOL_Y, SORT_W, TOOL_H, h.acol("sortBg"), 2)
    h.frame(SORT_X, TOOL_Y, SORT_W, TOOL_H, h.acol("sortEdge"), 3)
    h.t(h.body(18, h.acol("sortGlyph")), SORT_X + 16.0, TOOL_Y + TOOL_H / 2.0, literal="<", layer=4)
    h.t(h.body(18, h.acol("sortGlyph")), SORT_X + SORT_W - 16.0, TOOL_Y + TOOL_H / 2.0, 1.0, 0.5, literal=">", layer=4)
    h.t(h.body(18, h.w(0.85)), SORT_X + SORT_W / 2.0, TOOL_Y + TOOL_H / 2.0, 0.5, 0.5, arg="sortText", layer=4)

    for i in range(CARDS):
        x, y, w, hh = card_rect(i)
        h.r(x, y, w, hh, h.acol("cardBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("cardEdge%d" % i), 4, t=2.0)
        h.r(x + 2.0, y + 2.0, w - 4.0, TILE_H, h.acol("cardTile%d" % i), 3)
        h.t(h.head(48, h.w(0.9)), x + w / 2.0, y + 2.0 + TILE_H / 2.0, 0.5, 0.5, arg="cardInit%d" % i, layer=5)
        h.quad_args("cardBadge%d" % i, h.acol("cardBadgeBg%d" % i), 5)
        h.t_at(h.body(15, h.acol("cardBadgeText%d" % i), True, key="cbt%d" % i), "cardBadgePos%d" % i, 0.5, 0.5, arg="cardBadge%d" % i, layer=6)
        h.quad_args("cardOff%d" % i, h.c_white, 5)
        h.t_at(h.body(15, h.c_ink, True), "cardOffPos%d" % i, 0.5, 0.5, arg="cardOff%d" % i, layer=6)
        by = y + 2.0 + TILE_H
        h.t(h.head(24, h.c_white), x + 18.0, by + 26.0, arg="cardName%d" % i, layer=5)
        h.t(h.body(16, h.w(0.55)), x + w - 18.0, by + 26.0, 1.0, 0.5, arg="cardVer%d" % i, layer=5)
        h.t(h.body(17, h.w(0.65)), x + 18.0, by + 54.0, arg="cardOwner%d" % i, layer=5)
        h.check(x + 18.0, by + 79.0, h.acol("cardCheck%d" % i), 5, s=1.0)
        h.t(h.body(14, h.acol("cardVerified%d" % i), True, key="cv%d" % i), x + 38.0, by + 86.0, arg="cardVerifiedText%d" % i, layer=5)
        h.t_at(h.body(16, h.w(0.45)), "cardMetaPos%d" % i, arg="cardMeta%d" % i, layer=5)

    h.t(h.body(18, h.w(0.6)), X0, PAGER_Y + PAGER_H / 2.0, arg="pagerCount", layer=4)
    for key, x in (("prev", PAGE_PREV_X), ("next", PAGE_NEXT_X)):
        h.r(x, PAGER_Y, PAGE_BTN, PAGE_BTN, h.acol(key + "Bg"), 2)
        h.frame(x, PAGER_Y, PAGE_BTN, PAGE_BTN, h.acol(key + "Edge"), 3)
        h.t(h.body(22, h.acol(key + "Glyph"), key=key), x + PAGE_BTN / 2.0, PAGER_Y + PAGE_BTN / 2.0, 0.5, 0.5,
            literal="<" if key == "prev" else ">", layer=4)
    h.t(h.body(18, h.c_white), (PAGE_PREV_X + PAGE_BTN + PAGE_NEXT_X) / 2.0, PAGER_Y + PAGER_H / 2.0, 0.5, 0.5, arg="pagerPage", layer=4)
    return h.save("fs_mods_browse")


# ---------------------------------------------------------------------------
# Detail aside
# ---------------------------------------------------------------------------
DT_X, DT_Y, DT_W, DT_H = 1348.0, CONTENT_Y, 500.0, 996.0 - CONTENT_Y
DT_HERO_H = 429.0 - CONTENT_Y - 1.0
DT_PAD = 28.0
DT_IX, DT_IW = DT_X + DT_PAD, DT_W - 2.0 * DT_PAD
DT_TITLE_Y = 478.0
DT_SUB_Y = 514.0
DT_CHIP_Y, DT_CHIP_H = 540.0, 28.0
DT_CHIPS = 3
DT_RULE0, DT_RULE1 = 586.0, 666.0
DT_DT_Y, DT_DD_Y = 612.0, 642.0
DT_DESC_Y = 684.0
DT_DEPS_LABEL_Y = 820.0
DT_DEP_Y0, DT_DEP_H = 834.0, 34.0
DT_DEPS = 2
DT_BTN_Y, DT_BTN_H = DT_Y + DT_H - DT_PAD - 64.0, 64.0
DT_STATS = ["SIZE", "DOWNLOADS", "UPDATED"]


def detail_button():
    return DT_IX, DT_BTN_Y, DT_IW, DT_BTN_H


def build_detail():
    h = ModsHud()
    h.r(DT_X, DT_Y, DT_W, DT_H, h.black(ASIDE_A), 2)
    h.frame(DT_X, DT_Y, DT_W, DT_H, h.w(0.1), 3)
    h.r(DT_X + 1.0, DT_Y + 1.0, DT_W - 2.0, DT_HERO_H, h.acol("heroBg"), 3)
    h.t(h.head(88, h.w(0.92)), DT_X + DT_W / 2.0, DT_Y + 1.0 + DT_HERO_H / 2.0, 0.5, 0.5, arg="heroInit", layer=4)
    h.t(h.head(40, h.c_white), DT_IX, DT_TITLE_Y, arg="dtName", layer=4)
    h.t(h.body(18, h.w(0.65)), DT_IX, DT_SUB_Y, arg="dtSub", layer=4)
    for i in range(DT_CHIPS):
        h.frame_args("dtChip%d" % i, h.w(0.25), 4)
        h.t_at(h.body(15, h.w(0.8), True), "dtChipPos%d" % i, 0.5, 0.5, arg="dtChip%d" % i, layer=5)
    h.r(DT_IX, DT_RULE0, DT_IW, 1.0, h.w(0.1), 4)
    h.r(DT_IX, DT_RULE1, DT_IW, 1.0, h.w(0.1), 4)
    cw = (DT_IW - 20.0) / 3.0
    for i, label in enumerate(DT_STATS):
        cx = DT_IX + i * (cw + 10.0)
        h.t(h.body(14, h.w(0.5)), cx, DT_DT_Y, literal=label, layer=4)
        h.t(h.body(20, h.c_white), cx, DT_DD_Y, arg="dtStat%d" % i, layer=4)
    h.t(h.body(19, h.w(0.75)), DT_IX, DT_DESC_Y, 0.0, 0.0, arg="dtDesc", layer=4)
    h.t(h.body(14, h.w(0.5)), DT_IX, DT_DEPS_LABEL_Y, arg="dtDepsLabel", layer=4)
    for i in range(DT_DEPS):
        y = DT_DEP_Y0 + i * DT_DEP_H
        h.t(h.body(18, h.c_white), DT_IX, y + DT_DEP_H / 2.0, arg="dtDep%d" % i, layer=4)
        h.t(h.body(18, h.w(0.5)), DT_IX + DT_IW, y + DT_DEP_H / 2.0, 1.0, 0.5, arg="dtDepState%d" % i, layer=4)
    h.r(DT_IX, DT_DEP_Y0 + DT_DEP_H, DT_IW, 1.0, h.acol("dtDepRule"), 4)
    bx, by, bw, bh = detail_button()
    h.r(bx, by, bw, bh, h.acol("dtBtnBg"), 4)
    h.t(h.head(28, h.acol("dtBtnText")), bx + bw / 2.0, by + bh / 2.0, 0.5, 0.5, arg="dtBtn", layer=5)
    return h.save("fs_mods_detail")


# ---------------------------------------------------------------------------
# Installed: pending banner, filter, update all, staged changes bar
# ---------------------------------------------------------------------------
IN_BANNER_Y, IN_BANNER_H = CONTENT_Y, 52.0
IN_TOOL_Y, IN_TOOL_H = CONTENT_Y + 72.0, 50.0
IN_FILTER_W = 420.0
IN_UPD_W = 216.0
IN_ROW_Y0, IN_ROW_H, IN_ROW_GAP = CONTENT_Y + 142.0, 76.0, 4.0
IN_ROWS = 7
STAGED_Y, STAGED_H = 988.0, 92.0
STAGED_BTNS = [("discard", "DISCARD", 140.0), ("apply", "REVIEW AND APPLY", 272.0)]


def staged_buttons():
    out = []
    x = X1
    for key, label, w in reversed(STAGED_BTNS):
        x -= w
        out.append((key, label, x, STAGED_Y + (STAGED_H - 56.0) / 2.0, w, 56.0))
        x -= 12.0
    return list(reversed(out))


def update_all_rect():
    return X1 - IN_UPD_W, IN_TOOL_Y, IN_UPD_W, IN_TOOL_H


def build_installed():
    h = ModsHud()
    h.r(X0, IN_BANNER_Y, X1 - X0, IN_BANNER_H, h.acol("bannerBg"), 2)
    h.r(X0, IN_BANNER_Y, 4.0, IN_BANNER_H, h.acol("bannerBar"), 3)
    h.t(h.body(19, h.acol("bannerTextCol")), X0 + 26.0, IN_BANNER_Y + IN_BANNER_H / 2.0, arg="bannerText", layer=4)

    h.r(X0, IN_TOOL_Y, IN_FILTER_W, IN_TOOL_H, h.acol("filterBg"), 2)
    h.frame(X0, IN_TOOL_Y, IN_FILTER_W, IN_TOOL_H, h.acol("filterEdge"), 3)
    h.magnifier(X0 + 16.0, IN_TOOL_Y + 15.0, h.acol("filterIcon"), h.col(srgb('101114')), 4)
    h.t(h.body(19, h.w(0.45)), X0 + 46.0, IN_TOOL_Y + IN_TOOL_H / 2.0, arg="filterHint", layer=4)
    h.t(h.body(18, h.w(0.5)), X0 + IN_FILTER_W + 20.0, IN_TOOL_Y + IN_TOOL_H / 2.0, arg="listCount", layer=4)
    ux, uy, uw, uh = update_all_rect()
    h.r(ux, uy, uw, uh, h.acol("updAllBg"), 2)
    h.frame(ux, uy, uw, uh, h.acol("updAllEdge"), 3)
    h.t(h.head(20, h.acol("updAllTextCol")), ux + uw / 2.0, uy + uh / 2.0, 0.5, 0.5, arg="updAllText", layer=4)

    h.r(0.0, STAGED_Y, CANVAS_W, STAGED_H, h.acol("stagedBg"), 2)
    h.r(0.0, STAGED_Y, CANVAS_W, 1.0, h.acol("stagedRule"), 3)
    h.t(h.head(24, h.acol("stagedTitleCol")), X0, STAGED_Y + 30.0, arg="stagedTitle", layer=4)
    h.t(h.body(17, h.acol("stagedBodyCol")), X0, STAGED_Y + 62.0, arg="stagedBody", layer=4)
    for key, label, x, y, w, hh in staged_buttons():
        h.r(x, y, w, hh, h.acol(key + "Bg"), 3)
        size = 21 if key == "discard" else 24
        h.t(h.head(size, h.acol(key + "TextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)
    return h.save("fs_mods_installed")


# ---------------------------------------------------------------------------
# Installed rows
# ---------------------------------------------------------------------------
ROW_PAD = 20.0
ROW_ORDER_R = X0 + ROW_PAD + 30.0
ROW_TILE_X, ROW_TILE = ROW_ORDER_R + 18.0, 56.0
ROW_NAME_X = ROW_TILE_X + ROW_TILE + 18.0
ROW_BTN = 44.0
ROW_TRASH_X = X1 - ROW_PAD - ROW_BTN
ROW_DOWN_X = ROW_TRASH_X - 18.0 - ROW_BTN
ROW_UP_X = ROW_DOWN_X - 4.0 - ROW_BTN
ROW_SW_W = 200.0
ROW_SW_X = ROW_UP_X - 18.0 - ROW_SW_W
ROW_UPD_R = ROW_SW_X - 18.0


def row_rect(i):
    return X0, IN_ROW_Y0 + i * (IN_ROW_H + IN_ROW_GAP), X1 - X0, IN_ROW_H


def build_rows():
    h = ModsHud()
    for i in range(IN_ROWS):
        x, y, w, hh = row_rect(i)
        cy = y + hh / 2.0
        h.r(x, y, w, hh, h.acol("rowBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("rowEdge%d" % i), 3, t=2.0)
        h.t(h.head(20, h.acol("rowOrderCol%d" % i), key="ro%d" % i), ROW_ORDER_R, cy, 1.0, 0.5, arg="rowOrder%d" % i, layer=4)
        h.r(ROW_TILE_X, y + 10.0, ROW_TILE, ROW_TILE, h.acol("rowTile%d" % i), 3)
        h.t(h.head(24, h.acol("rowInitCol%d" % i), key="ri%d" % i), ROW_TILE_X + ROW_TILE / 2.0, cy, 0.5, 0.5, arg="rowInit%d" % i, layer=4)
        h.t(h.head(25, h.acol("rowNameCol%d" % i), key="rn%d" % i), ROW_NAME_X, y + 28.0, arg="rowName%d" % i, layer=4)
        h.t_at(h.body(17, h.acol("rowVerCol%d" % i), key="rv%d" % i), "rowVerPos%d" % i, arg="rowVer%d" % i, layer=4)
        h.quad_args("rowTag%d" % i, h.acol("rowTagBg%d" % i), 4)
        h.t_at(h.body(14, h.acol("rowTagText%d" % i), True, key="rt%d" % i), "rowTagPos%d" % i, 0.5, 0.5, arg="rowTag%d" % i, layer=5)
        h.t(h.body(17, h.acol("rowDetailCol%d" % i), key="rd%d" % i), ROW_NAME_X, y + 54.0, arg="rowDetail%d" % i, layer=4)
        h.quad_args("rowUpd%d" % i, h.acol("rowUpdBg%d" % i), 4)
        h.t_at(h.head(19, h.c_ink), "rowUpdPos%d" % i, 0.5, 0.5, arg="rowUpd%d" % i, layer=5)
        h.r(ROW_SW_X, cy - 22.0, ROW_SW_W, 44.0, h.acol("rowSwBg%d" % i), 4)
        h.t(h.body(19, h.w(0.45)), ROW_SW_X + 12.0, cy, literal="<", layer=5)
        h.t(h.body(19, h.w(0.45)), ROW_SW_X + ROW_SW_W - 12.0, cy, 1.0, 0.5, literal=">", layer=5)
        h.t(h.body(19, h.acol("rowSwText%d" % i), True, key="rs%d" % i), ROW_SW_X + ROW_SW_W / 2.0, cy, 0.5, 0.5, arg="rowSw%d" % i, layer=5)
        for key, bx in (("Up", ROW_UP_X), ("Down", ROW_DOWN_X), ("Del", ROW_TRASH_X)):
            h.r(bx, cy - 22.0, ROW_BTN, ROW_BTN, h.acol("row%sBg%d" % (key, i)), 4)
        h.chevron(ROW_UP_X + ROW_BTN / 2.0, cy, True, h.acol("rowUpGlyph%d" % i), 5)
        h.chevron(ROW_DOWN_X + ROW_BTN / 2.0, cy, False, h.acol("rowDownGlyph%d" % i), 5)
        h.trash(ROW_TRASH_X + 13.0, cy - 9.0, h.acol("rowDelGlyph%d" % i), 5)
    return h.save("fs_mods_rows")


# ---------------------------------------------------------------------------
# Downloads
# ---------------------------------------------------------------------------
DL_Y, DL_H = CONTENT_Y, 176.0
DL_PAD = 32.0
DL_TILE = 120.0
DL_TILE_X = X0 + DL_PAD + 1.0
DL_INFO_X = DL_TILE_X + DL_TILE + 28.0
DL_CANCEL_W, DL_CANCEL_H = 132.0, 52.0
DL_CANCEL_X = X1 - DL_PAD - DL_CANCEL_W
DL_INFO_R = DL_CANCEL_X - 28.0
DL_NAME_Y = DL_Y + 52.0
DL_BAR_Y = DL_Y + 92.0
DL_STEP_LABEL_Y = DL_BAR_Y + 26.0
DL_STATS_Y = DL_Y + 150.0
DL_STEPS = ["DOWNLOAD", "VERIFY", "UNPACK", "READY"]
DL_STEP_GAP = 6.0
DL_Q_LABEL_Y = CONTENT_Y + 212.0
DL_Q_Y0, DL_Q_H, DL_Q_GAP = CONTENT_Y + 232.0, 52.0, 4.0
DL_QROWS = 6
DL_FAIL_LABEL_Y = DL_Q_Y0 + DL_QROWS * (DL_Q_H + DL_Q_GAP) + 20.0
DL_FAIL_Y, DL_FAIL_H = DL_FAIL_LABEL_Y + 20.0, 72.0
DL_FAIL_BTNS = [("retry", "RETRY", 104.0), ("dismiss", "DISMISS", 120.0)]


def dl_step_rect(i):
    w = (DL_INFO_R - DL_INFO_X - DL_STEP_GAP * (len(DL_STEPS) - 1)) / len(DL_STEPS)
    return DL_INFO_X + i * (w + DL_STEP_GAP), DL_BAR_Y, w, 8.0


def dl_cancel_rect():
    return DL_CANCEL_X, DL_Y + (DL_H - DL_CANCEL_H) / 2.0, DL_CANCEL_W, DL_CANCEL_H


def dl_fail_buttons():
    out = []
    x = X1 - 20.0
    for key, label, w in reversed(DL_FAIL_BTNS):
        x -= w
        out.append((key, label, x, DL_FAIL_Y + (DL_FAIL_H - 44.0) / 2.0, w, 44.0))
        x -= 12.0
    return list(reversed(out))


def build_downloads():
    h = ModsHud()
    h.r(X0, DL_Y, X1 - X0, DL_H, h.acol("actBg"), 2)
    h.frame(X0, DL_Y, X1 - X0, DL_H, h.acol("actEdge"), 3)
    h.r(DL_TILE_X, DL_Y + 28.0, DL_TILE, DL_TILE, h.acol("actTile"), 3)
    h.t(h.head(52, h.acol("actInitCol")), DL_TILE_X + DL_TILE / 2.0, DL_Y + 28.0 + DL_TILE / 2.0, 0.5, 0.5, arg="actInit", layer=4)
    h.t(h.head(34, h.acol("actNameCol")), DL_INFO_X, DL_NAME_Y, arg="actName", layer=4)
    h.t_at(h.body(18, h.w(0.55)), "actPinPos", arg="actPin", layer=4)
    h.t(h.head(34, h.acol("actPctCol")), DL_INFO_R, DL_NAME_Y, 1.0, 0.5, arg="actPct", layer=4)
    for i, label in enumerate(DL_STEPS):
        x, y, w, hh = dl_step_rect(i)
        h.r(x, y, w, hh, h.acol("stepTrack%d" % i), 3)
        h.quad_args("stepFill%d" % i, h.acol("stepFillCol%d" % i), 4)
        h.t(h.body(17, h.acol("stepLabelCol%d" % i), True, key="sl%d" % i), x, DL_STEP_LABEL_Y, literal=label, layer=4)
    h.t(h.body(18, h.c_white), DL_INFO_X, DL_STATS_Y, arg="actBytes", layer=4)
    h.t_at(h.body(18, h.w(0.6)), "actRatePos", arg="actRate", layer=4)
    h.t_at(h.body(18, h.w(0.6)), "actEtaPos", arg="actEta", layer=4)
    cx, cy, cw, ch = dl_cancel_rect()
    h.r(cx, cy, cw, ch, h.acol("cancelBg"), 3)
    h.t(h.head(21, h.acol("cancelTextCol")), cx + cw / 2.0, cy + ch / 2.0, 0.5, 0.5, literal="CANCEL", layer=4)

    h.t(h.body(18, h.w(0.5), True), X0, DL_Q_LABEL_Y, arg="queueLabel", layer=4)
    for i in range(DL_QROWS):
        y = DL_Q_Y0 + i * (DL_Q_H + DL_Q_GAP)
        cy = y + DL_Q_H / 2.0
        h.r(X0, y, X1 - X0, DL_Q_H, h.acol("qBg%d" % i), 2)
        h.r(X0 + 20.0, cy - 6.0, 12.0, 12.0, h.acol("qDot%d" % i), 3)
        h.t(h.head(23, h.c_white), X0 + 50.0, cy, arg="qName%d" % i, layer=4)
        h.t(h.body(17, h.w(0.5)), X0 + 440.0, cy, arg="qPin%d" % i, layer=4)
        h.t(h.body(18, h.acol("qStateCol%d" % i), True, key="qs%d" % i), X1 - 20.0, cy, 1.0, 0.5, arg="qState%d" % i, layer=4)

    h.t(h.body(18, h.acol("failLabelCol"), True), X0, DL_FAIL_LABEL_Y, literal="FAILED", layer=4)
    h.r(X0, DL_FAIL_Y, X1 - X0, DL_FAIL_H, h.acol("failBg"), 2)
    h.r(X0, DL_FAIL_Y, 4.0, DL_FAIL_H, h.acol("failBar"), 3)
    h.t(h.head(23, h.acol("failNameCol")), X0 + 20.0, DL_FAIL_Y + DL_FAIL_H / 2.0, arg="failName", layer=4)
    h.t(h.body(17, h.acol("failMsgCol")), X0 + 380.0, DL_FAIL_Y + DL_FAIL_H / 2.0, arg="failMsg", layer=4)
    for key, label, x, y, w, hh in dl_fail_buttons():
        h.r(x, y, w, hh, h.acol(key + "Bg"), 3)
        h.t(h.head(19, h.acol(key + "TextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, literal=label, layer=4)
    return h.save("fs_mods_downloads")


# ---------------------------------------------------------------------------
# mods.res: RUI panels plus invisible hit buttons over what they draw.
# Pin offsets are negated: a positive inset from TOP_LEFT is -x, -y.
# ---------------------------------------------------------------------------
def _px(v):
    return int(round(v))


def res_backdrop():
    # the lobby scene stays loaded behind the tab; blur it and cover it like the retail menus
    return ("\tBackdropBlur\n\t{\n\t\tControlName\tRuiPanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
            "\t\tzpos\t0\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tscaleImage\t1\n\t\tcursorPriority\t-1\n"
            "\t\trui\t\"ui/screen_blur.rpak\"\n\t\tdrawColor\t\"255 255 255 255\"\n\t}\n\n"
            "\tBackdropCover\n\t{\n\t\tControlName\tImagePanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
            "\t\tzpos\t1\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tscaleImage\t1\n\t\timage\t\"vgui/HUD/white\"\n"
            "\t\tdrawColor\t\"%s\"\n\t}\n\n").replace("%s", "%d %d %d %d" % BACKDROP)


def res_frame():
    # the panel is pinned under the lobby tab strip; Frame puts screen (0, 0) back at the top
    return ("\tFrame\n\t{\n\t\tControlName\tLabel\n\t\txpos\tc-960\n\t\typos\t%d\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tlabelText\t\"\"\n\t\tvisible\t1\n\t\tzpos\t0\n\t}\n\n" % -_px(PANEL_TOP))


def res_rui(name, rui, z, visible=True):
    return ("\t%s\n\t{\n\t\tControlName\tRuiPanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tzpos\t%d\n\t\tvisible\t%d\n\t\tenabled\t1\n\t\tcursorPriority\t-1\n\t\trui\t\"%s\"\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, z, 1 if visible else 0, rui))


def res_button(name, x, y, w, hh, z=50, visible=False):
    return ("\t%s\n\t{\n\t\tControlName\tRuiButton\n\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tzpos\t%d\n\t\tvisible\t%d\n\t\tenabled\t1\n\t\trui\t\"ui/invisible.rpak\"\n"
            "\t\tsound_focus\t\"UI_Menu_Focus_Small\"\n\t\tsound_accept\t\"UI_Menu_Accept\"\n"
            "\t\tcursorVelocityModifier\t\"0.7\"\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, -_px(x), -_px(y), _px(w), _px(hh), z, 1 if visible else 0))


def res_entry(name, x, y, w, hh, maxchars, title, desc, font_h, z=70):
    return ("\t%s\n\t{\n\t\tControlName\tTextEntry\n\t\tzpos\t%d\n"
            "\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tallowRightClickMenu\t0\n\t\tallowSpecialCharacters\t0\n\t\tunicode\t1\n"
            "\t\tvisible\t0\n\t\tenabled\t1\n\t\ttextHidden\t0\n\t\teditable\t1\n\t\tmaxchars\t%d\n"
            "\t\ttextAlignment\t\"west\"\n\t\truiFont\tDefaultRegularFont\n\t\truiFontHeight\t%d\n"
            "\t\truiMinFontHeight\t14\n\t\tbgcolor_override\t\"0 0 0 0\"\n\t\tpaintbackground\t0\n"
            "\t\tfgcolor_override\t\"255 255 255 255\"\n\t\tkeyboardTitle\t\"%s\"\n"
            "\t\tkeyboardDescription\t\"%s\"\n\t\tcursorPriority\t20\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, z, -_px(x), -_px(y), _px(w), _px(hh), maxchars, font_h, title, desc))


def build_res(path):
    out = ["resource/ui/menus/panels/mods.res\n{\n"]
    out.append("\tDarkenBackground\n\t{\n\t\tControlName\tLabel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
               "\t\tlabelText\t\"\"\n\t\tbgcolor_override\t\"0 0 0 0\"\n\t\tvisible\t1\n\t\tpaintbackground\t1\n\t}\n\n")
    out.append(res_backdrop())
    out.append(res_frame())
    out.append(res_rui("ShellRui", "ui/fs_mods_shell.rpak", 5))
    out.append(res_rui("BrowseRui", "ui/fs_mods_browse.rpak", 3, visible=False))
    out.append(res_rui("DetailRui", "ui/fs_mods_detail.rpak", 3, visible=False))
    out.append(res_rui("InstalledRui", "ui/fs_mods_installed.rpak", 3, visible=False))
    out.append(res_rui("RowsRui", "ui/fs_mods_rows.rpak", 4, visible=False))
    out.append(res_rui("DownloadsRui", "ui/fs_mods_downloads.rpak", 3, visible=False))

    for i, (label, x, y, w, hh) in enumerate(view_tabs()):
        out.append(res_button("BtnView%d" % i, x, y, w, hh, visible=True))
    for slot in range(len(STATE_YS)):
        out.append(res_button("BtnState%d" % slot, *state_button(slot), z=60))

    out.append(res_entry("SearchEntry", SEARCH_X + 46.0, TOOL_Y, SEARCH_W - 54.0, TOOL_H, 48, "Search mods", "Mod or author name", 27))
    for i, (label, x, y, w, hh) in enumerate(chip_rects()):
        out.append(res_button("BtnChip%d" % i, x, y, w, hh))
    out.append(res_button("BtnSort", SORT_X, TOOL_Y, SORT_W, TOOL_H))
    for i in range(CARDS):
        out.append(res_button("BtnCard%d" % i, *card_rect(i)))
    out.append(res_button("BtnPrev", PAGE_PREV_X, PAGER_Y, PAGE_BTN, PAGE_BTN))
    out.append(res_button("BtnNext", PAGE_NEXT_X, PAGER_Y, PAGE_BTN, PAGE_BTN))
    out.append(res_button("BtnDetail", *detail_button()))

    out.append(res_entry("FilterEntry", X0 + 42.0, IN_TOOL_Y, IN_FILTER_W - 50.0, IN_TOOL_H, 48, "Filter installed", "Mod name", 25))
    out.append(res_button("BtnUpdateAll", *update_all_rect()))
    for i in range(IN_ROWS):
        x, y, w, hh = row_rect(i)
        cy = y + hh / 2.0
        out.append(res_button("BtnRowUpd%d" % i, ROW_SW_X - 18.0 - 200.0, cy - 22.0, 200.0, 44.0, z=55))
        out.append(res_button("BtnRowSw%d" % i, ROW_SW_X, cy - 22.0, ROW_SW_W, 44.0, z=55))
        out.append(res_button("BtnRowUp%d" % i, ROW_UP_X, cy - 22.0, ROW_BTN, ROW_BTN, z=55))
        out.append(res_button("BtnRowDown%d" % i, ROW_DOWN_X, cy - 22.0, ROW_BTN, ROW_BTN, z=55))
        out.append(res_button("BtnRowDel%d" % i, ROW_TRASH_X, cy - 22.0, ROW_BTN, ROW_BTN, z=55))
    for key, label, x, y, w, hh in staged_buttons():
        out.append(res_button("BtnStaged_" + key, x, y, w, hh))

    out.append(res_button("BtnCancel", *dl_cancel_rect()))
    for key, label, x, y, w, hh in dl_fail_buttons():
        out.append(res_button("BtnFail_" + key, x, y, w, hh))
    out.append("}\n")
    text = "".join(out)
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("res -> %s" % path)


# ---------------------------------------------------------------------------
# Layout constants the script mirrors
# ---------------------------------------------------------------------------
def layout_consts():
    c = {
        "SPIN_DOTS": SPIN_DOTS, "SPIN_X": SPIN_X, "SPIN_Y": SPIN_Y,
        "X0": X0, "X1": X1, "SUB_X": SUB_X, "SUB_Y": SUB_Y, "HINT_Y": HINT_Y, "HINTS": HINTS,
        "STATE_X": STATE_X, "STATE_W": STATE_W, "STATE_H": STATE_H, "STATE_PAD": STATE_PAD, "STATE_BTN_H": STATE_BTN_H,
        "STATE_Y0": STATE_YS[0], "STATE_Y1": STATE_YS[1],
        "TOAST_Y": TOAST_Y, "TOAST_H": TOAST_H,
        "CARDS": CARDS, "CARD_W": CARD_W, "TILE_H": TILE_H,
        "DT_IX": DT_IX, "DT_IW": DT_IW, "DT_CHIP_Y": DT_CHIP_Y, "DT_CHIP_H": DT_CHIP_H, "DT_CHIPS": DT_CHIPS, "DT_DEPS": DT_DEPS,
        "IN_ROWS": IN_ROWS, "ROW_NAME_X": ROW_NAME_X, "ROW_UPD_R": ROW_UPD_R, "IN_ROW_H": IN_ROW_H,
        "DL_INFO_X": DL_INFO_X, "DL_NAME_Y": DL_NAME_Y, "DL_STATS_Y": DL_STATS_Y, "DL_QROWS": DL_QROWS,
        "ADV_BODY": ADV_BODY, "ADV_BOLD": ADV_BOLD, "ADV_HEAD": ADV_HEAD,
    }
    c["STEP_Y"] = DL_BAR_Y
    return c


def export_layout(path):
    lines = ["// Generated by SERE tools/gen_fs_mods.py; edit the generator, not this file.", ""]
    consts = layout_consts()
    for k in sorted(consts):
        v = consts[k]
        if isinstance(v, int):
            lines.append("global const int MODSL_%s = %d" % (k, v))
        else:
            lines.append("global const float MODSL_%s = %s" % (k, repr(float(round(v, 4)))))
    lines.append("")
    tables = {
        "CardX": [card_rect(i)[0] for i in range(CARDS)],
        "CardY": [card_rect(i)[1] for i in range(CARDS)],
        "RowY": [row_rect(i)[1] for i in range(IN_ROWS)],
        "StepX": [dl_step_rect(i)[0] for i in range(len(DL_STEPS))],
        "StepW": [dl_step_rect(i)[2] for i in range(len(DL_STEPS))],
    }
    for name in sorted(tables):
        lines.append("global function ModsL_%s" % name)
    for name in sorted(tables):
        vals = ", ".join(repr(float(round(v, 4))) for v in tables[name])
        lines += ["", "float function ModsL_%s( int i )" % name, "{",
                  "\tarray<float> v = [ %s ]" % vals, "\treturn v[ i ]", "}"]
    text = "\n".join(lines) + "\n"
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("layout -> %s" % path)


NAMES = ["fs_mods_shell", "fs_mods_browse", "fs_mods_detail", "fs_mods_installed", "fs_mods_rows", "fs_mods_downloads"]


def defaults(name):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


def build_all():
    for fn in (build_shell, build_browse, build_detail, build_installed, build_rows, build_downloads):
        fn()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", default=None)
    ap.add_argument("--layout", default=None)
    a = ap.parse_args()
    build_all()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "examples", "fs_mods_shell")
    build_res(a.res or os.path.join(out_dir, "mods.res"))
    export_layout(a.layout or os.path.join(out_dir, "sh_mods_layout.gnut"))
