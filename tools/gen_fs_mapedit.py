"""Map editor model browser for the S21 bridge.

Four 1920x1080 RUIs share one layout so the menu .res can place its hit
buttons exactly over what the RUIs draw:

  fs_me_browser  header, hotkey rail, live preview (PIP camera widget),
                 preview readouts and toolbar, fullscreen bar, toast
  fs_me_cats     Build/Extra tabs and category rows
  fs_me_models   search, collision filter, model rows
  fs_me_info     selected model card and preview settings

Everything that moves between browse and fullscreen is a quad or position
arg, so one RUI serves both modes. The camera widget draws PIP monitor
`pipSlot`; -1 (or any value >= 10) culls it. Key caps are text widgets fed
engine key tokens (%W%, %ESCAPE%), which the text renderer swaps for the
stock key art.

  py -3 gen_fs_mapedit.py [--menu <out .menu path>]
"""

import argparse
import json
import os

from gen_fs_mrec import Graph, Hud, srgb, WHITE, OFF, CANVAS_W, CANVAS_H

FONT_CAPS = "ArameMono"
FONT_BODY = "TitanfallBold"
# Engine faces render smaller than the design canvas's web fonts at the same size.
FONT_SCALE = 1.5
FONT_SCALE_CAP = 30

TEXT = srgb('e9edf2')
SUB = srgb('d4dbe3')
DIM = srgb('9aa6b4')
MUTED = srgb('7f8a98')
DARK = srgb('0b0e12')
ACCENT = srgb('f2703a')
CYAN = srgb('58c7da')
PANEL = srgb('101318')
ROW = srgb('141820')
INPUT = srgb('0d1015')
CHIP = srgb('1d232b')
EDGE = srgb('222831')
BORDER = srgb('2c333d')

# ---------------------------------------------------------------------------
# Layout (authored pixels). The .nut mirrors the numbers it needs as consts.
# ---------------------------------------------------------------------------
TOP, BOTTOM = 116.0, 1040.0

RAIL_X, RAIL_W = 40.0, 236.0
RAIL_ROWS = 18
RAIL_ROW_Y0, RAIL_ROW_H = 176.0, 46.0

CAT_X, CAT_W = 296.0, 256.0
CAT_TAB_Y, CAT_TAB_H = 134.0, 44.0
CAT_ROWS = 18
CAT_ROW_Y0, CAT_ROW_H, CAT_ROW_STEP = 190.0, 40.0, 44.0

MOD_X, MOD_W = 572.0, 430.0
MOD_SEARCH_Y, MOD_SEARCH_H = 156.0, 44.0
MOD_FILTER_Y, MOD_FILTER_H = 208.0, 30.0
MOD_TITLE_Y = 256.0
MOD_ROWS = 13
MOD_ROW_Y0, MOD_ROW_H, MOD_ROW_STEP = 272.0, 54.0, 58.0
FILTERS = [("all", "ALL", 64.0), ("solid", "SOLID", 84.0), ("ghost", "NO COLLISION", 136.0)]

PREV_X, PREV_Y, PREV_W, PREV_H = 1022.0, TOP, 858.0, 658.0
FULL_X, FULL_Y, FULL_W, FULL_H = 296.0, TOP, 1584.0, BOTTOM - TOP

INFO_X, INFO_Y = PREV_X, PREV_Y + PREV_H + 16.0
INFO_W, INFO_H = PREV_W, BOTTOM - INFO_Y
INFO_SPLIT = INFO_X + 440.0
SET_ROWS = 4
SET_ROW_H = 44.0

# Toolbar: (key, label, width); None marks a divider.
TOOLBAR = [("rotl", "<", 44.0), ("rotr", ">", 44.0), None,
           ("zoomout", "-", 44.0), ("slider", "", 110.0), ("zoomin", "+", 44.0), None,
           ("spin", "SPIN", 70.0), ("fit", "FIT", 56.0), ("bounds", "BOUNDS", 84.0),
           ("light", "LIGHT", 68.0), ("reset", "RESET", 70.0), None,
           ("full", "FULL", 60.0)]
TOOL_H, TOOL_GAP, TOOL_DIV, TOOL_PAD = 44.0, 6.0, 13.0, 6.0


def toolbar_width():
    w = TOOL_PAD * 2.0
    prev_item = False
    for it in TOOLBAR:
        if it is None:
            w += TOOL_DIV
            prev_item = False
            continue
        if prev_item:
            w += TOOL_GAP
        w += it[2]
        prev_item = True
    return w


def toolbar_origin(mode):
    """Top-left of the toolbar backing: bottom centre of the preview rect."""
    if mode == "full":
        return (FULL_X + FULL_W / 2.0 - toolbar_width() / 2.0, BOTTOM - 26.0 - (TOOL_H + TOOL_PAD * 2.0) - 64.0)
    return (PREV_X + PREV_W / 2.0 - toolbar_width() / 2.0, PREV_Y + PREV_H - 26.0 - (TOOL_H + TOOL_PAD * 2.0))


