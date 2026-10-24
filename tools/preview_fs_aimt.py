"""Render the Aim Trainer 2.0 RUIs in SERE with a realistic state and composite them.

Mirrors the arg math in scripts ui/menu_aimt.nut so a layout change can be
checked against the design canvas without launching the game. Loadscreen art
is composited underneath from local PNGs because SERE does not load map paks.

  py -3 preview_fs_aimt.py <screen> <outdir> [bgpng]
  screens: play playlists stats settings editor results pause hud dialog
"""
import base64
import io
import json
import math
import os
import sys

from PIL import Image

import gen_fs_aimt as L
from build_ui_fs import rpc, ensure_sere

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lin(hexcode, a=1.0):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return [c[0], c[1], c[2], a]


def white(a):
    return [1.0, 1.0, 1.0, a]


CLEAR = [0.0, 0.0, 0.0, 0.0]
ACCENT = "da292a"
GOLD = "f5c518"
DISC = {"CLICKING": "f08a2c", "TRACKING": "4c8df0", "SWITCHING": "a57af0", "REACTIVE": "3fbf83", "APEX": "f05252"}
DIFF = ["3fbf83", "4c8df0", "f5c518", "f08a2c", "f05252"]


def pt(x, y):
    return [x / 1600.0, y / 900.0]


class Args(dict):
    def quad(self, p, x, y, w, h):
        self[p + "TL"] = pt(x, y)
        self[p + "TR"] = pt(x + w, y)
        self[p + "BL"] = pt(x, y + h)

    def hide(self, p):
        for s in ("TL", "TR", "BL"):
            self[p + s] = [-2.0, -2.0]

    def seg(self, p, x0, y0, x1, y1, t=2.5):
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * t / 2.0, dx / ln * t / 2.0
        self[p + "TL"] = pt(x0 + nx, y0 + ny)
        self[p + "TR"] = pt(x1 + nx, y1 + ny)
        self[p + "BL"] = pt(x0 - nx, y0 - ny)


def render(name, args):
    graph = json.load(open(os.path.join(ROOT, "examples", name, name + ".json"), encoding="utf-8"))
    rpc("graph.set", {"graph": graph})
    defaults = L.defaults(name)
    merged = dict(defaults)
    merged.update(args)
    rpc("args.set", {"args": merged})
    png = base64.b64decode(rpc("preview.png", {})["png_base64"])
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    # the preview canvas is opaque grey; key it out so layers composite
    px = im.load()
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b, al = px[x, y]
            if r == 26 and g == 26 and b == 26:
                px[x, y] = (0, 0, 0, 0)
    return im


def shell(active_tab, bg_alpha):
    a = Args()
    for i in range(L.N_BG):
        a["bgImg%d" % i] = "white"
        a["bgCol%d" % i] = CLEAR
    for i in range(len(L.TABS)):
        on = i == active_tab
        a["tabBg%d" % i] = lin(ACCENT, 0.22) if on else CLEAR
        a["tabLine%d" % i] = lin(ACCENT) if on else CLEAR
        a["tabText%d" % i] = white(1.0) if on else (lin("7d889a") if i == 3 else lin("a9b3c2"))
    a["soonBg"] = white(0.10)
    a["soonTextCol"] = lin("a9b3c2")
    a.hide("toast")
    a["toastBg"] = CLEAR
    a["toastText"] = CLEAR
    a["toastMsg"] = ""
    a["toastPos"] = [-2.0, -2.0]
    return a


ROWS = [
    ("1wall6 small", "cafe", 2, "clicking, static, wall", "CLICKING", True),
    ("tile frenzy", "cafe", 3, "clicking, grid, frenzy", "CLICKING", True),
    ("flick static long", "cafe", 3, "flick, static, long", "CLICKING", False),
    ("1wall6 tracking smooth", "cafe", 2, "tracking, smooth", "TRACKING", True),
    ("strafe tracking", "cafe", 3, "strafe, tracking, mbs", "TRACKING", False),
    ("popcorn", "cafe", 3, "bounce, popcorn", "TRACKING", False),
    ("multiball bounce", "cafe", 3, "bounce, multiball, damage", "TRACKING", False),
    ("target switch 3 dummies", "cafe", 2, "switch, dummy, strafe", "SWITCHING", True),
    ("reactive legend", "cafe", 4, "legend, strafe, reactive", "REACTIVE", False),
    ("close strafes", "cafe", 4, "strafe, close, hard", "REACTIVE", False),
]


def play_args():
    a = Args()
    for i, name in enumerate(L.DISC_ORDER):
        on = i == 0
        a["dRing%d" % i] = white(0.18) if on else lin("0a101e", 0.6)
        a["dBg%d" % i] = lin("0a101e", 0.95) if on else lin("0a101e", 0.6)
        a["dLine%d" % i] = lin(ACCENT) if on else CLEAR
        a["dText%d" % i] = white(1.0) if on else lin("c7cfdb")
        a["dCount%d" % i] = str([10, 3, 4, 1, 2, 0][i])
    a["searchLine"] = white(0.10)
    a["searchHint"] = "Search name, author, tag"
    for i in range(4):
        a["srcBg%d" % i] = lin("0a101e", 0.7)
        a["srcBox%d" % i] = lin(ACCENT)
        a["srcFill%d" % i] = lin(ACCENT)
        a["srcText%d" % i] = white(1.0) if i < 2 else lin("a9b3c2")
        a["srcCount%d" % i] = str([10, 0, 0, 0][i])
    for i in range(5):
        a["diffBg%d" % i] = white(0.12)
        a["diffText%d" % i] = white(1.0)
    a["favBg"] = lin("0a101e", 0.7)
    a["favStar"] = lin(GOLD, 0.35)
    a["importLine"] = white(0.30)
    a["importText"] = white(1.0)
    return a


