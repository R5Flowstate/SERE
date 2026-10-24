"""Lab > Collection: every piece of custom content the installed mods register.

Two 1920x1080 RUIs share one layout so lab_collection.res can place its hit
buttons exactly over what they draw:

  fs_lab_coll       backdrop blur with the preview stage left clear, category
                    and source rails, search and sort, the selected item card
  fs_lab_coll_grid  the item grid (text tiles) and its pager

The preview stage stays clear because the client renders the selected item's
model into the live view behind the menu. ui/panel_lab_collection.nut writes
every colour and string.

  py -3 gen_fs_lab_coll.py [--res <lab_collection.res>] [--layout <lab_coll_layout.nut>]
"""

import argparse
import json
import os

from gen_fs_mods import ModsHud, srgb, CANVAS_W, CANVAS_H

TOP, BOTTOM = 150.0, 1000.0
# the sub panel sits 48 px below the screen top (lab.res pins every tab at ypos -48)
PANEL_TOP = 48.0

RAIL_X, RAIL_W = 154.0, 236.0
CAT_LABEL_Y = TOP + 12.0
CAT_ROW_Y0, CAT_ROW_H, CAT_ROW_STEP = TOP + 36.0, 44.0, 48.0
CAT_ROWS = 6
SRC_LABEL_Y = CAT_ROW_Y0 + CAT_ROWS * CAT_ROW_STEP + 22.0
SRC_ROW_Y0, SRC_ROW_H, SRC_ROW_STEP = SRC_LABEL_Y + 26.0, 38.0, 42.0
SRC_ROWS = 11
SRC_PAGE_W = 30.0

GRID_X, GRID_W = 414.0, 812.0
TOOL_Y, TOOL_H = TOP, 44.0
SEARCH_W = 440.0
SORT_X, SORT_W = GRID_X + SEARCH_W + 12.0, 200.0
TILE_COLS, TILE_ROWS = 3, 13
TILES = TILE_COLS * TILE_ROWS
TILE_GAP = 8.0
TILE_W = (GRID_W - TILE_GAP * (TILE_COLS - 1)) / TILE_COLS
TILE_Y0, TILE_H, TILE_STEP = TOP + 60.0, 48.0, 54.0
PAGER_Y, PAGER_H = TILE_Y0 + TILE_ROWS * TILE_STEP + 14.0, 44.0
PAGE_BTN = 44.0
PAGE_NEXT_X = GRID_X + GRID_W - PAGE_BTN
PAGE_PREV_X = PAGE_NEXT_X - 8.0 - PAGE_BTN

ASIDE_X, ASIDE_W = 1250.0, 556.0
ASIDE_PAD = 24.0
ASIDE_IX, ASIDE_IW = ASIDE_X + ASIDE_PAD, ASIDE_W - 2.0 * ASIDE_PAD
STAGE_Y, STAGE_H = TOP, 400.0
CARD_Y = STAGE_Y + STAGE_H + 8.0
NAME_Y = CARD_Y + 34.0
INFO_Y = NAME_Y + 34.0
DESC_Y = INFO_Y + 22.0
OPT_LABEL_Y = DESC_Y + 150.0
OPT_Y, OPT_H = OPT_LABEL_Y + 14.0, 46.0
OPT_ARROW = 46.0
STATUS_Y = OPT_Y + OPT_H + 24.0
ACT_Y, ACT_H = STATUS_Y + 22.0, 56.0
CARD_H = ACT_Y + ACT_H + ASIDE_PAD - CARD_Y
REMOVE_W = 150.0

DOT = 8.0
# a row's new dot sits left of its count
ROW_DOT_X = RAIL_X + RAIL_W - 62.0

TEXT = srgb('eef0f2')
INK = srgb('0e0f11')

# ultrawide shows the world past the 1920 canvas; the backdrop bands run past it
FAR = 1920.0


class CollHud(ModsHud):
    def band(self, x, y, w, h, tint):
        self.r(x, y, w, h, self.g.color((1.0, 1.0, 1.0), 1.0), 0, art=self.blur)
        self.r(x, y, w, h, tint, 1)