def toolbar_layout(mode):
    """[(key, x, y, w, h)] for every toolbar item and [(x, y)] for each divider."""
    x, y = toolbar_origin(mode)
    x += TOOL_PAD
    y += TOOL_PAD
    items, divs = [], []
    prev_item = False
    for it in TOOLBAR:
        if it is None:
            divs.append((x + TOOL_DIV / 2.0 - 0.5, y + 8.0))
            x += TOOL_DIV
            prev_item = False
            continue
        if prev_item:
            x += TOOL_GAP
        items.append((it[0], x, y, it[2], TOOL_H))
        x += it[2]
        prev_item = True
    return items, divs


def filter_layout():
    x = MOD_X + 16.0
    out = []
    for key, label, w in FILTERS:
        out.append((key, label, x, MOD_FILTER_Y, w, MOD_FILTER_H))
        x += w + 6.0
    return out


# Map packs popup: a card over the browser, one row per other map.
PK_W, PK_ROWS, PK_ROW_H, PK_ROW_STEP = 620.0, 15, 38.0, 42.0
PK_HEAD, PK_FOOT = 104.0, 84.0
PK_H = PK_HEAD + PK_ROWS * PK_ROW_STEP + PK_FOOT
PK_X, PK_Y = 960.0 - PK_W / 2.0, 540.0 - PK_H / 2.0


def packs_rows():
    """x, y, w, h of each popup row."""
    return [(PK_X + 24.0, PK_Y + PK_HEAD + i * PK_ROW_STEP, PK_W - 48.0, PK_ROW_H) for i in range(PK_ROWS)]


def packs_close():
    return PK_X + PK_W / 2.0 - 90.0, PK_Y + PK_H - 20.0 - 48.0, 180.0, 48.0


def packs_button():
    """x, y, w, h of the rail's map packs button."""
    return RAIL_X + 18.0, BOTTOM - 18.0 - 48.0, RAIL_W - 36.0, 48.0


def info_buttons():
    y = INFO_Y + INFO_H - 20.0 - 52.0
    x = INFO_X + 22.0
    out = []
    for key, w, label in (("place", 140.0, "PLACE"), ("fav", 120.0, "FAVORITE"), ("full", 130.0, "FULLSCREEN")):
        out.append((key, x, y, w, 52.0, label))
        x += w + 10.0
    return out


def setting_rows():
    y0 = INFO_Y + 50.0
    x = INFO_SPLIT + 24.0
    return [(x, y0 + i * SET_ROW_H, INFO_X + INFO_W - 22.0 - x, SET_ROW_H) for i in range(SET_ROWS)]


def fs_buttons():
    """Fullscreen-only buttons: exit (header), prev, next, place (bottom right of the preview)."""
    y = BOTTOM - 26.0 - 52.0
    right = FULL_X + FULL_W - 36.0
    place = ("fsplace", right - 150.0, y, 150.0, 52.0)
    nxt = ("fsnext", place[1] - 8.0 - 52.0, y, 52.0, 52.0)
    prv = ("fsprev", nxt[1] - 8.0 - 52.0, y, 52.0, 52.0)
    ext = ("fsexit", 1880.0 - 200.0, 44.0, 200.0, 44.0)
    return [ext, prv, nxt, place]


class MeHud(Hud):
    def __init__(self):
        super().__init__()
        g = self.g
        self.c_panel = g.color(PANEL, 0.9)
        self.c_edge = g.color(EDGE)
        self.c_accent = g.color(ACCENT)
        self.c_cyan = g.color(CYAN)
        self.c_text = g.color(TEXT)
        self.c_sub = g.color(SUB)
        self.c_dim = g.color(DIM)
        self.c_muted = g.color(MUTED)
        self.c_dark = g.color(DARK)

    def style(self, key, font, size, col):
        return super().style(key, font, max(size, min(round(size * FONT_SCALE), FONT_SCALE_CAP)), col)

    def outline(self, x, y, w, h, col, layer):
        self.rect(x, y, w, 1.0, col, layer)
        self.rect(x, y + h - 1.0, w, 1.0, col, layer)
        self.rect(x, y, 1.0, h, col, layer)
        self.rect(x + w - 1.0, y, 1.0, h, col, layer)

    def card(self, x, y, w, h, layer=0):
        self.rect(x, y, w, h, self.c_blur, layer, art=self.blur)
        self.rect(x, y, w, h, self.c_panel, layer + 1)
        self.outline(x, y, w, h, self.c_edge, layer + 2)

    def quad_arg(self, prefix, col, layer, art=None):
        g = self.g
        tl, tr, bl = (g.arg_v2(prefix + s) for s in ("TL", "TR", "BL"))
        return self.quad(tl, tr, bl, col, layer, art)

    def arg_int(self, name, default=-1):
        self.g.args[name] = default
        return self.g.node("Integer Arg", "Argument", ArgName=name)

    def camera(self, slot_arg, prefix, layer):
        g = self.g
        tl, tr, bl = (g.arg_v2(prefix + s) for s in ("TL", "TR", "BL"))
        tr_id = self.tripin(tl, tr, bl)
        # The camera widget hands opts to the draw as its quad flags; 0x1F00 is what
        # the engine's own image quads use, and 0 draws nothing.
        cam = g.node("Render Camera", "Image Render", Layer=layer, Opts=0x1F00)
        g.link(self.arg_int(slot_arg), "Value", cam, "Slot")
        g.link(tr_id, "Out", cam, "Transform")
        # uv crop: the monitor renders at the view aspect, the widget may not
        g.link(g.arg_v2("camUvMin", (0.0, 0.0)), "Value", cam, "Texture Mins")
        g.link(g.arg_v2("camUvMax", (1.0, 1.0)), "Value", cam, "Texture Maxs")
        g.widgets += 1
        return cam


