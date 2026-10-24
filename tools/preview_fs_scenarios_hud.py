"""Render fs_scenarios_hud in SERE with a live fight and save a PNG.

Mirrors the layout math in cl_gamemode_scenarios.nut so a layout change can be
checked against the design canvas without launching the game.

  py -3 preview_fs_scenarios_hud.py [2v2v2|3v3v3|3v3|...] [outdir]
"""
import json
import os
import sys

import gen_fs_scenarios_hud as L
from build_ui_fs import rpc, ensure_sere

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORTRAIT = "rui/menu/buttons/lobby_character_select/%s"
ICON_DOWN = "rui/hud/obituary/obituary_downed"
ICON_DEAD = "rui/hud/gametype_icons/ltm/deathpos_skull_default"

CHIP_TOP, HDR_Y = 40.8, 13.8
STEP, CELL = 73.8, 72.0
VS_W, VS_GAP, GROUP_MIN = 34.2, 12.6, 153.0
SKEW = 10.8
PLATE_X, PLATE_Y = 46.0, 298.0
FRAME = 1.8
HDR_MIN = 141.0
OFF = [-2.0, -2.0]


def lin(hexcode, a=1.0):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return [c[0], c[1], c[2], a]


def px(x, y):
    return [x / 1920.0, y / 1080.0]


SHIELD = {50: 'dadde2', 75: '3e8bff', 100: 'b45cff', 125: 'e5503a'}
SQUAD_COLORS = ['58c8f0', 'e5503a', 'd66cf0', 'f29a38']

POOL = [
    [("loba", "R5_CAFEFPS", "alive", 1.0, 100, 1.0), ("gibraltar", "BOT4", "knocked", 0.0, 100, 0.35),
     ("fuse", "BOT1", "alive", 0.4, 75, 0.9), ("lifeline", "BOT7", "alive", 1.0, 125, 1.0)],
    [("crypto", "BOT5", "alive", 1.0, 100, 1.0), ("bloodhound", "BOT2", "out", 0.0, 100, 0.0),
     ("gibraltar", "BOT8", "alive", 0.6, 100, 1.0), ("octane", "BOT9", "knocked", 0.0, 100, 0.2)],
    [("wraith", "BOT11", "alive", 0.75, 100, 1.0), ("horizon", "BOT12", "alive", 1.0, 75, 0.7),
     ("ash", "BOT13", "knocked", 0.0, 100, 0.15), ("valkyrie", "BOT14", "alive", 1.0, 100, 1.0)],
    [("bangalore", "BOT15", "alive", 0.5, 100, 1.0), ("rampart", "BOT16", "alive", 1.0, 100, 1.0),
     ("seer", "BOT17", "alive", 0.2, 75, 0.9), ("pathfinder", "BOT18", "out", 0.0, 100, 0.0)],
]


def tile_corners(xc, lean):
    w, s = L.CHIP_W, SKEW
    if lean > 0:
        bl = xc - (w + s) / 2.0
        tl = bl + s
    elif lean < 0:
        tl = xc - (w + s) / 2.0
        bl = tl + s
    else:
        tl = bl = xc - w / 2.0
    top, bot = CHIP_TOP, CHIP_TOP + L.CHIP_H
    return px(tl, top), px(tl + w, top), px(bl, bot)


