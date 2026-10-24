"""Render the map editor browser RUIs in SERE with a realistic state and save PNGs.

Mirrors the arg math in scripts ui/menu_mapeditor_models.nut so a layout change
can be checked against the design canvas without launching the game.

  py -3 preview_fs_mapedit.py [browse|full] [outdir]
"""
import json
import os
import sys
import urllib.request

import gen_fs_mapedit as L
import sere_paths

BRIDGE = sere_paths.get('bridge')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rpc(method, params=None):
    from build_ui_fs import rpc as _rpc
    return _rpc(method, params)


def lin(hexcode, a=1.0):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return [c[0], c[1], c[2], a]


def px(x, y):
    return [x / 1920.0, y / 1080.0]


class Args(dict):
    def quad(self, p, x, y, w, h):
        self[p + "TL"] = px(x, y)
        self[p + "TR"] = px(x + w, y)
        self[p + "BL"] = px(x, y + h)

    def hide(self, p):
        for s in ("TL", "TR", "BL"):
            self[p + s] = [-2.0, -2.0]

    def outline(self, p, x, y, w, h, t=1.0):
        self.quad(p + "T", x, y, w, t)
        self.quad(p + "B", x, y + h - t, w, t)
        self.quad(p + "L", x, y, t, h)
        self.quad(p + "R", x + w - t, y, t, h)


def browser(mode):
    a = Args()
    full = mode == "full"
    x, y, w, h = (L.FULL_X, L.FULL_Y, L.FULL_W, L.FULL_H) if full else (L.PREV_X, L.PREV_Y, L.PREV_W, L.PREV_H)
    a.quad("pvBg", x, y, w, h)
    a.quad("pvFloor", x, y + h * 0.62, w, h * 0.38)
    a.quad("cam", x, y, w, h)
    a["pipSlot"] = -1
    a.quad("pvEdgeT", x, y, w, 1)
    a.quad("pvEdgeB", x, y + h - 1, w, 1)
    a.quad("pvEdgeL", x, y, 1, h)
    a.quad("pvEdgeR", x + w - 1, y, 1, h)
    arm, t, ins = 34.0, 2.0, 20.0
    corners = [(x + ins, y + ins), (x + w - ins, y + ins), (x + ins, y + h - ins), (x + w - ins, y + h - ins)]
    for i, (cx, cy) in enumerate(corners):
        right, bottom = i in (1, 3), i >= 2
        a.quad("br%d" % (i * 2), cx - arm if right else cx, cy - t if bottom else cy, arm, t)
        a.quad("br%d" % (i * 2 + 1), cx - t if right else cx, cy - arm if bottom else cy, t, arm)
    a["msgText"] = "PREVIEW RENDERS HERE"
    a["msgPos"] = px(x + w / 2, y + h / 2)
    a.quad("fitChip", x + 36, y + 34, 96, 24)
    a["fitChipColor"] = lin("58c7da")
    a["fitText"] = "AUTO-FIT"
    a["fitTextPos"] = px(x + 84, y + 46)
    a["scaleText"] = "0.82 PX/U  |  M"
    a["scalePos"] = px(x + 144, y + 46)
    for i, (k, v) in enumerate((("dimW", "W 30 u"), ("dimD", "D 30 u"), ("dimH", "H 44 u"))):
        a[k] = v
        a[k + "Pos"] = px(x + 36, y + 76 + i * 22)
    for i, (k, v) in enumerate((("yaw", "YAW 35 DEG"), ("pitch", "PITCH 20 DEG"), ("zoom", "ZOOM 100%"))):
        a[k + "Text"] = v
        a[k + "Pos"] = px(x + w - 36, y + 46 + i * 22)

    ox, oy = L.toolbar_origin(mode)
    tw, th = L.toolbar_width(), L.TOOL_H + L.TOOL_PAD * 2
    a.quad("tbBg", ox, oy, tw, th)
    a.quad("tbEdge", ox, oy - 1, tw, th + 2)
    a.quad("tbBg", ox, oy, tw, th)
    items, divs = L.toolbar_layout(mode)
    for i, (dx, dy) in enumerate(divs):
        a.quad("tbDiv%d" % i, dx, dy, 1, L.TOOL_H - 16)
    on = {"spin", "fit", "bounds"}
    for k, ix, iy, iw, ih in items:
        if k == "slider":
            a.quad("slTrack", ix, iy + ih / 2 - 2, iw, 4)
            a.quad("slFill", ix, iy + ih / 2 - 2, iw * 0.3, 4)
            a.quad("slKnob", ix + iw * 0.3 - 7, iy + ih / 2 - 7, 14, 14)
            continue
        a.quad("tb_" + k, ix + 1, iy + 1, iw - 2, ih - 2)
        a.quad("tbLine_" + k, ix, iy, iw, ih)
        a["tbPos_" + k] = px(ix + iw / 2, iy + ih / 2)
        if k == "full":
            a["tbFill_" + k] = lin("161a20")
            a["tbLine_" + k] = lin("f2703a")
            a["tbText_" + k] = lin("f2703a")
            a["fullLabel"] = "EXIT" if full else "FULL"
        elif k in on:
            a["tbFill_" + k] = lin("161a20")
            a["tbLine_" + k] = lin("58c7da")
            a["tbText_" + k] = lin("e9edf2")
        else:
            a["tbFill_" + k] = lin("161a20")
            a["tbLine_" + k] = lin("2c333d")
            a["tbText_" + k] = lin("c9d1db")

    a["fsColor"] = lin("e9edf2", 1.0 if full else 0.0)
    a["fsSubColor"] = lin("9aa6b4", 1.0 if full else 0.0)
    a["fsBtnColor"] = lin("161a20", 1.0 if full else 0.0)
    a["fsLineColor"] = lin("2c333d", 1.0 if full else 0.0)
    a["fsPlaceColor"] = lin("f2703a", 1.0 if full else 0.0)
    a["fsPlaceText"] = lin("0b0e12", 1.0 if full else 0.0)
    a["fsName"] = "bridge_structure_framework_128_01"
    a["fsPath"] = "mdl/district/bridge_structure_framework_128_01.rmdl"
    a["exitColor"] = lin("161a20", 1.0 if full else 0.0)
    a["exitLine"] = lin("2c333d", 1.0 if full else 0.0)
    a["exitText"] = lin("d4dbe3", 1.0 if full else 0.0)
    a["headerInfo"] = "INSPECT" if full else "86 MODELS  |  MP_RR_DISTRICT"
    a["headerInfoPos"] = px(1680 - 20 if full else 1880, 66)

    rows = ([("", "", "CAMERA"), ("MOUSE1", "Drag to orbit", ""), ("MOUSE3", "Drag to pan", ""), ("MWHEELUP", "Zoom", ""),
             ("R", "Reset / fit", ""), ("SPACE", "Auto spin", ""), ("", "", "VIEW"), ("B", "Bounds", ""),
             ("L", "Light rig", ""), ("", "", "MODEL"), ("A", "Prev", ""), ("D", "Next", ""), ("ENTER", "Place", ""),
             ("F", "Back to list", "")] if full else
            [("", "", "BROWSE"), ("W", "Select model", ""), ("Q", "Category", ""), ("TAB", "Build / Extra", ""),
             ("ENTER", "Place", ""), ("V", "Favorite", ""), ("1", "Quick slot 1-3", ""), ("", "", "PREVIEW"),
             ("MOUSE1", "Drag to rotate", ""), ("MWHEELUP", "Zoom", ""), ("SPACE", "Auto spin", ""),
             ("R", "Reset view", ""), ("F", "Fullscreen", ""), ("", "", "MENU"), ("ESCAPE", "Close", "")])
    for i in range(L.RAIL_ROWS):
        key, text, head = rows[i] if i < len(rows) else ("", "", "")
        a["hkKey%d" % i] = ("%" + key + "%") if key else ""
        a["hkText%d" % i] = text
        a["hkHead%d" % i] = head
        a["hkLine%d" % i] = lin("222831", 1.0 if head else 0.0)
    a["modeText"] = "INSPECT" if full else "BROWSE"
    a["modeColor"] = lin("58c7da" if full else "f2703a")
    a.hide("toastBg")
    a["toastText"] = ""
    a["toastColor"] = lin("f2703a", 0.0)
    a["toastTextColor"] = lin("0b0e12", 0.0)
    return a