# --------------------------------------------------------------------------
# fs_me_browser
# --------------------------------------------------------------------------
def build_browser():
    h = MeHud()
    g = h.g

    # preview frame: backing, camera over it, edge on top
    h.quad_arg("pvBg", g.color(srgb('0c1014')), 0)
    h.quad_arg("pvFloor", g.color(srgb('0f1419')), 1)
    h.camera("pipSlot", "cam", 2)
    for side in ("pvEdgeT", "pvEdgeB", "pvEdgeL", "pvEdgeR"):
        h.quad_arg(side, h.c_edge, 3)
    for i in range(8):
        h.quad_arg("br%d" % i, h.c_cyan, 4)

    st_msg = h.style("msg", FONT_CAPS, 18, h.c_dim)
    h.text(st_msg, g.arg_v2("msgPos"), anchor=h.anchor_c, arg="msgText", layer=6)

    h.quad_arg("fitChip", g.arg_color("fitChipColor", CYAN, 1.0), 5)
    st_chip = h.style("chip", FONT_CAPS, 13, h.c_dark)
    h.text(st_chip, g.arg_v2("fitTextPos"), anchor=h.anchor_c, arg="fitText", layer=6)
    st_read = h.style("read", FONT_CAPS, 14, h.c_dim)
    h.text(st_read, g.arg_v2("scalePos"), anchor=g.v2(0.0, 0.5), arg="scaleText", layer=6)
    st_dims = h.style("dims", FONT_CAPS, 16, h.c_sub)
    for k in ("dimW", "dimD", "dimH"):
        h.text(st_dims, g.arg_v2(k + "Pos"), anchor=g.v2(0.0, 0.5), arg=k, layer=6)
    st_ang = h.style("ang", FONT_CAPS, 16, h.c_dim)
    for k in ("yaw", "pitch", "zoom"):
        h.text(st_ang, g.arg_v2(k + "Pos"), anchor=g.v2(1.0, 0.5), arg=k + "Text", layer=6)

    # toolbar
    h.quad_arg("tbEdge", g.color(BORDER), 4)
    h.quad_arg("tbBg", g.color(srgb('0c0f13'), 0.96), 5)
    for i in range(3):
        h.quad_arg("tbDiv%d" % i, g.color(BORDER), 6)
    for it in TOOLBAR:
        if it is None:
            continue
        k, label, _ = it
        if k == "slider":
            h.quad_arg("slTrack", g.color(WHITE, 0.16), 6)
            h.quad_arg("slFill", h.c_accent, 7)
            h.quad_arg("slKnob", h.c_text, 8)
            continue
        h.quad_arg("tbLine_" + k, g.arg_color("tbLine_" + k, BORDER, 1.0), 6)
        h.quad_arg("tb_" + k, g.arg_color("tbFill_" + k, srgb('161a20'), 1.0), 7)
        size = 22 if k in ("rotl", "rotr", "zoomout", "zoomin") else 14
        st = h.style("tb_" + k, FONT_CAPS, size, g.arg_color("tbText_" + k, SUB, 1.0))
        if k == "full":
            h.text(st, g.arg_v2("tbPos_" + k), anchor=h.anchor_c, arg="fullLabel", layer=8)
        else:
            h.text(st, g.arg_v2("tbPos_" + k), anchor=h.anchor_c, literal=label, layer=8)

    # fullscreen bottom bar: name, path, prev/next/place buttons
    c_fs = g.arg_color("fsColor", TEXT, 0.0)
    c_fs_sub = g.arg_color("fsSubColor", DIM, 0.0)
    st_fs_name = h.style("fsname", FONT_BODY, 34, c_fs)
    st_fs_path = h.style("fspath", FONT_BODY, 15, c_fs_sub)
    h.text(st_fs_name, g.px(FULL_X + 36.0, BOTTOM - 54.0), anchor=g.v2(0.0, 1.0), arg="fsName", layer=6)
    h.text(st_fs_path, g.px(FULL_X + 36.0, BOTTOM - 30.0), anchor=g.v2(0.0, 1.0), arg="fsPath", layer=6)
    c_fs_btn = g.arg_color("fsBtnColor", srgb('161a20'), 0.0)
    c_fs_line = g.arg_color("fsLineColor", BORDER, 0.0)
    c_fs_place = g.arg_color("fsPlaceColor", ACCENT, 0.0)
    st_fs_btn = h.style("fsbtn", FONT_CAPS, 22, c_fs)
    st_fs_place = h.style("fsplace", FONT_CAPS, 20, g.arg_color("fsPlaceText", DARK, 0.0))
    for key, x, y, w, hh in fs_buttons()[1:]:
        if key == "fsplace":
            h.rect(x, y, w, hh, c_fs_place, 6)
            h.text(st_fs_place, g.px(x + w / 2.0, y + hh / 2.0), anchor=h.anchor_c, literal="PLACE", layer=7)
        else:
            h.rect(x, y, w, hh, c_fs_btn, 6)
            h.outline(x, y, w, hh, c_fs_line, 7)
            h.text(st_fs_btn, g.px(x + w / 2.0, y + hh / 2.0), anchor=h.anchor_c, literal="<" if key == "fsprev" else ">", layer=7)

    # header
    st_title = h.style("title", FONT_BODY, 40, h.c_text)
    st_kicker = h.style("kicker", FONT_CAPS, 18, h.c_accent)
    st_info = h.style("hinfo", FONT_CAPS, 16, h.c_dim)
    h.text(st_title, g.px(40.0, 66.0), anchor=g.v2(0.0, 0.5), literal="R5F MODEL BROWSER", layer=8)
    h.text(st_kicker, g.px(400.0, 70.0), anchor=g.v2(0.0, 0.5), literal="MAP EDITOR", layer=8)
    st_credit = h.style("credit", FONT_BODY, 13, h.c_muted)
    h.text(st_credit, g.px(960.0, (BOTTOM + 1080.0) / 2.0), anchor=h.anchor_c, literal="Made by @CafeFPS", layer=8)
    h.text(st_info, g.arg_v2("headerInfoPos"), anchor=g.v2(1.0, 0.5), arg="headerInfo", layer=8)
    ex = fs_buttons()[0]
    c_ex = g.arg_color("exitColor", srgb('161a20'), 0.0)
    h.rect(ex[1], ex[2], ex[3], ex[4], c_ex, 8)
    h.outline(ex[1], ex[2], ex[3], ex[4], g.arg_color("exitLine", BORDER, 0.0), 9)
    st_ex = h.style("exit", FONT_BODY, 16, g.arg_color("exitText", SUB, 0.0))
    h.text(st_ex, g.px(ex[1] + ex[3] / 2.0, ex[2] + ex[4] / 2.0), anchor=h.anchor_c, literal="Exit fullscreen", layer=9)

    # hotkey rail
    h.card(RAIL_X, TOP, RAIL_W, BOTTOM - TOP, layer=10)
    st_rail = h.style("rail", FONT_CAPS, 20, h.c_text)
    h.text(st_rail, g.px(RAIL_X + 18.0, TOP + 32.0), anchor=g.v2(0.0, 0.5), literal="HOTKEYS", layer=13)
    # loading another map's props: a button under the hotkey rows
    bx, by, bw, bh = packs_button()
    h.rect(bx, by, bw, bh, h.c_accent, 13)
    st_packs = h.style("packs", FONT_CAPS, 16, h.c_dark)
    h.text(st_packs, g.px(bx + bw / 2.0, by + bh / 2.0), anchor=h.anchor_c, literal="MAP PACKS", layer=14)
    st_key = h.style("hkkey", FONT_CAPS, 15, h.c_text)
    st_lbl = h.style("hklbl", FONT_BODY, 16, h.c_sub)
    st_head = h.style("hkhead", FONT_CAPS, 13, h.c_muted)
    for i in range(RAIL_ROWS):
        y = RAIL_ROW_Y0 + i * RAIL_ROW_H
        cy = y + RAIL_ROW_H / 2.0
        h.text(st_key, g.px(RAIL_X + 18.0, cy), anchor=g.v2(0.0, 0.5), arg="hkKey%d" % i, layer=14)
        h.text(st_lbl, g.px(RAIL_X + 124.0, cy), anchor=g.v2(0.0, 0.5), arg="hkText%d" % i, layer=14)
        h.text(st_head, g.px(RAIL_X + 18.0, y + RAIL_ROW_H - 14.0), anchor=g.v2(0.0, 0.5), arg="hkHead%d" % i, layer=14)
        h.rect(RAIL_X + 18.0, y + RAIL_ROW_H - 4.0, RAIL_W - 36.0, 1.0, g.arg_color("hkLine%d" % i, EDGE, 0.0), 14)

    # toast
    h.quad_arg("toastBg", g.arg_color("toastColor", ACCENT, 0.0), 15)
    st_toast = h.style("toast", FONT_CAPS, 18, g.arg_color("toastTextColor", DARK, 0.0))
    h.text(st_toast, g.px(960.0, 104.0), anchor=h.anchor_c, arg="toastText", layer=16)
    return h.save("fs_me_browser")