def table_args(sel=0):
    a = Args()
    for i in range(L.TBL_ROWS):
        if i < len(ROWS):
            name, author, diff, tags, disc, played = ROWS[i]
            on = i == sel
            a["rowBg%d" % i] = lin(ACCENT) if on else (white(0.025) if i % 2 else CLEAR)
            a["rowStar%d" % i] = lin(GOLD) if i in (0, 3) else white(0.25)
            a["rowBar%d" % i] = lin(DISC[disc])
            a["rowName%d" % i] = name
            a["rowSub%d" % i] = lin("ffe1e1") if on else lin("a9b3c2")
            a["rowAuthor%d" % i] = author
            a["rowTags%d" % i] = tags
            for p in range(5):
                a["rowPip%d_%d" % (i, p)] = (white(1.0) if on else lin(DIFF[diff - 1])) if p < diff else white(0.14)
            a["rowBest%d" % i] = "4,180" if played else "-"
            a["rowBestCol%d" % i] = (white(1.0) if on else lin(GOLD)) if played else lin("7d889a")
            a["rowPlays%d" % i] = "12" if played else "0"
        else:
            for k in ("rowBg", "rowStar", "rowBar", "rowSub", "rowBestCol"):
                a["%s%d" % (k, i)] = CLEAR
            for p in range(5):
                a["rowPip%d_%d" % (i, p)] = CLEAR
            for k in ("rowName", "rowAuthor", "rowTags", "rowBest", "rowPlays"):
                a["%s%d" % (k, i)] = ""
    a["emptyTitle"] = ""
    a["emptyText"] = ""
    a["footLeft"] = "10 scenarios"
    a["footRight"] = "Sorted by discipline, then difficulty"
    a.hide("scroll")
    a["scrollCol"] = CLEAR
    return a


def detail_args():
    a = Args()
    a["discColor"] = lin(DISC["CLICKING"])
    a["discText"] = "CLICKING"
    a["sourceText"] = "Built-in  -  by cafe"
    a["nameText"] = "1WALL6 SMALL"
    a["descText"] = "Six small static targets on one wall, R-301,\nkills and accuracy."
    a["fact0"] = "R-301"
    a["fact1"] = "60 s"
    a["fact2"] = "Wall"
    a["scoreText"] = "100 / kill  x  accuracy"
    hv = [40, 46, 44, 52, 49, 55, 58, 54, 61, 57, 63, 60, 66, 62, 70, 64, 72, 69, 74, 80]
    for i in range(L.HIST_BARS):
        x, w = L.hist_bar_rect(i)
        hh = L.HIST_H * hv[i] / 100.0
        a.quad("hb%d" % i, x, L.HIST_Y + L.HIST_H - hh, w, hh)
        a["hbCol%d" % i] = lin(GOLD) if i == L.HIST_BARS - 1 else lin("4c8df0", 0.7)
    a["bestLinePos"] = pt(L.DET_IX, L.HIST_Y + 6.0)
    a["sessLinePos"] = pt(L.DET_IX, L.HIST_Y + 20.0)
    a["bestLineCol"] = lin(GOLD)
    a["sessLineCol"] = lin("4cc9f0")
    a["histEmpty"] = ""
    for i in range(2):
        a["modeBg%d" % i] = lin(ACCENT) if i == 0 else CLEAR
        a["modeText%d" % i] = white(1.0) if i == 0 else lin("a9b3c2")
    a["playBg"] = lin(ACCENT)
    for i in range(3):
        a["smallBg%d" % i] = white(0.08)
        a["smallText%d" % i] = white(1.0)
    return a


def bg_layer(png):
    im = Image.open(png).convert("RGBA").resize((1920, 1080))
    dark = Image.new("RGBA", im.size, (0, 0, 0, 255))
    return Image.blend(dark, im, 0.38)


def composite(layers, bgpng=None):
    base = bg_layer(bgpng) if bgpng else Image.new("RGBA", (1920, 1080), (7, 11, 20, 255))
    for im in layers:
        base = Image.alpha_composite(base, im)
    return base


def main():
    screen = sys.argv[1]
    out = sys.argv[2]
    bgpng = sys.argv[3] if len(sys.argv) > 3 else None
    ensure_sere()
    os.makedirs(out, exist_ok=True)
    if screen == "play":
        layers = [render("fs_aimt_shell", shell(0, 1.0)), render("fs_aimt_play", play_args()),
                  render("fs_aimt_table", table_args()), render("fs_aimt_detail", detail_args())]
    else:
        raise SystemExit("unknown screen " + screen)
    for i, im in enumerate(layers):
        im.save(os.path.join(out, "%s_layer%d.png" % (screen, i)))
    composite(layers, bgpng).save(os.path.join(out, screen + ".png"))
    print("ok", screen)


if __name__ == "__main__":
    main()