def args(mode):
    size = int(mode[0])
    squads = mode.count('v') + 1
    a = {}
    for i in range(L.CHIP_SLOTS):
        p = "s%d" % i
        for k in ("TL", "TR", "BL", "Pos"):
            a[p + k] = OFF
        a[p + "Name"] = ""
    for e in range(len(L.HDR_ROLES)):
        for k in ("TL", "TR", "BL"):
            a["h%d%s" % (e, k)] = OFF
    a["youPos"] = OFF
    for v in range(L.VS_SLOTS):
        a["vs%dPos" % v] = OFF

    gw = max(size * STEP, GROUP_MIN)
    pitch = gw + 2 * VS_GAP + VS_W
    total = squads * gw + (squads - 1) * (2 * VS_GAP + VS_W)
    x0 = 960.0 - total / 2.0
    enemy_slot = L.FRIEND_SLOTS
    last_hdr = len(L.HDR_ROLES) - 1
    roles = [0] + list(range(1, squads - 1)) + [last_hdr]
    for g in range(squads):
        left = x0 + g * pitch
        first, last = g == 0, g == squads - 1
        row = size * STEP - (STEP - CELL)
        start = left + gw - row if first else (left if last else left + (gw - row) / 2.0)
        members = POOL[g][:size]
        alive = 0
        edges = []
        for k, (legend, name, state, sh, maxsh, hp) in enumerate(members):
            if g == 0:
                slot = k
            else:
                slot = enemy_slot
                enemy_slot += 1
            p = "s%d" % slot
            xc = start + k * STEP + CELL / 2.0
            mid = (size - 1) / 2.0
            lean = -1 if first else (1 if last else (0 if k == mid else (-1 if k < mid else 1)))
            a[p + "TL"], a[p + "TR"], a[p + "BL"] = tile_corners(xc, lean)
            edges.append((a[p + "TL"][0] * 1920.0, a[p + "TR"][0] * 1920.0, lean))
            a[p + "Pos"] = px(xc, CHIP_TOP + L.CHIP_H / 2.0)
            out, knocked = state == "out", state == "knocked"
            alive += 0 if out else 1
            you = g == 0 and k == 0
            a[p + "Frame"] = lin('ffffff', 1.0) if you else (lin('2c3138') if out else lin('ffffff', 0.14))
            a[p + "Img"] = PORTRAIT % legend
            a[p + "Portrait"] = lin('737373', 0.6) if out else lin('ffffff')
            a[p + "Overlay"] = lin('08090b', 0.5) if out else (lin('d63c2c', 0.38) if knocked else lin('ffffff', 0.0))
            a[p + "Accent"] = lin('4a5059') if out else lin(SQUAD_COLORS[g])
            a[p + "Icon"] = ICON_DEAD if out else ICON_DOWN
            a[p + "IconColor"] = lin('ffffff', 1.0 if (out or knocked) else 0.0)
            a[p + "Shield"] = lin(SHIELD[maxsh])
            a[p + "Health"] = lin('e0402e') if knocked else lin('f2f3f5')
            u0 = L.BAR_PAD_L / L.CHIP_W
            bw = (L.CHIP_W - L.BAR_PAD_L - 4.5) / L.CHIP_W
            a[p + "ShieldTR"] = [u0 + bw * (0 if out or knocked else sh), (L.CHIP_H - L.SHIELD_DY) / L.CHIP_H]
            a[p + "HealthTR"] = [u0 + bw * (0 if out else hp), (L.CHIP_H - L.HEALTH_DY) / L.CHIP_H]
            a[p + "Name"] = name
            a[p + "NameColor"] = lin('6c737d') if out else lin('f3f4f6')
            if you and not out:
                a["youPos"] = px(xc, CHIP_TOP + 5.4)

        e = roles[g]
        role = L.HDR_ROLES[e]
        xl, xr = edges[0][0] - FRAME, edges[-1][1] + FRAME
        if xr - xl < HDR_MIN:
            grow = ( HDR_MIN - ( xr - xl ) ) / 2.0
            xl, xr = xl - grow, xr + grow
        slope = SKEW / L.CHIP_H * ( 1 if role == "left" else ( -1 if role == "right" else 0 ) )
        top, bot = HDR_Y, HDR_Y + L.HDR_H
        a["h%dTL" % e] = px(xl + slope * (top - CHIP_TOP), top)
        a["h%dTR" % e] = px(xr + slope * (top - CHIP_TOP), top)
        a["h%dBL" % e] = px(xl + slope * (bot - CHIP_TOP), bot)
        a["h%dNum" % e] = "%d / %d" % (alive, len(members))
        if e > 0:
            a["h%dLabel" % e] = "SQUAD %d" % (g + 1) if squads > 2 else "ENEMY SQUAD"
            a["h%dColor" % e] = lin(SQUAD_COLORS[g])
        if g < squads - 1:
            a["vs%dPos" % g] = px(left + gw + VS_GAP + VS_W / 2.0, CHIP_TOP + L.CHIP_H / 2.0)

    a["plateOrg"] = px(PLATE_X, PLATE_Y)
    a["accent"] = lin('f0a030')
    a["title"] = "FIGHT 33"
    a["clock"], a["clockWord"] = "1:50", ""
    a["clockColor"] = lin('ffffff')
    a["ringLabel"], a["ringTime"], a["subLine"] = "RING CLOSING", "1:20", ""
    a["ringFillTR"] = [(L.PLATE_PAD + (L.PLATE_W - 2 * L.PLATE_PAD) * 0.22) / L.PLATE_W, L.TRACK_Y / L.PLATE_H]
    a["scoreText"], a["winsText"] = "SCORE 387", "WINS 6"
    return a


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "2v2v2"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "work", "preview")
    os.makedirs(out, exist_ok=True)
    ensure_sere()
    graph = json.load(open(os.path.join(ROOT, "examples", L.NAME, L.NAME + ".json"), encoding="utf-8"))
    rpc("graph.set", {"graph": graph})
    rpc("args.set", {"args": args(mode)})
    png = os.path.join(out, "%s_%s.png" % (L.NAME, mode))
    rpc("preview.png", {"path": png})
    print(png)


if __name__ == "__main__":
    main()