# --------------------------------------------------------------------------
# fs_me_lists
# --------------------------------------------------------------------------
def build_cats():
    h = MeHud()
    g = h.g

    h.card(CAT_X, TOP, CAT_W, BOTTOM - TOP)
    tab_w = (CAT_W - 28.0 - 6.0) / 2.0
    for i, label in enumerate(("BUILD", "EXTRA")):
        x = CAT_X + 14.0 + i * (tab_w + 6.0)
        h.rect(x, CAT_TAB_Y, tab_w, CAT_TAB_H, g.arg_color("tabBg%d" % i, TEXT, 0.0), 3)
        h.outline(x, CAT_TAB_Y, tab_w, CAT_TAB_H, g.arg_color("tabLine%d" % i, BORDER, 1.0), 4)
        st = h.style("tab%d" % i, FONT_CAPS, 18, g.arg_color("tabText%d" % i, DIM, 1.0))
        h.text(st, g.px(x + tab_w / 2.0, CAT_TAB_Y + CAT_TAB_H / 2.0), anchor=h.anchor_c, literal=label, layer=5)

    for i in range(CAT_ROWS):
        y = CAT_ROW_Y0 + i * CAT_ROW_STEP
        h.rect(CAT_X + 14.0, y, CAT_W - 28.0, CAT_ROW_H, g.arg_color("catBg%d" % i, ROW, 0.0), 3)
        st = h.style("cat%d" % i, FONT_BODY, 16, g.arg_color("catTextColor%d" % i, SUB, 1.0))
        stc = h.style("cnt%d" % i, FONT_CAPS, 14, g.arg_color("catCountColor%d" % i, MUTED, 1.0))
        h.text(st, g.px(CAT_X + 26.0, y + CAT_ROW_H / 2.0), anchor=g.v2(0.0, 0.5), arg="catText%d" % i, layer=5)
        h.text(stc, g.px(CAT_X + CAT_W - 26.0, y + CAT_ROW_H / 2.0), anchor=g.v2(1.0, 0.5), arg="catCount%d" % i, layer=5)

    return h.save("fs_me_cats")


