"""Lobby tabs for the S21 bridge: Play overlay, mode select, patch notes, servers,
create, credits, and the local match card.

Every view is a 1920x1080 RUI in screen space (inside the lobby the tab strip owns
y 0..84 and the emblem x < 190, y < 160). The generated .res/.menu files place
invisible RuiButtons exactly over what the RUIs draw; the ui/ scripts recolour args
on hover and selection and write all text. Layout is authored in the 1920x1080
space of the lobby design canvas, so design px are screen px.

  py -3 gen_fs_lobby.py [--resdir <platform/resource/ui/menus>] [--layout <lobby_fs_layout.nut>]
"""

import argparse
import math
import os
import re

from gen_fs_mods import ModsHud, srgb, text_w, X0, X1, HINT_Y, PANEL_TOP, BACKDROP, _px
from gen_fs_mrec import CANVAS_W

HINTS = 4
CONTENT_Y = 168.0


def add_hints(h, layer=40):
    for i in range(HINTS):
        h.quad_args("hintKey%d" % i, h.c_white, layer)
        h.t_at(h.body(15, h.c_ink, True), "hintKeyPos%d" % i, 0.5, 0.5, arg="hintKeyText%d" % i, layer=layer + 1)
        h.t_at(h.body(19, h.w(0.8)), "hintPos%d" % i, arg="hintText%d" % i, layer=layer + 1)


def chevron_right(h, cx, cy, col, layer, w=9.0, hh=18.0, t=2.2):
    h.seg(cx - w / 2.0, cy - hh / 2.0, cx + w / 2.0, cy, t, col, layer)
    h.seg(cx + w / 2.0, cy, cx - w / 2.0, cy + hh / 2.0, t, col, layer)


def chevron_left(h, cx, cy, col, layer, w=9.0, hh=18.0, t=2.2):
    h.seg(cx + w / 2.0, cy - hh / 2.0, cx - w / 2.0, cy, t, col, layer)
    h.seg(cx - w / 2.0, cy, cx + w / 2.0, cy + hh / 2.0, t, col, layer)


def page_button(h, key, x, y, s, left, layer=4):
    h.r(x, y, s, s, h.acol(key + "Bg"), layer)
    h.frame(x, y, s, s, h.acol(key + "Edge"), layer + 1)
    if left:
        chevron_left(h, x + s / 2.0, y + s / 2.0, h.acol(key + "Glyph"), layer + 2, w=8.0, hh=16.0)
    else:
        chevron_right(h, x + s / 2.0, y + s / 2.0, h.acol(key + "Glyph"), layer + 2, w=8.0, hh=16.0)


# ---------------------------------------------------------------------------
# Play overlay (the lobby scene stays visible behind it)
# ---------------------------------------------------------------------------
PL_NEWS = (72.0, 176.0, 520.0, 232.0)
PL_NEWS_LINES = 3
PL_MODE = (72.0, 690.0, 520.0, 156.0)
PL_PLAY = (72.0, 856.0, 520.0, 88.0)
PL_NOTE_Y = 966.0
PL_ASIDE_X, PL_ASIDE_W = 1428.0, 420.0
PL_ROWS = 4
PL_ROW_H, PL_ROW_GAP = 56.0, 10.0
PL_BROWSE = (1428.0, 924.0, 420.0, 52.0)