def build_frame():
    h = CollHud()
    tint = h.acol("backdrop")
    stage_r = ASIDE_X + ASIDE_W
    h.band(-FAR, -FAR, CANVAS_W + 2.0 * FAR, FAR + STAGE_Y, tint)
    h.band(-FAR, STAGE_Y, FAR + ASIDE_X, STAGE_H, tint)
    h.band(stage_r, STAGE_Y, CANVAS_W + FAR - stage_r, STAGE_H, tint)
    h.band(-FAR, STAGE_Y + STAGE_H, CANVAS_W + 2.0 * FAR, CANVAS_H + FAR - STAGE_Y - STAGE_H, tint)
    h.frame(ASIDE_X, STAGE_Y, ASIDE_W, STAGE_H, h.acol("stageEdge"), 2)
    h.t(h.body(15, h.w(0.55)), ASIDE_X + 14.0, STAGE_Y + STAGE_H - 18.0, arg="stageHint", layer=3)
    h.t(h.body(18, h.w(0.7), True), ASIDE_X + ASIDE_W / 2.0, STAGE_Y + STAGE_H / 2.0, 0.5, 0.5, arg="stageMsg", layer=3)

    # rails
    caps = h.body(14, h.w(0.55), True)
    h.t(caps, RAIL_X, CAT_LABEL_Y, arg="catTitle", layer=4)
    h.r(RAIL_X, CAT_LABEL_Y + 16.0, RAIL_W, 1.0, h.w(0.14), 3)
    for i in range(CAT_ROWS):
        y = CAT_ROW_Y0 + i * CAT_ROW_STEP
        h.r(RAIL_X, y, RAIL_W, CAT_ROW_H, h.acol("catBg%d" % i), 2)
        h.r(RAIL_X, y + CAT_ROW_H - 2.0, RAIL_W, 2.0, h.acol("catLine%d" % i), 3)
        h.t(h.body(19, h.acol("catText%d" % i), key="ct%d" % i), RAIL_X + 14.0, y + CAT_ROW_H / 2.0, arg="catLabel%d" % i, layer=4)
        h.t(h.body(16, h.acol("catCount%d" % i), True, key="cc%d" % i), RAIL_X + RAIL_W - 14.0, y + CAT_ROW_H / 2.0, 1.0, 0.5,
            arg="catNum%d" % i, layer=4)
        h.r(ROW_DOT_X, y + (CAT_ROW_H - DOT) / 2.0, DOT, DOT, h.acol("catDot%d" % i), 5, art=h.circle)

    h.t(caps, RAIL_X, SRC_LABEL_Y, arg="srcTitle", layer=4)
    h.r(RAIL_X, SRC_LABEL_Y + 16.0, RAIL_W, 1.0, h.w(0.14), 3)
    for key, x in (("srcPrev", RAIL_X + RAIL_W - 2.0 * SRC_PAGE_W - 4.0), ("srcNext", RAIL_X + RAIL_W - SRC_PAGE_W)):
        y = SRC_LABEL_Y - SRC_PAGE_W / 2.0
        h.r(x, y, SRC_PAGE_W, SRC_PAGE_W, h.acol(key + "Bg"), 3)
        h.chevron(x + SRC_PAGE_W / 2.0, y + SRC_PAGE_W / 2.0, key == "srcPrev", h.acol(key + "Glyph"), 4, w=12.0, h=7.0)
    for i in range(SRC_ROWS):
        y = SRC_ROW_Y0 + i * SRC_ROW_STEP
        h.r(RAIL_X, y, RAIL_W, SRC_ROW_H, h.acol("srcBg%d" % i), 2)
        h.t(h.body(17, h.acol("srcText%d" % i), key="st%d" % i), RAIL_X + 14.0, y + SRC_ROW_H / 2.0, arg="srcLabel%d" % i, layer=4)
        h.t(h.body(15, h.w(0.5)), RAIL_X + RAIL_W - 14.0, y + SRC_ROW_H / 2.0, 1.0, 0.5, arg="srcNum%d" % i, layer=4)
        h.r(ROW_DOT_X, y + (SRC_ROW_H - DOT) / 2.0, DOT, DOT, h.acol("srcDot%d" % i), 5, art=h.circle)

    # toolbar
    h.r(GRID_X, TOOL_Y, SEARCH_W, TOOL_H, h.acol("searchBg"), 2)
    h.frame(GRID_X, TOOL_Y, SEARCH_W, TOOL_H, h.acol("searchEdge"), 3)
    h.magnifier(GRID_X + 16.0, TOOL_Y + 12.0, h.acol("searchIcon"), h.col(srgb('101114')), 4)
    h.t(h.body(19, h.acol("searchTextCol")), GRID_X + 48.0, TOOL_Y + TOOL_H / 2.0, arg="searchText", layer=4)
    h.r(SORT_X, TOOL_Y, SORT_W, TOOL_H, h.acol("sortBg"), 2)
    h.frame(SORT_X, TOOL_Y, SORT_W, TOOL_H, h.acol("sortEdge"), 3)
    h.t(h.body(18, h.acol("sortGlyph")), SORT_X + 16.0, TOOL_Y + TOOL_H / 2.0, literal="<", layer=4)
    h.t(h.body(18, h.acol("sortGlyph")), SORT_X + SORT_W - 16.0, TOOL_Y + TOOL_H / 2.0, 1.0, 0.5, literal=">", layer=4)
    h.t(h.body(18, h.w(0.88)), SORT_X + SORT_W / 2.0, TOOL_Y + TOOL_H / 2.0, 0.5, 0.5, arg="sortText", layer=4)
    h.t(h.body(17, h.w(0.6)), GRID_X + GRID_W, TOOL_Y + TOOL_H / 2.0, 1.0, 0.5, arg="countText", layer=4)

    # selected item card
    h.r(ASIDE_X, CARD_Y, ASIDE_W, CARD_H, h.black(0.42), 2)
    h.t(h.head(32, h.c_white), ASIDE_IX, NAME_Y, arg="dtName", layer=4)
    h.t(h.body(17, h.w(0.6)), ASIDE_IX, INFO_Y, arg="dtInfo", layer=4)
    h.t(h.body(18, h.w(0.8)), ASIDE_IX, DESC_Y, 0.0, 0.0, arg="dtDesc", layer=4)
    h.t(h.body(14, h.w(0.55), True), ASIDE_IX, OPT_LABEL_Y, arg="optTitle", layer=4)
    h.quad_args("optBox", h.acol("optBg"), 3)
    h.quad_args("optLeft", h.acol("optLeftBg"), 4)
    h.quad_args("optRight", h.acol("optRightBg"), 4)
    h.t_at(h.body(20, h.acol("optGlyph")), "optLeftPos", 0.5, 0.5, arg="optLeftText", layer=5)
    h.t_at(h.body(20, h.acol("optGlyph")), "optRightPos", 0.5, 0.5, arg="optRightText", layer=5)
    h.t(h.body(19, h.c_white, True), ASIDE_IX + ASIDE_IW / 2.0, OPT_Y + OPT_H / 2.0, 0.5, 0.5, arg="optValue", layer=5)
    h.t(h.body(17, h.acol("statusCol")), ASIDE_IX, STATUS_Y, arg="statusText", layer=4)
    h.quad_args("act", h.acol("actBg"), 3)
    h.t_at(h.head(24, h.acol("actTextCol")), "actPos", 0.5, 0.5, arg="actText", layer=4)
    h.quad_args("rem", h.acol("remBg"), 3)
    h.t_at(h.head(20, h.acol("remTextCol")), "remPos", 0.5, 0.5, arg="remText", layer=4)
    return h.save("fs_lab_coll")