def build_models():
    h = MeHud()
    g = h.g
    h.card(MOD_X, TOP, MOD_W, BOTTOM - TOP)
    st_lab = h.style("lab", FONT_CAPS, 13, h.c_muted)
    h.text(st_lab, g.px(MOD_X + 14.0, TOP + 26.0), anchor=g.v2(0.0, 0.5), literal="SEARCH ALL CATEGORIES", layer=4)
    h.rect(MOD_X + 14.0, MOD_SEARCH_Y, MOD_W - 28.0, MOD_SEARCH_H, g.color(INPUT), 3)
    h.outline(MOD_X + 14.0, MOD_SEARCH_Y, MOD_W - 28.0, MOD_SEARCH_H, g.arg_color("searchLine", BORDER, 1.0), 4)
    st_hint = h.style("shint", FONT_BODY, 17, g.arg_color("searchHintColor", MUTED, 1.0))
    h.text(st_hint, g.px(MOD_X + 28.0, MOD_SEARCH_Y + MOD_SEARCH_H / 2.0), anchor=g.v2(0.0, 0.5), arg="searchHint", layer=4)

    for key, label, x, y, w, hh in filter_layout():
        h.rect(x, y, w, hh, g.arg_color("fBg_" + key, TEXT, 0.0), 3)
        h.outline(x, y, w, hh, g.arg_color("fLine_" + key, BORDER, 1.0), 4)
        st = h.style("f_" + key, FONT_CAPS, 13, g.arg_color("fText_" + key, DIM, 1.0))
        h.text(st, g.px(x + w / 2.0, y + hh / 2.0), anchor=h.anchor_c, literal=label, layer=5)

    st_lt = h.style("ltitle", FONT_BODY, 15, h.c_dim)
    h.text(st_lt, g.px(MOD_X + 14.0, MOD_TITLE_Y), anchor=g.v2(0.0, 0.5), arg="listTitle", layer=4)
    h.text(st_lt, g.px(MOD_X + MOD_W - 14.0, MOD_TITLE_Y), anchor=g.v2(1.0, 0.5), arg="listCount", layer=4)

    st_name = h.style("mname", FONT_BODY, 16, h.c_text)
    st_dim = h.style("mdim", FONT_BODY, 13, g.color(srgb('8d98a6')))
    st_cls = h.style("mcls", FONT_CAPS, 14, h.c_sub)
    st_fav = h.style("mfav", FONT_CAPS, 18, h.c_accent)
    c_cls_line = g.color(srgb('3a4450'))
    for i in range(MOD_ROWS):
        y = MOD_ROW_Y0 + i * MOD_ROW_STEP
        x0 = MOD_X + 14.0
        c_row = g.arg_color("rowBg%d" % i, ROW, 0.0)
        h.rect(x0, y, MOD_W - 28.0, MOD_ROW_H, c_row, 3)
        # glyph and size chip: an outer quad in the line colour, an inner quad in the row colour
        h.quad_arg("glyphOut%d" % i, g.arg_color("glyphColor%d" % i, CYAN, 0.0), 4)
        h.quad_arg("glyphIn%d" % i, c_row, 5)
        h.text(st_name, g.px(x0 + 58.0, y + 18.0), anchor=g.v2(0.0, 0.5), arg="rowName%d" % i, layer=5)
        h.text(st_dim, g.px(x0 + 58.0, y + 38.0), anchor=g.v2(0.0, 0.5), arg="rowDims%d" % i, layer=5)
        h.quad_arg("clsOut%d" % i, c_cls_line, 4)
        h.quad_arg("clsIn%d" % i, c_row, 5)
        h.text(st_cls, g.arg_v2("clsPos%d" % i), anchor=h.anchor_c, arg="rowClass%d" % i, layer=6)
        h.text(st_fav, g.px(MOD_X + MOD_W - 32.0, y + MOD_ROW_H / 2.0 + 2.0), anchor=h.anchor_c, arg="rowFav%d" % i, layer=6)
    # one accent outline, moved onto the selected row
    for side in ("T", "B", "L", "R"):
        h.quad_arg("selLine" + side, h.c_accent, 6)
    return h.save("fs_me_models")