def build_play():
    h = ModsHud()
    x, y, w, hh = PL_NEWS
    h.r(x, y, w, hh, h.acol("newsBg"), 2)
    h.frame(x, y, w, hh, h.acol("newsEdge"), 3)
    h.t(h.body(16, h.acol("newsKickerCol"), True), x + 26.0, y + 30.0, arg="newsKicker", layer=4)
    h.t(h.body(16, h.w(0.55)), x + w - 26.0, y + 30.0, 1.0, 0.5, arg="newsDate", layer=4)
    h.t(h.head(40, h.c_white), x + 26.0, y + 70.0, arg="newsTitle", layer=4)
    for i in range(PL_NEWS_LINES):
        ly = y + 110.0 + i * 27.0
        h.r(x + 28.0, ly - 3.0, 6.0, 6.0, h.acol("newsDot%d" % i), 4)
        h.t(h.body(18, h.w(0.75)), x + 46.0, ly, arg="newsLine%d" % i, layer=4)
    h.t(h.head(18, h.acol("newsMoreCol")), x + 26.0, y + hh - 28.0, arg="newsMore", layer=4)

    x, y, w, hh = PL_MODE
    h.r(x, y, w, hh, h.acol("modeBg"), 2)
    h.frame(x, y, w, hh, h.acol("modeEdge"), 3)
    h.r(x + 1.0, y + 1.0, hh - 2.0, hh - 2.0, h.acol("modeTile"), 3)
    h.t(h.head(52, h.w(0.9)), x + hh / 2.0, y + hh / 2.0, 0.5, 0.5, arg="modeShort", layer=4)
    tx = x + hh + 22.0
    h.t(h.body(15, h.w(0.55), True), tx, y + 30.0, arg="modeGroup", layer=4)
    h.t(h.head(36, h.c_white), tx, y + 62.0, arg="modeTitle", layer=4)
    h.t(h.body(19, h.w(0.8)), tx, y + 96.0, arg="modeMap", layer=4)
    h.t(h.body(16, h.w(0.55)), tx, y + 126.0, arg="modeBlurb", layer=4)
    h.r(x + w - 56.0, y + 1.0, 1.0, hh - 2.0, h.w(0.1), 4)
    chevron_right(h, x + w - 28.0, y + hh / 2.0, h.acol("modeChevron"), 4)

    x, y, w, hh = PL_PLAY
    h.r(x, y, w, hh, h.acol("playBg"), 2)
    h.t(h.head(44, h.acol("playTextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="playText", layer=4)
    h.t(h.body(17, h.acol("playNoteCol")), x, PL_NOTE_Y, arg="playNote", layer=4)

    h.t_at(h.body(15, h.w(0.55), True), "asideLabelPos", arg="asideLabel", layer=4)
    for i in range(PL_ROWS):
        h.quad_args("row%d" % i, h.acol("rowBg%d" % i), 2)
        h.frame_args("rowEdge%d" % i, h.acol("rowEdgeCol%d" % i), 3)
        h.quad_args("rowDot%d" % i, h.acol("rowDotCol%d" % i), 4)
        h.t_at(h.body(20, h.acol("rowNameCol%d" % i), key="pn%d" % i), "rowNamePos%d" % i, arg="rowName%d" % i, layer=4)
        h.t_at(h.body(16, h.w(0.55)), "rowRolePos%d" % i, 1.0, 0.5, arg="rowRole%d" % i, layer=4)
    x, y, w, hh = PL_BROWSE
    h.r(x, y, w, hh, h.acol("browseBg"), 2)
    h.t(h.head(20, h.c_white), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="browseText", layer=4)

    add_hints(h)
    return h.save("fs_lobby_play")


# ---------------------------------------------------------------------------
# Mode select (own menu): group tabs, family cards, pager
# ---------------------------------------------------------------------------
MS_TITLE_Y = 82.0
MS_GROUP_X0, MS_GROUP_Y, MS_GROUP_H = 430.0, 56.0, 52.0
MS_GROUPS = [150.0, 210.0, 190.0]
MS_GROUP_GAP = 6.0
MS_GRID_X, MS_GRID_R = 72.0, 1260.0
MS_COLS, MS_ROWS = 4, 3
MS_CARDS = MS_COLS * MS_ROWS
MS_CARD_GAP = 14.0
MS_CARD_W = (MS_GRID_R - MS_GRID_X - MS_CARD_GAP * (MS_COLS - 1)) / MS_COLS
MS_CARD_H = 214.0
MS_CARD_Y0 = 136.0
MS_TILE_H = 106.0
MS_PAGER_Y, MS_PAGER_S = 830.0, 48.0
MS_PREV_X, MS_NEXT_X = 1104.0, 1212.0


def ms_group_rects():
    out = []
    x = MS_GROUP_X0
    for w in MS_GROUPS:
        out.append((x, MS_GROUP_Y, w, MS_GROUP_H))
        x += w + MS_GROUP_GAP
    return out


def ms_card_rect(i):
    c, r = i % MS_COLS, i // MS_COLS
    return MS_GRID_X + c * (MS_CARD_W + MS_CARD_GAP), MS_CARD_Y0 + r * (MS_CARD_H + MS_CARD_GAP), MS_CARD_W, MS_CARD_H


def build_modes():
    h = ModsHud()
    h.t(h.head(52, h.c_white), X0, MS_TITLE_Y, arg="title", layer=4)
    for i, (x, y, w, hh) in enumerate(ms_group_rects()):
        h.r(x, y, w, hh, h.acol("gBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("gEdge%d" % i), 3)
        h.t(h.head(22, h.acol("gText%d" % i), key="g%d" % i), x + 24.0, y + hh / 2.0, arg="gLabel%d" % i, layer=4)
        h.t(h.body(17, h.acol("gCount%d" % i), True, key="gc%d" % i), x + w - 22.0, y + hh / 2.0, 1.0, 0.5,
            arg="gCountText%d" % i, layer=4)

    for i in range(MS_CARDS):
        x, y, w, hh = ms_card_rect(i)
        h.r(x, y, w, hh, h.acol("cBg%d" % i), 2)
        h.frame(x, y, w, hh, h.acol("cEdge%d" % i), 5, t=2.0)
        h.r(x + 2.0, y + 2.0, w - 4.0, MS_TILE_H, h.acol("cTile%d" % i), 3)
        h.t(h.head(44, h.w(0.9)), x + w / 2.0, y + 2.0 + MS_TILE_H / 2.0, 0.5, 0.5, arg="cShort%d" % i, layer=4)
        h.quad_args("cBadge%d" % i, h.acol("cBadgeBg%d" % i), 4)
        h.t_at(h.body(14, h.c_white, True), "cBadgePos%d" % i, 0.5, 0.5, arg="cBadge%d" % i, layer=5)
        h.t(h.head(24, h.c_white), x + 16.0, y + MS_TILE_H + 26.0, arg="cName%d" % i, layer=4)
        h.t(h.body(16, h.w(0.65)), x + 16.0, y + MS_TILE_H + 44.0, 0.0, 0.0, arg="cBlurb%d" % i, layer=4)

    h.t(h.body(18, h.w(0.6)), X0, MS_PAGER_Y + MS_PAGER_S / 2.0, arg="pagerCount", layer=4)
    page_button(h, "prev", MS_PREV_X, MS_PAGER_Y, MS_PAGER_S, True)
    page_button(h, "next", MS_NEXT_X, MS_PAGER_Y, MS_PAGER_S, False)
    h.t(h.body(18, h.c_white), (MS_PREV_X + MS_PAGER_S + MS_NEXT_X) / 2.0, MS_PAGER_Y + MS_PAGER_S / 2.0, 0.5, 0.5,
        arg="pagerPage", layer=4)
    add_hints(h)
    return h.save("fs_lobby_modes")


# ---------------------------------------------------------------------------
# Mode select aside: blurb, map picker, settings, back / play
# ---------------------------------------------------------------------------
MA_X, MA_Y, MA_W, MA_H = 1288.0, 136.0, 560.0, 852.0
MA_PAD = 30.0
MA_IX, MA_IW = MA_X + MA_PAD, MA_W - 2.0 * MA_PAD
MA_MAP_LABEL_Y = 344.0
MA_MAP_Y0, MA_MAP_H, MA_MAP_GAP = 360.0, 44.0, 6.0
MA_MAP_COLS, MA_MAP_ROWS = 2, 5
MA_MAPS = MA_MAP_COLS * MA_MAP_ROWS
MA_MAP_W = (MA_IW - MA_MAP_GAP) / MA_MAP_COLS
MA_SET_LABEL_Y = 636.0
MA_SET_Y0, MA_SET_H = 652.0, 44.0
MA_SETS = 5
MA_SMALL = 30.0
MA_BTN_Y, MA_BTN_H = MA_Y + MA_H - 26.0 - 64.0, 64.0
MA_BACK_W = 160.0
MA_VAL_X = MA_X + MA_W - MA_PAD - 64.0
MA_ARROW_L, MA_ARROW_R = MA_VAL_X - 66.0, MA_X + MA_W - MA_PAD - 4.0


def ma_map_rect(i):
    c, r = i % MA_MAP_COLS, i // MA_MAP_COLS
    return MA_IX + c * (MA_MAP_W + MA_MAP_GAP), MA_MAP_Y0 + r * (MA_MAP_H + MA_MAP_GAP), MA_MAP_W, MA_MAP_H


def ma_set_rect(i):
    return MA_IX, MA_SET_Y0 + i * MA_SET_H, MA_IW, MA_SET_H


def ma_small_buttons(label_y):
    nx = MA_IX + MA_IW - MA_SMALL
    px = nx - 6.0 - MA_SMALL
    return (px, label_y - MA_SMALL / 2.0), (nx, label_y - MA_SMALL / 2.0)


def ma_buttons():
    back = (MA_IX, MA_BTN_Y, MA_BACK_W, MA_BTN_H)
    play = (MA_IX + MA_BACK_W + 10.0, MA_BTN_Y, MA_IW - MA_BACK_W - 10.0, MA_BTN_H)
    return back, play


def build_modes_side():
    h = ModsHud()
    h.r(MA_X, MA_Y, MA_W, MA_H, h.w(0.04), 2)
    h.frame(MA_X, MA_Y, MA_W, MA_H, h.w(0.1), 3)
    h.t(h.body(15, h.w(0.55), True), MA_IX, MA_Y + 36.0, arg="sGroup", layer=4)
    h.t(h.head(44, h.c_white), MA_IX, MA_Y + 74.0, arg="sName", layer=4)
    h.t(h.body(18, h.w(0.75)), MA_IX, MA_Y + 100.0, 0.0, 0.0, arg="sBlurb", layer=4)
    h.r(MA_X + 1.0, 318.0, MA_W - 2.0, 1.0, h.w(0.1), 4)

    h.t(h.body(14, h.w(0.5), True), MA_IX, MA_MAP_LABEL_Y, arg="sMapLabel", layer=4)
    for i in range(MA_MAPS):
        x, y, w, hh = ma_map_rect(i)
        h.r(x, y, w, hh, h.acol("mBg%d" % i), 3)
        h.t(h.body(18, h.acol("mText%d" % i), key="m%d" % i), x + 14.0, y + hh / 2.0, arg="mName%d" % i, layer=4)
    for key, (bx, by) in zip(("mapPrev", "mapNext"), ma_small_buttons(MA_MAP_LABEL_Y)):
        h.r(bx, by, MA_SMALL, MA_SMALL, h.acol(key + "Bg"), 3)
        (chevron_left if key.endswith("Prev") else chevron_right)(h, bx + MA_SMALL / 2.0, by + MA_SMALL / 2.0,
                                                               h.acol(key + "Glyph"), 4, w=6.0, hh=12.0, t=2.0)
    h.t(h.body(15, h.w(0.6)), ma_small_buttons(MA_MAP_LABEL_Y)[0][0] - 10.0, MA_MAP_LABEL_Y, 1.0, 0.5,
        arg="mapPage", layer=4)

    h.t(h.body(14, h.w(0.5), True), MA_IX, MA_SET_LABEL_Y, arg="sSetLabel", layer=4)
    for key, (bx, by) in zip(("setPrev", "setNext"), ma_small_buttons(MA_SET_LABEL_Y)):
        h.r(bx, by, MA_SMALL, MA_SMALL, h.acol(key + "Bg"), 3)
        (chevron_left if key.endswith("Prev") else chevron_right)(h, bx + MA_SMALL / 2.0, by + MA_SMALL / 2.0,
                                                               h.acol(key + "Glyph"), 4, w=6.0, hh=12.0, t=2.0)
    h.t(h.body(15, h.w(0.6)), ma_small_buttons(MA_SET_LABEL_Y)[0][0] - 10.0, MA_SET_LABEL_Y, 1.0, 0.5,
        arg="setPage", layer=4)
    for i in range(MA_SETS):
        x, y, w, hh = ma_set_rect(i)
        cy = y + hh / 2.0
        h.r(x, y, w, hh, h.acol("sRowBg%d" % i), 2)
        h.r(x, y + hh - 1.0, w, 1.0, h.acol("sRule%d" % i), 3)
        h.t(h.body(18, h.w(0.85)), x, cy, arg="sLabel%d" % i, layer=4)
        h.t(h.body(18, h.c_white, True), MA_VAL_X, cy, 0.5, 0.5, arg="sValue%d" % i, layer=4)
        chevron_left(h, MA_ARROW_L, cy, h.acol("sArrowL%d" % i), 4, w=7.0, hh=14.0)
        chevron_right(h, MA_ARROW_R, cy, h.acol("sArrowR%d" % i), 4, w=7.0, hh=14.0)

    (bx, by, bw, bh), (px, py, pw, ph) = ma_buttons()
    h.r(bx, by, bw, bh, h.acol("backBg"), 3)
    h.t(h.head(22, h.c_white), bx + bw / 2.0, by + bh / 2.0, 0.5, 0.5, arg="backText", layer=4)
    h.r(px, py, pw, ph, h.acol("goBg"), 3)
    h.t(h.head(30, h.acol("goTextCol")), px + pw / 2.0, py + ph / 2.0, 0.5, 0.5, arg="goText", layer=4)
    return h.save("fs_lobby_modes_side")


# ---------------------------------------------------------------------------
# Patch notes (own menu)
# ---------------------------------------------------------------------------
NW_X, NW_Y, NW_W, NW_H = 210.0, 110.0, 1500.0, 860.0
NW_HEAD_RULE = 198.0
NW_NAV_W = 360.0
NW_FOOT_Y = NW_Y + NW_H - 96.0
NW_ENTRIES = 8
NW_ENTRY_Y0, NW_ENTRY_H, NW_ENTRY_STEP = 212.0, 72.0, 76.0
NW_ART_X = NW_X + NW_NAV_W + 41.0
NW_ART_R = NW_X + NW_W - 40.0
NW_COL_GAP = 48.0
NW_COL_W = (NW_ART_R - NW_ART_X - NW_COL_GAP) / 2.0
NW_LINE_Y0, NW_LINE_H = 290.0, 26.0
NW_ROWS = 21
NW_SLOTS = 2 * NW_ROWS
NW_PAGE_S = 44.0
NW_NEXT_X = NW_ART_R - 190.0 - 24.0 - NW_PAGE_S
NW_PREV_X = NW_NEXT_X - 8.0 - NW_PAGE_S
NW_CLOSE = (NW_ART_R - 170.0, NW_FOOT_Y + 20.0, 170.0, 56.0)


def nw_entry_rect(i):
    return NW_X + 2.0, NW_ENTRY_Y0 + i * NW_ENTRY_STEP, NW_NAV_W - 4.0, NW_ENTRY_H


def build_news():
    h = ModsHud()
    h.r(NW_X, NW_Y, NW_W, NW_H, h.col(srgb('1b1d22')), 2)
    h.frame(NW_X, NW_Y, NW_W, NW_H, h.w(0.16), 3)
    h.t(h.head(44, h.c_white), NW_X + 40.0, 156.0, arg="title", layer=4)
    h.t(h.body(18, h.w(0.55)), NW_X + NW_W - 40.0, 158.0, 1.0, 0.5, arg="sub", layer=4)
    h.r(NW_X + 1.0, NW_HEAD_RULE, NW_W - 2.0, 1.0, h.w(0.1), 4)
    h.r(NW_X + NW_NAV_W + 1.0, NW_HEAD_RULE + 1.0, 1.0, NW_FOOT_Y - NW_HEAD_RULE - 1.0, h.w(0.1), 4)
    for i in range(NW_ENTRIES):
        x, y, w, hh = nw_entry_rect(i)
        h.r(x, y, w, hh, h.acol("eBg%d" % i), 3)
        h.t(h.head(26, h.acol("eTitle%d" % i), key="et%d" % i), x + 32.0, y + 26.0, arg="eName%d" % i, layer=4)
        h.t(h.body(16, h.acol("eDate%d" % i), key="ed%d" % i), x + 32.0, y + 52.0, arg="eWhen%d" % i, layer=4)
    h.t(h.head(36, h.c_white), NW_ART_X, 238.0, arg="aTitle", layer=4)
    h.t_at(h.body(18, h.w(0.55)), "aDatePos", arg="aDate", layer=4)
    head_style = h.body(15, h.acol("headCol"), True)
    item_style = h.body(18, h.w(0.8))
    for i in range(NW_SLOTS):
        h.t_at(head_style, "lHeadPos%d" % i, arg="lHead%d" % i, layer=4)
        h.t_at(item_style, "lItemPos%d" % i, arg="lItem%d" % i, layer=4)
        h.quad_args("lDot%d" % i, h.w(0.6), 4)
    h.r(NW_X + 1.0, NW_FOOT_Y, NW_W - 2.0, 1.0, h.w(0.1), 4)
    h.t(h.body(17, h.w(0.55)), NW_X + 40.0, NW_FOOT_Y + 48.0, arg="pageText", layer=4)
    page_button(h, "prev", NW_PREV_X, NW_FOOT_Y + 26.0, NW_PAGE_S, True)
    page_button(h, "next", NW_NEXT_X, NW_FOOT_Y + 26.0, NW_PAGE_S, False)
    x, y, w, hh = NW_CLOSE
    h.r(x, y, w, hh, h.acol("closeBg"), 3)
    h.t(h.head(22, h.c_white), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="closeText", layer=4)
    return h.save("fs_lobby_news")


# ---------------------------------------------------------------------------
# Servers (lobby tab): toolbar, list, pager
# ---------------------------------------------------------------------------
SV_TOOL_Y, SV_TOOL_H = CONTENT_Y, 52.0
SV_SEARCH = (72.0, SV_TOOL_Y, 440.0, SV_TOOL_H)
SV_FILTERS = [("Mode", 524.0, 250.0), ("Map", 786.0, 270.0)]
SV_HIDE = (1068.0, SV_TOOL_Y, 160.0, SV_TOOL_H)
SV_REFRESH = (1268.0, SV_TOOL_Y, 52.0, SV_TOOL_H)
SV_LIST_X, SV_LIST_R = 72.0, 1320.0
SV_HEAD_Y = 260.0
SV_ROW_Y0, SV_ROW_H, SV_ROW_GAP = 290.0, 56.0, 4.0
SV_ROWS = 10
SV_PAD = 20.0
SV_COL_LOCK = SV_LIST_X + SV_PAD
SV_COL_NAME = SV_COL_LOCK + 56.0
SV_COL_REGION = SV_LIST_R - SV_PAD - 90.0
SV_COL_PLAYERS = SV_COL_REGION - 16.0 - 120.0
SV_COL_MAP = SV_COL_PLAYERS - 16.0 - 190.0
SV_COL_MODE = SV_COL_MAP - 16.0 - 190.0
SV_NAME_W = SV_COL_MODE - 16.0 - SV_COL_NAME
SV_PAGER_Y, SV_PAGER_S = 908.0, 48.0
SV_PREV_X, SV_NEXT_X = 1124.0, 1272.0


def sv_row_rect(i):
    return SV_LIST_X, SV_ROW_Y0 + i * (SV_ROW_H + SV_ROW_GAP), SV_LIST_R - SV_LIST_X, SV_ROW_H


def refresh_glyph(h, cx, cy, col, layer):
    r = 9.0
    pts = []
    for k in range(6):
        a = math.radians(-60.0 + k * 54.0)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    for k in range(len(pts) - 1):
        h.seg(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1], 2.2, col, layer)
    tx, ty = pts[0]
    h.seg(tx, ty, tx - 6.0, ty - 1.0, 2.2, col, layer)
    h.seg(tx, ty, tx + 1.0, ty + 6.0, 2.2, col, layer)


def build_servers():
    h = ModsHud()
    x, y, w, hh = SV_SEARCH
    h.r(x, y, w, hh, h.acol("searchBg"), 2)
    h.frame(x, y, w, hh, h.acol("searchEdge"), 3)
    h.magnifier(x + 18.0, y + 16.0, h.w(0.55), h.col(srgb('101114')), 4)
    h.t(h.body(20, h.w(0.45)), x + 50.0, y + hh / 2.0, arg="searchHint", layer=4)

    for i, (name, fx, fw) in enumerate(SV_FILTERS):
        h.r(fx, SV_TOOL_Y, fw, SV_TOOL_H, h.acol("f%dBg" % i), 2)
        h.frame(fx, SV_TOOL_Y, fw, SV_TOOL_H, h.acol("f%dEdge" % i), 3)
        h.t(h.body(16, h.w(0.5), True), fx + 18.0, SV_TOOL_Y + SV_TOOL_H / 2.0, arg="f%dLabel" % i, layer=4)
        h.t_at(h.body(18, h.w(0.85)), "f%dValuePos" % i, arg="f%dValue" % i, layer=4)
        chevron_right(h, fx + fw - 18.0, SV_TOOL_Y + SV_TOOL_H / 2.0, h.w(0.5), 4, w=6.0, hh=12.0)

    x, y, w, hh = SV_HIDE
    h.r(x, y, w, hh, h.acol("hideBg"), 2)
    h.frame(x, y, w, hh, h.acol("hideEdge"), 3)
    h.t(h.head(18, h.acol("hideText")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="hideLabel", layer=4)

    h.t(h.body(18, h.w(0.6)), SV_REFRESH[0] - 16.0, SV_TOOL_Y + SV_TOOL_H / 2.0, 1.0, 0.5, arg="countText", layer=4)
    x, y, w, hh = SV_REFRESH
    h.r(x, y, w, hh, h.acol("refreshBg"), 2)
    h.frame(x, y, w, hh, h.acol("refreshEdge"), 3)
    refresh_glyph(h, x + w / 2.0, y + hh / 2.0, h.acol("refreshGlyph"), 4)

    for i, cx in enumerate([SV_COL_NAME, SV_COL_MODE, SV_COL_MAP, SV_COL_PLAYERS, SV_COL_REGION]):
        h.t(h.body(14, h.w(0.5), True), cx, SV_HEAD_Y + 4.0, arg="col%d" % i, layer=4)
    h.r(SV_LIST_X, SV_HEAD_Y + 22.0, SV_LIST_R - SV_LIST_X, 1.0, h.w(0.12), 4)

    for i in range(SV_ROWS):
        x, y, w, hh = sv_row_rect(i)
        cy = y + hh / 2.0
        col = h.acol("rText%d" % i)
        h.r(x, y, w, hh, h.acol("rBg%d" % i), 2)
        lock = h.acol("rLock%d" % i)
        lx = SV_COL_LOCK + 14.0
        h.r(lx, cy - 1.0, 12.0, 9.0, lock, 4)
        h.r(lx + 2.0, cy - 7.0, 2.0, 6.0, lock, 4)
        h.r(lx + 8.0, cy - 7.0, 2.0, 6.0, lock, 4)
        h.r(lx + 2.0, cy - 8.0, 8.0, 2.0, lock, 4)
        h.t(h.body(19, col, key="rt%d" % i), SV_COL_NAME, cy, arg="rName%d" % i, layer=4)
        h.quad_args("rBadge%d" % i, h.acol("rBadgeBg%d" % i), 4)
        h.t_at(h.body(13, h.acol("rBadgeText%d" % i), True, key="rb%d" % i), "rBadgePos%d" % i, 0.5, 0.5,
               arg="rBadge%d" % i, layer=5)
        h.t(h.body(19, col, key="rt%d" % i), SV_COL_MODE, cy, arg="rMode%d" % i, layer=4)
        h.t(h.body(19, col, key="rt%d" % i), SV_COL_MAP, cy, arg="rMap%d" % i, layer=4)
        h.t(h.body(19, col, key="rt%d" % i), SV_COL_PLAYERS, cy, arg="rPlayers%d" % i, layer=4)
        h.t(h.body(19, h.acol("rRegion%d" % i), key="rr%d" % i), SV_COL_REGION, cy, arg="rRegionText%d" % i, layer=4)

    h.t(h.body(22, h.w(0.7)), (SV_LIST_X + SV_LIST_R) / 2.0, 560.0, 0.5, 0.5, arg="statusText", layer=6)
    h.t(h.body(18, h.w(0.6)), X0, SV_PAGER_Y + SV_PAGER_S / 2.0, arg="pagerCount", layer=4)
    page_button(h, "prev", SV_PREV_X, SV_PAGER_Y, SV_PAGER_S, True)
    page_button(h, "next", SV_NEXT_X, SV_PAGER_Y, SV_PAGER_S, False)
    h.t(h.body(18, h.c_white), (SV_PREV_X + SV_PAGER_S + SV_NEXT_X) / 2.0, SV_PAGER_Y + SV_PAGER_S / 2.0, 0.5, 0.5,
        arg="pagerPage", layer=4)
    add_hints(h)
    return h.save("fs_lobby_servers")


SD_X, SD_Y, SD_W, SD_H = 1348.0, CONTENT_Y, 500.0, 996.0 - CONTENT_Y
SD_PAD = 28.0
SD_IX, SD_IW = SD_X + SD_PAD, SD_W - 2.0 * SD_PAD
SD_HERO_H = 200.0
SD_MODS = 4
SD_MOD_Y0, SD_MOD_H = 716.0, 36.0
SD_BTN = (SD_IX, SD_Y + SD_H - SD_PAD - 64.0, SD_IW, 64.0)


def build_servers_side():
    h = ModsHud()
    h.r(SD_X, SD_Y, SD_W, SD_H, h.black(0.6), 2)
    h.frame(SD_X, SD_Y, SD_W, SD_H, h.w(0.1), 3)
    h.r(SD_X + 1.0, SD_Y + 1.0, SD_W - 2.0, SD_HERO_H, h.acol("heroBg"), 3)
    h.quad_args("heroChip", h.black(0.6), 4)
    h.t_at(h.head(22, h.c_white), "heroMapPos", arg="heroMap", layer=5)
    h.t(h.head(36, h.c_white), SD_IX, SD_Y + SD_HERO_H + 44.0, arg="sName", layer=4)
    h.t(h.body(18, h.w(0.65)), SD_IX, SD_Y + SD_HERO_H + 78.0, arg="sSub", layer=4)
    r0, r1 = SD_Y + SD_HERO_H + 104.0, SD_Y + SD_HERO_H + 184.0
    h.r(SD_IX, r0, SD_IW, 1.0, h.w(0.1), 4)
    h.r(SD_IX, r1, SD_IW, 1.0, h.w(0.1), 4)
    cw = (SD_IW - 20.0) / 3.0
    for i in range(3):
        cx = SD_IX + i * (cw + 10.0)
        h.t(h.body(14, h.w(0.5)), cx, r0 + 26.0, arg="dt%d" % i, layer=4)
        h.t(h.body(20, h.c_white), cx, r0 + 56.0, arg="dd%d" % i, layer=4)
    h.t(h.body(19, h.w(0.75)), SD_IX, r1 + 20.0, 0.0, 0.0, arg="sDesc", layer=4)
    h.t(h.body(14, h.w(0.5)), SD_IX, SD_MOD_Y0 - 16.0, arg="sModsLabel", layer=4)
    for i in range(SD_MODS):
        y = SD_MOD_Y0 + i * SD_MOD_H
        h.t(h.body(18, h.c_white), SD_IX, y + SD_MOD_H / 2.0, arg="mod%d" % i, layer=4)
        h.t(h.body(18, h.acol("modStateCol%d" % i), key="ms%d" % i), SD_IX + SD_IW, y + SD_MOD_H / 2.0, 1.0, 0.5,
            arg="modState%d" % i, layer=4)
        h.r(SD_IX, y + SD_MOD_H, SD_IW, 1.0, h.acol("modRule%d" % i), 4)
    x, y, w, hh = SD_BTN
    h.t(h.body(17, h.w(0.6)), SD_IX, y - 22.0, arg="sNote", layer=4)
    h.r(x, y, w, hh, h.acol("joinBg"), 3)
    h.t(h.head(28, h.acol("joinTextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="joinText", layer=4)
    return h.save("fs_lobby_servers_side")


# ---------------------------------------------------------------------------
# Create (lobby tab): mode, map, visibility, name, summary
# ---------------------------------------------------------------------------
CR_X, CR_W = 72.0, 620.0
CR_MODE_LABEL_Y = 184.0
CR_MODE = (CR_X, 198.0, CR_W, 96.0)
CR_MAP_LABEL_Y = 326.0
CR_MAP_Y0, CR_MAP_H, CR_MAP_GAP = 342.0, 48.0, 6.0
CR_MAP_COLS, CR_MAP_ROWS = 3, 4
CR_MAPS = CR_MAP_COLS * CR_MAP_ROWS
CR_MAP_W = (CR_W - CR_MAP_GAP * (CR_MAP_COLS - 1)) / CR_MAP_COLS
CR_SMALL = 30.0
CR_VIS_LABEL_Y = 582.0
CR_VIS_Y, CR_VIS_H = 598.0, 52.0
CR_VIS = 3
CR_VIS_W = (CR_W - 12.0) / CR_VIS
CR_VIS_NOTE_Y = 672.0
CS_X, CS_W = 1428.0, 420.0
CS_Y, CS_H = CONTENT_Y, 996.0 - CONTENT_Y
CS_PAD = 26.0
CS_IX, CS_IW = CS_X + CS_PAD, CS_W - 2.0 * CS_PAD
CS_HERO_H = 220.0
CS_START = (CS_IX, CS_Y + CS_H - CS_PAD - 72.0, CS_IW, 72.0)


def cr_map_rect(i):
    c, r = i % CR_MAP_COLS, i // CR_MAP_COLS
    return CR_X + c * (CR_MAP_W + CR_MAP_GAP), CR_MAP_Y0 + r * (CR_MAP_H + CR_MAP_GAP), CR_MAP_W, CR_MAP_H


def cr_vis_rect(i):
    return CR_X + i * (CR_VIS_W + 6.0), CR_VIS_Y, CR_VIS_W, CR_VIS_H


def cr_map_small():
    nx = CR_X + CR_W - CR_SMALL
    px = nx - 6.0 - CR_SMALL
    return (px, CR_MAP_LABEL_Y - CR_SMALL / 2.0), (nx, CR_MAP_LABEL_Y - CR_SMALL / 2.0)


def cr_change_rect():
    x, y, w, hh = CR_MODE
    return x + w - 120.0, y, 120.0, hh


def build_create():
    h = ModsHud()
    label = h.body(14, h.w(0.5), True)
    h.t(label, CR_X, CR_MODE_LABEL_Y, arg="modeLabel", layer=4)
    x, y, w, hh = CR_MODE
    h.r(x, y, w, hh, h.acol("mcBg"), 2)
    h.frame(x, y, w, hh, h.acol("mcEdge"), 3)
    h.r(x + 1.0, y + 1.0, hh - 2.0, hh - 2.0, h.acol("mcTile"), 3)
    h.t(h.head(34, h.c_white), x + hh / 2.0, y + hh / 2.0, 0.5, 0.5, arg="mcShort", layer=4)
    h.t(h.head(30, h.c_white), x + hh + 20.0, y + 36.0, arg="mcTitle", layer=4)
    h.t(h.body(16, h.w(0.6)), x + hh + 20.0, y + 68.0, arg="mcGroup", layer=4)
    cx, cy, cw, ch = cr_change_rect()
    h.r(cx, cy + 1.0, 1.0, ch - 2.0, h.w(0.1), 4)
    h.t(h.head(20, h.acol("mcChangeCol")), cx + cw / 2.0, cy + ch / 2.0, 0.5, 0.5, arg="mcChange", layer=4)

    h.t(label, CR_X, CR_MAP_LABEL_Y, arg="mapLabel", layer=4)
    for i in range(CR_MAPS):
        x, y, w, hh = cr_map_rect(i)
        h.r(x, y, w, hh, h.acol("mBg%d" % i), 3)
        h.t(h.body(18, h.acol("mText%d" % i), key="cm%d" % i), x + 14.0, y + hh / 2.0, arg="mName%d" % i, layer=4)
    for key, (bx, by) in zip(("mapPrev", "mapNext"), cr_map_small()):
        h.r(bx, by, CR_SMALL, CR_SMALL, h.acol(key + "Bg"), 3)
        (chevron_left if key.endswith("Prev") else chevron_right)(h, bx + CR_SMALL / 2.0, by + CR_SMALL / 2.0,
                                                               h.acol(key + "Glyph"), 4, w=6.0, hh=12.0, t=2.0)
    h.t(h.body(15, h.w(0.6)), cr_map_small()[0][0] - 10.0, CR_MAP_LABEL_Y, 1.0, 0.5, arg="mapPage", layer=4)

    h.t(label, CR_X, CR_VIS_LABEL_Y, arg="visLabel", layer=4)
    for i in range(CR_VIS):
        x, y, w, hh = cr_vis_rect(i)
        h.r(x, y, w, hh, h.acol("vBg%d" % i), 3)
        h.t(h.head(20, h.acol("vText%d" % i), key="v%d" % i), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="vLabel%d" % i, layer=4)
    h.t(h.body(16, h.w(0.55)), CR_X, CR_VIS_NOTE_Y, arg="visNote", layer=4)

    h.r(CS_X, CS_Y, CS_W, CS_H, h.black(0.6), 2)
    h.frame(CS_X, CS_Y, CS_W, CS_H, h.w(0.1), 3)
    h.r(CS_X + 1.0, CS_Y + 1.0, CS_W - 2.0, CS_HERO_H, h.acol("heroBg"), 3)
    h.quad_args("heroChip", h.black(0.6), 4)
    h.t_at(h.head(22, h.c_white), "heroMapPos", arg="heroMap", layer=5)
    h.t(h.head(36, h.c_white), CS_IX, CS_Y + CS_HERO_H + 44.0, arg="sumTitle", layer=4)
    r0, r1 = CS_Y + CS_HERO_H + 74.0, CS_Y + CS_HERO_H + 236.0
    h.r(CS_IX, r0, CS_IW, 1.0, h.w(0.1), 4)
    h.r(CS_IX, r1, CS_IW, 1.0, h.w(0.1), 4)
    cw = (CS_IW - 12.0) / 2.0
    for i in range(4):
        cx = CS_IX + (i % 2) * (cw + 12.0)
        ry = r0 + 24.0 + (i // 2) * 78.0
        h.t(h.body(14, h.w(0.5)), cx, ry, arg="dt%d" % i, layer=4)
        h.t(h.body(20, h.c_white), cx, ry + 30.0, arg="dd%d" % i, layer=4)
    h.t(h.body(17, h.w(0.65)), CS_IX, r1 + 18.0, 0.0, 0.0, arg="sumDesc", layer=4)
    x, y, w, hh = CS_START
    h.t(h.body(16, h.acol("sumNoteCol")), CS_IX, y - 24.0, arg="sumNote", layer=4)
    h.r(x, y, w, hh, h.acol("startBg"), 3)
    h.t(h.head(32, h.acol("startTextCol")), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="startText", layer=4)
    add_hints(h)
    return h.save("fs_lobby_create")


CT_X, CT_R = 720.0, 1400.0
CT_W = CT_R - CT_X
CT_LABEL_Y = 184.0
CT_BOX_Y = 198.0
CT_ROW_H = 54.0
CT_ROWS = 12
CT_PAD = 22.0
CT_SW_W, CT_SW_H = 56.0, 30.0
CT_VAL_X = CT_R - CT_PAD - 20.0 - 50.0
CT_ARROW_L, CT_ARROW_R = CT_VAL_X - 64.0, CT_R - CT_PAD - 6.0
CT_PAGER_Y, CT_PAGER_S = CT_BOX_Y + CT_ROWS * CT_ROW_H + 16.0, 44.0
CT_NEXT_X = CT_R - CT_PAGER_S
CT_PREV_X = CT_NEXT_X - 8.0 - CT_PAGER_S


def ct_row_rect(i):
    return CT_X, CT_BOX_Y + i * CT_ROW_H, CT_W, CT_ROW_H


def ct_reset_rect():
    return CT_R - 200.0, CT_LABEL_Y - 16.0, 200.0, 32.0


def build_create_settings():
    h = ModsHud()
    h.t(h.body(14, h.w(0.5), True), CT_X, CT_LABEL_Y, arg="setLabel", layer=4)
    h.t(h.head(17, h.acol("resetCol")), CT_R, CT_LABEL_Y, 1.0, 0.5, arg="resetText", layer=4)
    h.r(CT_X, CT_BOX_Y, CT_W, CT_ROWS * CT_ROW_H, h.black(0.5), 2)
    h.frame(CT_X, CT_BOX_Y, CT_W, CT_ROWS * CT_ROW_H, h.w(0.08), 3)
    for i in range(CT_ROWS):
        x, y, w, hh = ct_row_rect(i)
        cy = y + hh / 2.0
        h.r(x + 1.0, y + 1.0, w - 2.0, hh - 2.0, h.acol("rowBg%d" % i), 3)
        if i < CT_ROWS - 1:
            h.r(x + 1.0, y + hh - 1.0, w - 2.0, 1.0, h.w(0.06), 4)
        h.t(h.body(19, h.w(0.88)), x + CT_PAD, cy, arg="sl%d" % i, layer=5)
        h.quad_args("sw%d" % i, h.acol("swBg%d" % i), 5)
        h.quad_args("kn%d" % i, h.acol("knCol%d" % i), 6)
        h.t(h.body(19, h.c_white, True), CT_VAL_X, cy, 0.5, 0.5, arg="sv%d" % i, layer=5)
        chevron_left(h, CT_ARROW_L, cy, h.acol("aL%d" % i), 5, w=7.0, hh=14.0)
        chevron_right(h, CT_ARROW_R, cy, h.acol("aR%d" % i), 5, w=7.0, hh=14.0)
    h.t(h.body(16, h.w(0.5)), CT_X, CT_PAGER_Y + CT_PAGER_S / 2.0, arg="setNote", layer=4)
    page_button(h, "prev", CT_PREV_X, CT_PAGER_Y, CT_PAGER_S, True)
    page_button(h, "next", CT_NEXT_X, CT_PAGER_Y, CT_PAGER_S, False)
    h.t(h.body(16, h.w(0.6)), CT_PREV_X - 14.0, CT_PAGER_Y + CT_PAGER_S / 2.0, 1.0, 0.5, arg="setPage", layer=4)
    return h.save("fs_lobby_create_settings")


# ---------------------------------------------------------------------------
# Credits (lobby tab)
# ---------------------------------------------------------------------------
CD_X, CD_W = 72.0, 620.0
CD_Y0, CD_STEP, CD_ROW_H = 184.0, 70.0, 64.0
CD_SLOTS = 10
CD_DX, CD_DY = 720.0, 184.0
CD_DW, CD_DH = X1 - 720.0, 996.0 - 184.0
CD_HERO_H = 260.0


def build_credits():
    h = ModsHud()
    for i in range(CD_SLOTS):
        h.quad_args("c%d" % i, h.acol("cBg%d" % i), 2)
        h.t_at(h.head(26, h.acol("cNameCol%d" % i), key="cn%d" % i), "cNamePos%d" % i, arg="cName%d" % i, layer=4)
        h.t_at(h.body(17, h.acol("cRoleCol%d" % i), key="cr%d" % i), "cRolePos%d" % i, 1.0, 0.5, arg="cRole%d" % i, layer=4)
        h.t_at(h.body(14, h.w(0.5), True), "cHeadPos%d" % i, arg="cHead%d" % i, layer=4)
    h.r(CD_DX, CD_DY, CD_DW, CD_DH, h.black(0.6), 2)
    h.frame(CD_DX, CD_DY, CD_DW, CD_DH, h.w(0.1), 3)
    h.r(CD_DX + 1.0, CD_DY + 1.0, CD_DW - 2.0, CD_HERO_H, h.acol("heroBg"), 3)
    h.t(h.head(96, h.w(0.9)), CD_DX + CD_DW / 2.0, CD_DY + 1.0 + CD_HERO_H / 2.0, 0.5, 0.5, arg="heroInit", layer=4)
    h.t(h.body(15, h.acol("roleCol"), True), CD_DX + 40.0, CD_DY + CD_HERO_H + 42.0, arg="dRole", layer=4)
    h.t(h.head(52, h.c_white), CD_DX + 40.0, CD_DY + CD_HERO_H + 86.0, arg="dName", layer=4)
    h.t(h.body(20, h.w(0.78)), CD_DX + 40.0, CD_DY + CD_HERO_H + 122.0, 0.0, 0.0, arg="dBody", layer=4)
    return h.save("fs_lobby_credits")


# ---------------------------------------------------------------------------
# Local match card (own menu)
# ---------------------------------------------------------------------------
LM_X, LM_Y, LM_W, LM_H = 640.0, 280.0, 640.0, 520.0
LM_PAD = 40.0
LM_IX = LM_X + LM_PAD
LM_STEPS = 3
LM_STEP_Y0, LM_STEP_H = 540.0, 36.0
LM_BAR_Y = 652.0
LM_BTN_Y, LM_BTN_W, LM_BTN_H = LM_Y + LM_H - LM_PAD - 54.0, 260.0, 54.0


def lm_buttons():
    return [(LM_IX, LM_BTN_Y, LM_BTN_W, LM_BTN_H), (LM_IX + LM_BTN_W + 12.0, LM_BTN_Y, LM_BTN_W, LM_BTN_H)]


def build_launch():
    h = ModsHud()
    h.r(LM_X, LM_Y, LM_W, LM_H, h.col(srgb('1b1d22')), 2)
    h.frame(LM_X, LM_Y, LM_W, LM_H, h.w(0.14), 3)
    h.r(LM_X, LM_Y, LM_W, 4.0, h.acol("barCol"), 4)
    h.t(h.body(17, h.acol("kickerCol"), True), LM_IX, LM_Y + 46.0, arg="kicker", layer=4)
    h.t(h.head(38, h.c_white), LM_IX, LM_Y + 90.0, arg="title", layer=4)
    h.t(h.body(19, h.w(0.75)), LM_IX, LM_Y + 120.0, 0.0, 0.0, arg="body", layer=4)
    for i in range(LM_STEPS):
        y = LM_STEP_Y0 + i * LM_STEP_H
        h.r(LM_IX, y - 6.0, 12.0, 12.0, h.acol("stepDot%d" % i), 4)
        h.t(h.body(20, h.acol("stepCol%d" % i), key="sc%d" % i), LM_IX + 28.0, y, arg="step%d" % i, layer=4)
        h.t(h.body(17, h.w(0.6)), LM_X + LM_W - LM_PAD, y, 1.0, 0.5, arg="stepNote%d" % i, layer=4)
    h.r(LM_IX, LM_BAR_Y, LM_W - 2.0 * LM_PAD, 6.0, h.acol("trackCol"), 4)
    h.quad_args("barFill", h.acol("fillCol"), 5)
    for i, (x, y, w, hh) in enumerate(lm_buttons()):
        h.r(x, y, w, hh, h.acol("b%dBg" % i), 4)
        h.t(h.head(22, h.acol("b%dTextCol" % i), key="lb%d" % i), x + w / 2.0, y + hh / 2.0, 0.5, 0.5, arg="b%dText" % i, layer=5)
    return h.save("fs_lobby_launch")


# ---------------------------------------------------------------------------
# .res / .menu output
# ---------------------------------------------------------------------------
def rui_ctl(name, rui, z, frame, visible=True):
    return ("\t%s\n\t{\n\t\tControlName\tRuiPanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tzpos\t%d\n\t\tvisible\t%d\n\t\tenabled\t1\n\t\tcursorPriority\t-1\n\t\trui\t\"%s\"\n"
            "\t\tpin_to_sibling\t%s\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, z, 1 if visible else 0, rui, frame))


def btn_ctl(name, rect, frame, z=50, visible=True):
    x, y, w, hh = rect
    return ("\t%s\n\t{\n\t\tControlName\tRuiButton\n\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tzpos\t%d\n\t\tvisible\t%d\n\t\tenabled\t1\n\t\trui\t\"ui/invisible.rpak\"\n"
            "\t\tsound_focus\t\"UI_Menu_Focus_Small\"\n\t\tsound_accept\t\"UI_Menu_Accept\"\n"
            "\t\tcursorVelocityModifier\t\"0.7\"\n"
            "\t\tpin_to_sibling\t%s\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, -_px(x), -_px(y), _px(w), _px(hh), z, 1 if visible else 0, frame))


def entry_ctl(name, rect, frame, maxchars, title, desc, font_h, z=70):
    x, y, w, hh = rect
    return ("\t%s\n\t{\n\t\tControlName\tTextEntry\n\t\tzpos\t%d\n"
            "\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tallowRightClickMenu\t0\n\t\tallowSpecialCharacters\t0\n\t\tunicode\t1\n"
            "\t\tvisible\t1\n\t\tenabled\t1\n\t\ttextHidden\t0\n\t\teditable\t1\n\t\tmaxchars\t%d\n"
            "\t\ttextAlignment\t\"west\"\n\t\truiFont\tDefaultRegularFont\n\t\truiFontHeight\t%d\n"
            "\t\truiMinFontHeight\t14\n\t\tbgcolor_override\t\"0 0 0 0\"\n\t\tpaintbackground\t0\n"
            "\t\tfgcolor_override\t\"255 255 255 255\"\n\t\tkeyboardTitle\t\"%s\"\n"
            "\t\tkeyboardDescription\t\"%s\"\n\t\tcursorPriority\t20\n"
            "\t\tpin_to_sibling\t%s\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, z, -_px(x), -_px(y), _px(w), _px(hh), maxchars, font_h, title, desc, frame))


def frame_ctl(name, ypos):
    return ("\t%s\n\t{\n\t\tControlName\tLabel\n\t\txpos\tc-960\n\t\typos\t%d\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tlabelText\t\"\"\n\t\tvisible\t1\n\t\tzpos\t0\n\t}\n\n" % (name, ypos))


def backdrop_ctl(color):
    return ("\tBackdropBlur\n\t{\n\t\tControlName\tRuiPanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
            "\t\tzpos\t0\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tscaleImage\t1\n\t\tcursorPriority\t-1\n"
            "\t\trui\t\"ui/screen_blur.rpak\"\n\t\tdrawColor\t\"255 255 255 255\"\n\t}\n\n"
            "\tBackdropCover\n\t{\n\t\tControlName\tImagePanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
            "\t\tzpos\t1\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tscaleImage\t1\n\t\timage\t\"vgui/HUD/white\"\n"
            "\t\tdrawColor\t\"" + "%d %d %d %d" % color + "\"\n\t}\n\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("-> %s" % path)


def panel_res(name, body):
    return ("resource/ui/menus/panels/%s\n{\n" % name
            + "\tDarkenBackground\n\t{\n\t\tControlName\tLabel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t%100\n\t\ttall\t%100\n"
              "\t\tlabelText\t\"\"\n\t\tbgcolor_override\t\"0 0 0 0\"\n\t\tvisible\t1\n\t\tpaintbackground\t1\n\t}\n\n"
            + backdrop_ctl(BACKDROP) + frame_ctl("Frame", -_px(PANEL_TOP)) + body + "}\n")


def menu_file(name, body, cover):
    inner = backdrop_ctl(cover) + frame_ctl("Frame", 0) + body
    inner = "\n".join(("\t" + l) if l else l for l in inner.split("\n"))
    return ("resource/ui/menus/%s\n{\n\tmenu\n\t{\n\t\tControlName\tFrame\n\t\txpos\t0\n\t\typos\t0\n\t\tzpos\t3\n"
            "\t\twide\tf0\n\t\ttall\tf0\n\t\tautoResize\t0\n\t\tpinCorner\t0\n\t\tvisible\t1\n\t\tenabled\t1\n"
            "\t\tPaintBackgroundType\t0\n\t\tinfocus_bgcolor_override\t\"0 0 0 0\"\n\t\toutoffocus_bgcolor_override\t\"0 0 0 0\"\n\n"
            % name + inner + "\t}\n}\n")


def build_files(resdir):
    # Play overlay: appended to the retail play.res between markers.
    body = frame_ctl("FsFrame", -_px(PANEL_TOP)) + rui_ctl("FsPlayRui", "ui/fs_lobby_play.rpak", 5, "FsFrame")
    body += btn_ctl("FsBtnNews", PL_NEWS, "FsFrame")
    body += btn_ctl("FsBtnMode", PL_MODE, "FsFrame")
    body += btn_ctl("FsBtnPlay", PL_PLAY, "FsFrame")
    body += btn_ctl("FsBtnBrowse", PL_BROWSE, "FsFrame")
    # The retail file mixes line endings; only the marked block is ever rewritten.
    play = os.path.join(resdir, "panels", "play.res")
    raw = open(play, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    raw = re.sub(r"(\r?\n)?[ \t]*// fs lobby begin.*?// fs lobby end[^\n]*\n", "", raw, flags=re.S)
    close = raw.rstrip().rfind("}")
    block = ("\t// fs lobby begin\n" + body + "\t// fs lobby end\n").replace("\n", nl)
    raw = raw[:close] + nl + block + raw[close:]
    with open(play, "wb") as f:
        f.write(raw.encode("utf-8"))
    print("-> %s (fs block)" % play)

    # Mode select
    body = rui_ctl("ModesRui", "ui/fs_lobby_modes.rpak", 5, "Frame") + rui_ctl("SideRui", "ui/fs_lobby_modes_side.rpak", 5, "Frame")
    for i, r in enumerate(ms_group_rects()):
        body += btn_ctl("BtnGroup%d" % i, r, "Frame")
    for i in range(MS_CARDS):
        body += btn_ctl("BtnCard%d" % i, ms_card_rect(i), "Frame")
    body += btn_ctl("BtnPrev", (MS_PREV_X, MS_PAGER_Y, MS_PAGER_S, MS_PAGER_S), "Frame")
    body += btn_ctl("BtnNext", (MS_NEXT_X, MS_PAGER_Y, MS_PAGER_S, MS_PAGER_S), "Frame")
    for i in range(MA_MAPS):
        body += btn_ctl("BtnMap%d" % i, ma_map_rect(i), "Frame")
    for key, (bx, by) in zip(("BtnMapPrev", "BtnMapNext"), ma_small_buttons(MA_MAP_LABEL_Y)):
        body += btn_ctl(key, (bx, by, MA_SMALL, MA_SMALL), "Frame")
    for key, (bx, by) in zip(("BtnSetPrev", "BtnSetNext"), ma_small_buttons(MA_SET_LABEL_Y)):
        body += btn_ctl(key, (bx, by, MA_SMALL, MA_SMALL), "Frame")
    for i in range(MA_SETS):
        x, y, w, hh = ma_set_rect(i)
        body += btn_ctl("BtnSetDown%d" % i, (MA_ARROW_L - 20.0, y, 40.0, hh), "Frame", z=55)
        body += btn_ctl("BtnSetUp%d" % i, (MA_VAL_X - 40.0, y, MA_ARROW_R + 20.0 - (MA_VAL_X - 40.0), hh), "Frame", z=54)
    back, go = ma_buttons()
    body += btn_ctl("BtnBack", back, "Frame")
    body += btn_ctl("BtnGo", go, "Frame")
    write_text(os.path.join(resdir, "fs_mode_select.menu"), menu_file("fs_mode_select.menu", body, (15, 16, 19, 246)))

    # Patch notes
    body = rui_ctl("NewsRui", "ui/fs_lobby_news.rpak", 5, "Frame")
    for i in range(NW_ENTRIES):
        body += btn_ctl("BtnEntry%d" % i, nw_entry_rect(i), "Frame")
    body += btn_ctl("BtnPrev", (NW_PREV_X, NW_FOOT_Y + 26.0, NW_PAGE_S, NW_PAGE_S), "Frame")
    body += btn_ctl("BtnNext", (NW_NEXT_X, NW_FOOT_Y + 26.0, NW_PAGE_S, NW_PAGE_S), "Frame")
    body += btn_ctl("BtnClose", NW_CLOSE, "Frame")
    write_text(os.path.join(resdir, "fs_news.menu"), menu_file("fs_news.menu", body, (10, 11, 13, 236)))

    # Local match card
    body = rui_ctl("LaunchRui", "ui/fs_lobby_launch.rpak", 5, "Frame")
    for i, r in enumerate(lm_buttons()):
        body += btn_ctl("BtnAct%d" % i, r, "Frame")
    write_text(os.path.join(resdir, "fs_local_match.menu"), menu_file("fs_local_match.menu", body, (10, 11, 13, 220)))

    # Servers
    body = rui_ctl("ServersRui", "ui/fs_lobby_servers.rpak", 5, "Frame") + rui_ctl("SideRui", "ui/fs_lobby_servers_side.rpak", 5, "Frame")
    body += entry_ctl("SearchEntry", (SV_SEARCH[0] + 46.0, SV_TOOL_Y, SV_SEARCH[2] - 54.0, SV_TOOL_H), "Frame", 48,
                      "Search servers", "Server name", 27)
    for i, (name, fx, fw) in enumerate(SV_FILTERS):
        body += btn_ctl("BtnFilter%d" % i, (fx, SV_TOOL_Y, fw, SV_TOOL_H), "Frame")
    body += btn_ctl("BtnHideEmpty", SV_HIDE, "Frame")
    body += btn_ctl("BtnRefresh", SV_REFRESH, "Frame")
    for i in range(SV_ROWS):
        body += btn_ctl("BtnRow%d" % i, sv_row_rect(i), "Frame")
    body += btn_ctl("BtnPrev", (SV_PREV_X, SV_PAGER_Y, SV_PAGER_S, SV_PAGER_S), "Frame")
    body += btn_ctl("BtnNext", (SV_NEXT_X, SV_PAGER_Y, SV_PAGER_S, SV_PAGER_S), "Frame")
    body += btn_ctl("BtnJoin", SD_BTN, "Frame")
    write_text(os.path.join(resdir, "panels", "lobby_servers.res"), panel_res("lobby_servers.res", body))

    # Create
    body = rui_ctl("CreateRui", "ui/fs_lobby_create.rpak", 5, "Frame") + rui_ctl("SettingsRui", "ui/fs_lobby_create_settings.rpak", 5, "Frame")
    body += btn_ctl("BtnMode", CR_MODE, "Frame")
    for i in range(CR_MAPS):
        body += btn_ctl("BtnMap%d" % i, cr_map_rect(i), "Frame")
    for key, (bx, by) in zip(("BtnMapPrev", "BtnMapNext"), cr_map_small()):
        body += btn_ctl(key, (bx, by, CR_SMALL, CR_SMALL), "Frame")
    for i in range(CR_VIS):
        body += btn_ctl("BtnVis%d" % i, cr_vis_rect(i), "Frame")
    body += btn_ctl("BtnReset", ct_reset_rect(), "Frame")
    for i in range(CT_ROWS):
        x, y, w, hh = ct_row_rect(i)
        body += btn_ctl("BtnSetDown%d" % i, (CT_ARROW_L - 26.0, y, 52.0, hh), "Frame", z=55)
        body += btn_ctl("BtnSetUp%d" % i, (CT_VAL_X - 38.0, y, CT_R - (CT_VAL_X - 38.0), hh), "Frame", z=54)
    body += btn_ctl("BtnSetPrev", (CT_PREV_X, CT_PAGER_Y, CT_PAGER_S, CT_PAGER_S), "Frame")
    body += btn_ctl("BtnSetNext", (CT_NEXT_X, CT_PAGER_Y, CT_PAGER_S, CT_PAGER_S), "Frame")
    body += btn_ctl("BtnStart", CS_START, "Frame")
    write_text(os.path.join(resdir, "panels", "create_match.res"), panel_res("create_match.res", body))

    # Credits
    body = rui_ctl("CreditsRui", "ui/fs_lobby_credits.rpak", 5, "Frame")
    for i in range(CD_SLOTS):
        body += btn_ctl("BtnCredit%d" % i, (CD_X, CD_Y0 + i * CD_STEP, CD_W, CD_ROW_H), "Frame")
    write_text(os.path.join(resdir, "panels", "credits.res"), panel_res("credits.res", body))


# ---------------------------------------------------------------------------
# Layout constants the scripts mirror
# ---------------------------------------------------------------------------
def layout_consts():
    return {
        "X0": X0, "X1": X1, "HINT_Y": HINT_Y, "HINTS": HINTS,
        "PL_NEWS_LINES": PL_NEWS_LINES, "PL_ASIDE_X": PL_ASIDE_X, "PL_ASIDE_W": PL_ASIDE_W,
        "PL_ROWS": PL_ROWS, "PL_ROW_H": PL_ROW_H, "PL_ROW_GAP": PL_ROW_GAP, "PL_BROWSE_Y": PL_BROWSE[1],
        "MS_CARDS": MS_CARDS, "MS_TILE_H": MS_TILE_H, "MS_CARD_W": MS_CARD_W, "MS_GROUPS": len(MS_GROUPS),
        "MA_MAPS": MA_MAPS, "MA_SETS": MA_SETS, "MA_IW": MA_IW,
        "NW_ENTRIES": NW_ENTRIES, "NW_SLOTS": NW_SLOTS, "NW_ROWS": NW_ROWS, "NW_ART_X": NW_ART_X,
        "NW_COL_W": NW_COL_W, "NW_COL_GAP": NW_COL_GAP, "NW_LINE_Y0": NW_LINE_Y0, "NW_LINE_H": NW_LINE_H,
        "NW_TITLE_Y": 238.0,
        "SV_ROWS": SV_ROWS, "SV_NAME_W": SV_NAME_W, "SV_COL_NAME": SV_COL_NAME, "SV_TOOL_Y": SV_TOOL_Y,
        "SV_TOOL_H": SV_TOOL_H,
        "SD_IX": SD_IX, "SD_IW": SD_IW, "SD_Y": SD_Y, "SD_HERO_H": SD_HERO_H, "SD_MODS": SD_MODS,
        "CR_MAPS": CR_MAPS, "CR_VIS": CR_VIS, "CS_IX": CS_IX, "CS_IW": CS_IW, "CS_Y": CS_Y, "CS_HERO_H": CS_HERO_H,
        "CT_ROWS": CT_ROWS, "CT_SW_W": CT_SW_W, "CT_SW_H": CT_SW_H, "CT_R": CT_R, "CT_PAD": CT_PAD,
        "CD_SLOTS": CD_SLOTS, "CD_X": CD_X, "CD_W": CD_W, "CD_Y0": CD_Y0, "CD_STEP": CD_STEP, "CD_ROW_H": CD_ROW_H,
        "LM_STEPS": LM_STEPS, "LM_IX": LM_IX, "LM_BAR_Y": LM_BAR_Y, "LM_BAR_W": LM_W - 2.0 * LM_PAD,
    }


def export_layout(path):
    from gen_fs_mods import ADV_BODY, ADV_BOLD, ADV_HEAD
    lines = ["// Generated by SERE tools/gen_fs_lobby.py; edit the generator, not this file.", ""]
    consts = layout_consts()
    consts.update({"ADV_BODY": ADV_BODY, "ADV_BOLD": ADV_BOLD, "ADV_HEAD": ADV_HEAD})
    for k in sorted(consts):
        v = consts[k]
        if isinstance(v, int):
            lines.append("global const int LOBL_%s = %d" % (k, v))
        else:
            lines.append("global const float LOBL_%s = %s" % (k, repr(float(round(v, 4)))))
    lines.append("")
    tables = {
        "SvRowY": [sv_row_rect(i)[1] for i in range(SV_ROWS)],
        "CtRowY": [ct_row_rect(i)[1] for i in range(CT_ROWS)],
        "MsCardX": [ms_card_rect(i)[0] for i in range(MS_CARDS)],
        "MsCardY": [ms_card_rect(i)[1] for i in range(MS_CARDS)],
    }
    for name in sorted(tables):
        lines.append("global function LobL_%s" % name)
    for name in sorted(tables):
        vals = ", ".join(repr(float(round(v, 4))) for v in tables[name])
        lines += ["", "float function LobL_%s( int i )" % name, "{",
                  "\tarray<float> v = [ %s ]" % vals, "\treturn v[ i ]", "}"]
    text = "\n".join(lines) + "\n"
    write_text(path, text)


NAMES = ["fs_lobby_play", "fs_lobby_modes", "fs_lobby_modes_side", "fs_lobby_news", "fs_lobby_servers",
         "fs_lobby_servers_side", "fs_lobby_create", "fs_lobby_create_settings", "fs_lobby_credits", "fs_lobby_launch"]


def defaults(name):
    import json
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


def build_all():
    for fn in (build_play, build_modes, build_modes_side, build_news, build_servers, build_servers_side,
               build_create, build_create_settings, build_credits, build_launch):
        fn()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--resdir", default=None)
    ap.add_argument("--layout", default=None)
    a = ap.parse_args()
    build_all()
    if a.resdir:
        build_files(a.resdir)
    if a.layout:
        export_layout(a.layout)