def tile_rect(i):
    c, r = i % TILE_COLS, i // TILE_COLS
    return GRID_X + c * (TILE_W + TILE_GAP), TILE_Y0 + r * TILE_STEP, TILE_W, TILE_H


def build_grid():
    h = CollHud()
    for i in range(TILES):
        x, y, w, hh = tile_rect(i)
        h.r(x, y, w, hh, h.acol("tileBg%d" % i), 2)
        h.r(x, y + hh - 2.0, w, 2.0, h.acol("tileLine%d" % i), 3)
        h.t(h.body(18, h.acol("tileText%d" % i), key="tt%d" % i), x + 14.0, y + hh / 2.0, arg="tileName%d" % i, layer=4)
        h.r(x + w - 14.0 - DOT, y + (hh - DOT) / 2.0, DOT, DOT, h.acol("tileDot%d" % i), 5, art=h.circle)
    h.t(h.body(17, h.w(0.6)), GRID_X, PAGER_Y + PAGER_H / 2.0, arg="emptyText", layer=4)
    h.t(h.body(17, h.w(0.75)), PAGE_PREV_X - 16.0, PAGER_Y + PAGER_H / 2.0, 1.0, 0.5, arg="pageText", layer=4)
    for key, x in (("prev", PAGE_PREV_X), ("next", PAGE_NEXT_X)):
        h.r(x, PAGER_Y, PAGE_BTN, PAGE_BTN, h.acol(key + "Bg"), 2)
        h.t(h.body(22, h.acol(key + "Glyph"), key=key), x + PAGE_BTN / 2.0, PAGER_Y + PAGE_BTN / 2.0, 0.5, 0.5,
            literal="<" if key == "prev" else ">", layer=4)
    return h.save("fs_lab_coll_grid")