# --------------------------------------------------------------------------
# fs_me_info
# --------------------------------------------------------------------------
def build_info():
    h = MeHud()
    g = h.g
    h.card(INFO_X, INFO_Y, INFO_W, INFO_H)
    h.rect(INFO_SPLIT, INFO_Y + 20.0, 1.0, INFO_H - 40.0, h.c_edge, 3)

    st_name = h.style("name", FONT_BODY, 32, h.c_text)
    st_path = h.style("path", FONT_BODY, 14, g.color(srgb('8d98a6')))
    h.text(st_name, g.px(INFO_X + 22.0, INFO_Y + 40.0), anchor=g.v2(0.0, 0.5), arg="selName", layer=4)
    h.text(st_path, g.px(INFO_X + 22.0, INFO_Y + 72.0), anchor=g.v2(0.0, 0.5), arg="selPath", layer=4)

    c_chip = g.color(CHIP)
    st_chip = h.style("chip", FONT_BODY, 14, h.c_text)
    for i in range(3):
        h.quad_arg("chip%d" % i, c_chip, 3)
        h.text(st_chip, g.arg_v2("chipPos%d" % i), anchor=h.anchor_c, arg="chipText%d" % i, layer=4)

    for key, x, y, w, hh, label in info_buttons():
        if key == "place":
            h.rect(x, y, w, hh, h.c_accent, 3)
            st = h.style("btn_place", FONT_CAPS, 20, h.c_dark)
        else:
            h.rect(x, y, w, hh, g.color(srgb('161a20')), 3)
            h.outline(x, y, w, hh, g.color(BORDER), 4)
            st = h.style("btn_" + key, FONT_BODY, 16, h.c_sub)
        if key == "fav":
            h.text(st, g.px(x + w / 2.0, y + hh / 2.0), anchor=h.anchor_c, arg="favLabel", layer=5)
        else:
            h.text(st, g.px(x + w / 2.0, y + hh / 2.0), anchor=h.anchor_c, literal=label if key == "place" else "Fullscreen", layer=5)

    st_sec = h.style("sec", FONT_CAPS, 13, h.c_muted)
    h.text(st_sec, g.px(INFO_SPLIT + 24.0, INFO_Y + 32.0), anchor=g.v2(0.0, 0.5), literal="PREVIEW SETTINGS", layer=4)
    st_set = h.style("set", FONT_BODY, 16, h.c_text)
    for i, (x, y, w, hh) in enumerate(setting_rows()):
        h.text(st_set, g.px(x, y + hh / 2.0), anchor=g.v2(0.0, 0.5), arg="setText%d" % i, layer=4)
        h.rect(x + w - 44.0, y + hh / 2.0 - 12.0, 44.0, 24.0, g.arg_color("setTrack%d" % i, CYAN, 1.0), 4)
        h.quad_arg("setKnob%d" % i, h.c_dark, 5)
    return h.save("fs_me_info")


# --------------------------------------------------------------------------
# fs_me_packs: the map packs popup
# --------------------------------------------------------------------------
def build_packs():
    h = MeHud()
    g = h.g
    h.rect(0.0, 0.0, 1920.0, 1080.0, g.color(DARK, 0.72), 0)
    h.card(PK_X, PK_Y, PK_W, PK_H, layer=1)
    h.rect(PK_X, PK_Y, PK_W, 3.0, h.c_accent, 4)
    st_title = h.style("ptitle", FONT_CAPS, 22, h.c_text)
    h.text(st_title, g.px(PK_X + 24.0, PK_Y + 38.0), anchor=g.v2(0.0, 0.5), literal="MAP PACKS", layer=5)
    st_sub = h.style("psub", FONT_BODY, 14, h.c_dim)
    h.text(st_sub, g.px(PK_X + 24.0, PK_Y + 72.0), anchor=g.v2(0.0, 0.5), arg="packsInfo", layer=5)
    st_name = h.style("pname", FONT_BODY, 17, h.c_text)
    for i, (x, y, w, hh) in enumerate(packs_rows()):
        h.rect(x, y, w, hh, g.arg_color("packRowBg%d" % i, ROW, 0.0), 3)
        h.text(st_name, g.px(x + 16.0, y + hh / 2.0), anchor=g.v2(0.0, 0.5), arg="packName%d" % i, layer=5)
        st_row_state = h.style("pstate%d" % i, FONT_CAPS, 14, g.arg_color("packStateColor%d" % i, CYAN, 1.0))
        h.text(st_row_state, g.px(x + w - 16.0, y + hh / 2.0), anchor=g.v2(1.0, 0.5), arg="packState%d" % i, layer=5)
    cx, cy, cw, ch = packs_close()
    h.rect(cx, cy, cw, ch, g.color(CHIP), 3)
    h.outline(cx, cy, cw, ch, g.color(BORDER), 4)
    st_close = h.style("pclose", FONT_CAPS, 16, h.c_text)
    h.text(st_close, g.px(cx + cw / 2.0, cy + ch / 2.0), anchor=h.anchor_c, literal="CLOSE", layer=5)
    return h.save("fs_me_packs")


# --------------------------------------------------------------------------
# menu .res: the RUI panels plus invisible hit buttons over what they draw.
# Respawn pin offsets are negated: a positive inset from TOP_LEFT is -x, -y.
# --------------------------------------------------------------------------
def res_button(name, x, y, w, hh, z=50, rightClick=False):
    rc = "\t\t\trightClickEvents\t1\n" if rightClick else ""
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tRuiButton\n\t\t\txpos\t%d\n\t\t\typos\t%d\n\t\t\twide\t%d\n\t\t\ttall\t%d\n"
            "\t\t\tzpos\t%d\n\t\t\tvisible\t1\n\t\t\tenabled\t1\n\t\t\trui\t\"ui/invisible.rpak\"\n"
            "\t\t\tsound_focus\t\"UI_Menu_Focus_Small\"\n\t\t\tsound_accept\t\"UI_Menu_Accept\"\n%s"
            "\t\t\tcursorVelocityModifier\t\"0.7\"\n"
            "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
            % (name, -x, -y, w, hh, z, rc))