CATS = [("District", 86), ("Levels terrain", 72), ("Divided moon", 65), ("Tropics", 46), ("Desertlands", 43),
        ("Olympus", 38), ("Foliage", 36), ("Canyonlands", 23), ("Imc base", 22), ("Domestic", 18), ("Signs", 16),
        ("Industrial", 16), ("Pipes", 14), ("Rocks", 13), ("Props", 11), ("Colony", 11), ("Tools", 12)]


def cats():
    a = Args()
    for i in range(2):
        sel = i == 0
        a["tabBg%d" % i] = lin("e9edf2", 1.0 if sel else 0.0)
        a["tabLine%d" % i] = lin("e9edf2" if sel else "2c333d")
        a["tabText%d" % i] = lin("0b0e12" if sel else "9aa6b4")
    for i in range(L.CAT_ROWS):
        has = i < len(CATS)
        sel = i == 0
        a["catBg%d" % i] = lin("f2703a" if sel else "141820", 1.0 if has else 0.0)
        a["catTextColor%d" % i] = lin("0b0e12" if sel else "d4dbe3")
        a["catCountColor%d" % i] = lin("0b0e12" if sel else "7f8a98")
        a["catText%d" % i] = CATS[i][0] if has else ""
        a["catCount%d" % i] = str(CATS[i][1]) if has else ""
    return a