# ---------------------------------------------------------------------------
# lab_collection.res: the two RUIs plus invisible hit buttons over them.
# ---------------------------------------------------------------------------
def _px(v):
    return int(round(v))


def res_frame():
    return ("\tFrame\n\t{\n\t\tControlName\tLabel\n\t\txpos\tc-960\n\t\typos\t%d\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tlabelText\t\"\"\n\t\tvisible\t1\n\t\tzpos\t0\n\t}\n\n" % -_px(PANEL_TOP))


def res_rui(name, rui, z):
    return ("\t%s\n\t{\n\t\tControlName\tRuiPanel\n\t\txpos\t0\n\t\typos\t0\n\t\twide\t1920\n\t\ttall\t1080\n"
            "\t\tzpos\t%d\n\t\tvisible\t1\n\t\tenabled\t1\n\t\tcursorPriority\t-1\n\t\trui\t\"%s\"\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, z, rui))


def res_button(name, x, y, w, hh, z=50):
    return ("\t%s\n\t{\n\t\tControlName\tRuiButton\n\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tzpos\t%d\n\t\tvisible\t1\n\t\tenabled\t1\n\t\trui\t\"ui/invisible.rpak\"\n"
            "\t\tsound_focus\t\"UI_Menu_Focus_Small\"\n\t\tsound_accept\t\"UI_Menu_Accept\"\n"
            "\t\tcursorVelocityModifier\t\"0.7\"\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, -_px(x), -_px(y), _px(w), _px(hh), z))


def res_entry(name, x, y, w, hh):
    # the RUI draws the typed text; the entry's own glyphs do not show over RUI menus
    return ("\t%s\n\t{\n\t\tControlName\tTextEntry\n\t\tzpos\t70\n"
            "\t\txpos\t%d\n\t\typos\t%d\n\t\twide\t%d\n\t\ttall\t%d\n"
            "\t\tallowRightClickMenu\t0\n\t\tallowSpecialCharacters\t0\n\t\tunicode\t1\n"
            "\t\tvisible\t1\n\t\tenabled\t1\n\t\ttextHidden\t0\n\t\teditable\t1\n\t\tmaxchars\t32\n"
            "\t\ttextAlignment\t\"west\"\n\t\truiFont\tDefaultRegularFont\n\t\truiFontHeight\t25\n"
            "\t\truiMinFontHeight\t14\n\t\tbgcolor_override\t\"0 0 0 0\"\n\t\tpaintbackground\t0\n"
            "\t\tfgcolor_override\t\"255 255 255 0\"\n\t\tkeyboardTitle\t\"Search\"\n"
            "\t\tkeyboardDescription\t\"Item or mod name\"\n\t\tcursorPriority\t20\n"
            "\t\tpin_to_sibling\tFrame\n\t\tpin_corner_to_sibling\tTOP_LEFT\n\t\tpin_to_sibling_corner\tTOP_LEFT\n\t}\n\n"
            % (name, -_px(x), -_px(y), _px(w), _px(hh)))


def opt_arrows():
    return ((ASIDE_IX, OPT_Y, OPT_ARROW, OPT_H), (ASIDE_IX + ASIDE_IW - OPT_ARROW, OPT_Y, OPT_ARROW, OPT_H))


def build_res(path):
    out = ["resource/ui/menus/panels/lab_collection.res\n{\n"]
    out.append(res_frame())
    out.append(res_rui("FrameRui", "ui/fs_lab_coll.rpak", 2))
    out.append(res_rui("GridRui", "ui/fs_lab_coll_grid.rpak", 3))
    for i in range(CAT_ROWS):
        out.append(res_button("BtnCat%d" % i, RAIL_X, CAT_ROW_Y0 + i * CAT_ROW_STEP, RAIL_W, CAT_ROW_H))
    out.append(res_button("BtnSrcPrev", RAIL_X + RAIL_W - 2.0 * SRC_PAGE_W - 4.0, SRC_LABEL_Y - SRC_PAGE_W / 2.0, SRC_PAGE_W, SRC_PAGE_W))
    out.append(res_button("BtnSrcNext", RAIL_X + RAIL_W - SRC_PAGE_W, SRC_LABEL_Y - SRC_PAGE_W / 2.0, SRC_PAGE_W, SRC_PAGE_W))
    for i in range(SRC_ROWS):
        out.append(res_button("BtnSrc%d" % i, RAIL_X, SRC_ROW_Y0 + i * SRC_ROW_STEP, RAIL_W, SRC_ROW_H))
    out.append(res_entry("SearchEntry", GRID_X + 46.0, TOOL_Y, SEARCH_W - 54.0, TOOL_H))
    out.append(res_button("BtnSort", SORT_X, TOOL_Y, SORT_W, TOOL_H))
    for i in range(TILES):
        out.append(res_button("BtnTile%d" % i, *tile_rect(i)))
    out.append(res_button("BtnPrev", PAGE_PREV_X, PAGER_Y, PAGE_BTN, PAGE_BTN))
    out.append(res_button("BtnNext", PAGE_NEXT_X, PAGER_Y, PAGE_BTN, PAGE_BTN))
    out.append(res_button("BtnStage", ASIDE_X, STAGE_Y, ASIDE_W, STAGE_H, z=40))
    left, right = opt_arrows()
    out.append(res_button("BtnOptLeft", *left))
    out.append(res_button("BtnOptRight", *right))
    out.append(res_button("BtnAction", ASIDE_IX, ACT_Y, ASIDE_IW, ACT_H))
    out.append(res_button("BtnRemove", ASIDE_IX + ASIDE_IW - REMOVE_W, ACT_Y, REMOVE_W, ACT_H, z=55))
    out.append("}\n")
    with open(path, "wb") as f:
        f.write("".join(out).replace("\n", "\r\n").encode("ascii"))
    print("res -> %s" % path)


def layout_consts():
    return {
        "CAT_ROWS": CAT_ROWS, "SRC_ROWS": SRC_ROWS, "TILES": TILES, "TILE_COLS": TILE_COLS,
        "TILE_W": TILE_W, "ASIDE_IX": ASIDE_IX, "ASIDE_IW": ASIDE_IW,
        "OPT_Y": OPT_Y, "OPT_H": OPT_H, "OPT_ARROW": OPT_ARROW,
        "ACT_Y": ACT_Y, "ACT_H": ACT_H, "REMOVE_W": REMOVE_W,
        "STAGE_X": ASIDE_X, "STAGE_Y": STAGE_Y, "STAGE_W": ASIDE_W, "STAGE_H": STAGE_H,
    }


def export_layout(path):
    lines = ["// Generated by SERE tools/gen_fs_lab_coll.py; edit the generator, not this file.", ""]
    consts = layout_consts()
    for k in sorted(consts):
        v = consts[k]
        if isinstance(v, int):
            lines.append("global const int LABCL_%s = %d" % (k, v))
        else:
            lines.append("global const float LABCL_%s = %s" % (k, repr(float(round(v, 4)))))
    text = "\n".join(lines) + "\n"
    with open(path, "wb") as f:
        f.write(text.replace("\n", "\r\n").encode("ascii"))
    print("layout -> %s" % path)


NAMES = ["fs_lab_coll", "fs_lab_coll_grid"]


def defaults(name):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


def build_all():
    build_frame()
    build_grid()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", default=None)
    ap.add_argument("--layout", default=None)
    a = ap.parse_args()
    build_all()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "examples", "fs_lab_coll")
    build_res(a.res or os.path.join(out_dir, "lab_collection.res"))
    export_layout(a.layout or os.path.join(out_dir, "lab_coll_layout.nut"))