def res_rui(name, rui, z):
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tRuiPanel\n\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\twide\t1920\n\t\t\ttall\t1080\n"
            "\t\t\tzpos\t%d\n\t\t\tvisible\t1\n\t\t\tenabled\t1\n\t\t\trui\t\"%s\"\n"
            "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
            % (name, z, rui))


def res_dim(name, corner, sibling_corner, x, y, w, h, span_x=False):
    """A hidden dark panel pinned to the 1920x1080 Frame; span_x ones run the full screen width."""
    if span_x:
        pos = "\t\t\txpos\t0\n\t\t\typos\t%d\n" % y
        pin = ""
    else:
        pos = "\t\t\txpos\t%d\n\t\t\typos\t%d\n" % (-x, -y)
        pin = ("\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\t%s\n"
               "\t\t\tpin_to_sibling_corner\t%s\n" % (corner, sibling_corner))
    return ("\t\t%s\n\t\t{\n\t\t\tControlName\tImagePanel\n%s\t\t\twide\t%d\n\t\t\ttall\t%d\n"
            "\t\t\tvisible\t0\n\t\t\tscaleImage\t1\n\t\t\timage\t\"vgui/white\"\n"
            "\t\t\tdrawColor\t\"6 8 10 190\"\n\t\t\tzpos\t0\n%s\t\t}\n\n" % (name, pos, w, h, pin))