MODELS = [("district_pizza_display_01", 56, 30, 64), ("angel_heights_sign_01", 640, 24, 180),
          ("bridge_structure_framework_128_01", 1024, 128, 384), ("bucket_chickenbique_01", 14, 14, 18),
          ("cabana_bar_drapes_01", 160, 40, 140), ("cabana_bar_monolith", 96, 96, 420),
          ("district_plant_bed_02", 128, 64, 28), ("district_planter_128x128_24_squared_a", 128, 128, 24),
          ("broken_glass_decal_01", 64, 64, 1), ("bucket_chickenbique_02", 14, 14, 18),
          ("cabana_bar_drapes_02", 160, 40, 140), ("district_pizza_sign_01", 90, 8, 60), ("district_bench_01", 96, 30, 36)]


def size_class(d):
    r = (d[0] ** 2 + d[1] ** 2 + d[2] ** 2) ** 0.5
    return "S" if r < 48 else "M" if r < 192 else "L" if r < 640 else "XL"


def models():
    a = Args()
    a["searchLine"] = lin("2c333d")
    a["searchHint"] = "barrel, sign, rock..."
    for key, label, x, y, w, h in L.filter_layout():
        sel = key == "all"
        a["fBg_" + key] = lin("e9edf2", 1.0 if sel else 0.0)
        a["fLine_" + key] = lin("e9edf2" if sel else "2c333d")
        a["fText_" + key] = lin("0b0e12" if sel else "9aa6b4")
    a["listTitle"] = "District"
    a["listCount"] = "86 shown"
    sel_row = 2
    for i in range(L.MOD_ROWS):
        y = L.MOD_ROW_Y0 + i * L.MOD_ROW_STEP
        x0 = L.MOD_X + 14.0
        name, w, d, h = MODELS[i]
        sel = i == sel_row
        a["rowBg%d" % i] = lin("1f2630" if sel else "141820")
        big = max(w, d, h)
        gw = max(4.0, 30.0 * max(w, d) / big)
        gh = max(4.0, 30.0 * h / big)
        a.quad("glyphOut%d" % i, x0 + 29 - gw / 2, y + 44 - gh, gw, gh)
        a.quad("glyphIn%d" % i, x0 + 29 - gw / 2 + 1.5, y + 44 - gh + 1.5, gw - 3, gh - 3)
        a["glyphColor%d" % i] = lin("f2703a" if sel else "58c7da")
        a["rowName%d" % i] = name if len(name) <= 30 else name[:28] + ".."
        a["rowDims%d" % i] = "%d x %d x %d u" % (w, d, h)
        cls = size_class((w, d, h))
        cw = 14 + 10 * len(cls)
        cx = L.MOD_X + L.MOD_W - 50 - cw
        a.quad("clsOut%d" % i, cx, y + 17, cw, 22)
        a.quad("clsIn%d" % i, cx + 1, y + 18, cw - 2, 20)
        a["clsPos%d" % i] = px(cx + cw / 2, y + 28)
        a["rowClass%d" % i] = cls
        a["rowFav%d" % i] = "*" if i in (0, 5) else ""
    y = L.MOD_ROW_Y0 + sel_row * L.MOD_ROW_STEP
    a.outline("selLine", L.MOD_X + 14.0, y, L.MOD_W - 28.0, L.MOD_ROW_H)
    return a


def info():
    a = Args()
    a["selName"] = "bridge_structure_framework_128_01"
    a["selPath"] = "mdl/district/bridge_structure_framework_128_01.rmdl"
    x = L.INFO_X + 22.0
    for i, t in enumerate(("District", "1024 x 128 x 384 u", "Solid")):
        w = 22 + 8.2 * len(t)
        a.quad("chip%d" % i, x, L.INFO_Y + 92, w, 28)
        a["chipText%d" % i] = t
        a["chipPos%d" % i] = px(x + w / 2, L.INFO_Y + 106)
        x += w + 8
    a["favLabel"] = "Favorite"
    labels = ["Auto-fit every model", "Auto spin", "Keep angle between models", "Open previews fullscreen"]
    ons = [True, True, True, False]
    for i, (sx, sy, sw, sh) in enumerate(L.setting_rows()):
        a["setText%d" % i] = labels[i]
        a["setTrack%d" % i] = lin("58c7da" if ons[i] else "3a4450")
        tx = sx + sw - 44
        a.quad("setKnob%d" % i, tx + (23 if ons[i] else 3), sy + sh / 2 - 9, 18, 18)
    return a


def shoot(name, args, out):
    graph = json.load(open(os.path.join(ROOT, "examples", name, name + ".json"), encoding="utf-8"))
    rpc("graph.set", {"graph": graph})
    rpc("args.set", {"args": args})
    png = os.path.join(out, name + ".png")
    rpc("preview.png", {"path": png})
    print(png)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "browse"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "work", "me_preview")
    os.makedirs(out, exist_ok=True)
    shoot("fs_me_browser", browser(mode), out)
    if mode == "browse":
        shoot("fs_me_cats", cats(), out)
        shoot("fs_me_models", models(), out)
        shoot("fs_me_info", info(), out)