def build_menu(path):
    out = []
    out.append("resource/ui/menus/mapeditor_models.menu\n{\n\tmenu\n\t{\n"
               "\t\tControlName\tFrame\n\t\txpos\t0\n\t\typos\t0\n\t\tzpos\t3\n\t\twide\tf0\n\t\ttall\tf0\n"
               "\t\tautoResize\t0\n\t\tpinCorner\t0\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tPaintBackgroundType\t0\n"
               "\t\tinfocus_bgcolor_override\t\"0 0 0 0\"\n\t\toutoffocus_bgcolor_override\t\"0 0 0 0\"\n\n"
               "\t\tDarkenBackground\n\t\t{\n\t\t\tControlName\tImagePanel\n\t\t\txpos\t0\n\t\t\typos\t0\n"
               "\t\t\twide\t%100\n\t\t\ttall\t%100\n\t\t\tvisible\t1\n\t\t\tscaleImage\t1\n\t\t\timage\t\"vgui/white\"\n"
               "\t\t\tdrawColor\t\"6 8 10 190\"\n\t\t\tzpos\t0\n\t\t}\n\n"
               "\t\tFrame\n\t\t{\n\t\t\tControlName\tLabel\n\t\t\txpos\tc-960\n\t\t\typos\t0\n\t\t\twide\t1920\n"
               "\t\t\ttall\t1080\n\t\t\tlabelText\t\"\"\n\t\t\tvisible\t1\n\t\t\tzpos\t1\n\t\t}\n\n")
    # While the live preview is up the 3D view behind the menu shows through; these dim
    # everything around the preview rect, one set per mode, and leave the rect clear.
    for mode, (rx, ry, rw, rh) in (("Browse", (PREV_X, PREV_Y, PREV_W, PREV_H)),
                                   ("Full", (FULL_X, FULL_Y, FULL_W, FULL_H))):
        out.append(res_dim("Dim%sTop" % mode, "TOP_LEFT", "TOP_LEFT", 0.0, 0.0, 4000.0, ry, span_x=True))
        out.append(res_dim("Dim%sBottom" % mode, "TOP_LEFT", "TOP_LEFT", 0.0, ry + rh, 4000.0, 4000.0, span_x=True))
        out.append(res_dim("Dim%sLeft" % mode, "TOP_RIGHT", "TOP_LEFT", rx, ry, 4000.0, rh))
        out.append(res_dim("Dim%sRight" % mode, "TOP_LEFT", "TOP_LEFT", rx + rw, ry, 4000.0, rh))
    out.append(res_rui("BrowserRui", "ui/fs_me_browser.rpak", 10))
    out.append(res_rui("CatsRui", "ui/fs_me_cats.rpak", 11))
    out.append(res_rui("ModelsRui", "ui/fs_me_models.rpak", 11))
    out.append(res_rui("InfoRui", "ui/fs_me_info.rpak", 11))

    out.append(res_button("PreviewArea", PREV_X, PREV_Y, PREV_W, PREV_H, z=40))
    out.append(res_button("PreviewAreaFs", FULL_X, FULL_Y, FULL_W, FULL_H, z=40))
    out.append(res_button("PacksButton", *packs_button()))

    tab_w = (CAT_W - 28.0 - 6.0) / 2.0
    for i in range(2):
        out.append(res_button("Tab%d" % i, CAT_X + 14.0 + i * (tab_w + 6.0), CAT_TAB_Y, tab_w, CAT_TAB_H))
    for i in range(CAT_ROWS):
        out.append(res_button("Cat%d" % i, CAT_X + 14.0, CAT_ROW_Y0 + i * CAT_ROW_STEP, CAT_W - 28.0, CAT_ROW_H))
    for key, label, x, y, w, hh in filter_layout():
        out.append(res_button("Filter_" + key, x, y, w, hh))
    for i in range(MOD_ROWS):
        out.append(res_button("Row%d" % i, MOD_X + 14.0, MOD_ROW_Y0 + i * MOD_ROW_STEP, MOD_W - 28.0, MOD_ROW_H, rightClick=True))
    for mode, prefix in (("browse", "Tool_"), ("full", "ToolFs_")):
        items, _ = toolbar_layout(mode)
        for k, x, y, w, hh in items:
            out.append(res_button(prefix + k, x, y, w, hh, z=60))
    for key, x, y, w, hh, _ in info_buttons():
        out.append(res_button("Btn_" + key, x, y, w, hh))
    for i, (x, y, w, hh) in enumerate(setting_rows()):
        out.append(res_button("Set%d" % i, x, y, w, hh))
    for key, x, y, w, hh in fs_buttons():
        out.append(res_button("Fs_" + key, x, y, w, hh, z=60))

    out.append(res_rui("PacksRui", "ui/fs_me_packs.rpak", 80).replace("\t\t\tvisible\t1\n", "\t\t\tvisible\t0\n"))
    out.append(res_button("PacksBackdrop", 0.0, 0.0, 1920.0, 1080.0, z=85).replace("\t\t\tvisible\t1\n", "\t\t\tvisible\t0\n"))
    for i, (x, y, w, hh) in enumerate(packs_rows()):
        out.append(res_button("PackRow%d" % i, x, y, w, hh, z=90).replace("\t\t\tvisible\t1\n", "\t\t\tvisible\t0\n"))
    out.append(res_button("PacksClose", *packs_close(), z=90).replace("\t\t\tvisible\t1\n", "\t\t\tvisible\t0\n"))

    out.append("\t\tSearchEntry\n\t\t{\n\t\t\tControlName\tTextEntry\n\t\t\tzpos\t70\n"
               "\t\t\txpos\t%d\n\t\t\typos\t%d\n\t\t\twide\t%d\n\t\t\ttall\t%d\n"
               "\t\t\tallowRightClickMenu\t0\n\t\t\tallowSpecialCharacters\t0\n\t\t\tunicode\t0\n"
               "\t\t\tvisible\t1\n\t\t\tenabled\t1\n\t\t\ttextHidden\t0\n\t\t\teditable\t1\n\t\t\tmaxchars\t40\n"
               "\t\t\ttextAlignment\t\"west\"\n\t\t\truiFont\tTitleRegularFont\n\t\t\truiFontHeight\t20\n"
               "\t\t\truiMinFontHeight\t16\n\t\t\tbgcolor_override\t\"0 0 0 0\"\n\t\t\tpaintbackground\t0\n"
               "\t\t\tfgcolor_override\t\"233 237 242 0\"\n\t\t\tkeyboardTitle\t\"Search models\"\n"
               "\t\t\tkeyboardDescription\t\"Model or category name\"\n\t\t\tcursorPriority\t20\n"
               "\t\t\tpin_to_sibling\tFrame\n\t\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\t\tpin_to_sibling_corner\tTOP_LEFT\n\t\t}\n\n"
               % (-(MOD_X + 24.0), -MOD_SEARCH_Y, MOD_W - 48.0, MOD_SEARCH_H))

    out.append("\t\tFooterButtons\n\t\t{\n\t\t\tControlName\tCNestedPanel\n"
               "\t\t\tcontrolSettingsFile\t\"resource/ui/menus/panels/footer_buttons.res\"\n"
               "\t\t\txpos\t0\n\t\t\typos\t0\n\t\t\tzpos\t20\n\t\t\twide\tf0\n\t\t\ttall\t36\n\t\t\tvisible\t0\n"
               "\t\t\tpin_to_sibling\tDarkenBackground\n\t\t\tpin_corner_to_sibling\tBOTTOM\n\t\t\tpin_to_sibling_corner\tBOTTOM\n\t\t}\n")
    out.append("\t}\n}\n")
    text = "".join(out).replace("\n", "\r\n")
    with open(path, "wb") as f:
        f.write(text.encode("ascii"))
    print("menu -> %s" % path)


def defaults(name):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


NAMES = ["fs_me_browser", "fs_me_cats", "fs_me_models", "fs_me_info", "fs_me_packs"]


def layout_summary():
    """Numbers the .nut mirrors; printed so a layout edit shows what to sync."""
    return {
        "TOOLBAR_W": toolbar_width(),
        "TOOLBAR_ORIGIN": {m: toolbar_origin(m) for m in ("browse", "full")},
        "TOOLBAR": {m: toolbar_layout(m) for m in ("browse", "full")},
        "FILTERS": filter_layout(),
        "INFO_BUTTONS": info_buttons(),
        "SET_ROWS": setting_rows(),
        "FS_BUTTONS": fs_buttons(),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--menu", default=None)
    a = ap.parse_args()
    build_browser()
    build_cats()
    build_models()
    build_info()
    build_packs()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    build_menu(a.menu or os.path.join(root, "examples", "fs_me_browser", "mapeditor_models.menu"))
    print(json.dumps(layout_summary(), indent=1))
