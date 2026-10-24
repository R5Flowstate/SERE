"""Render the Lobby > Mods RUIs in SERE with the design canvas data and composite them.

Mirrors the arg math in scripts ui/lobby_panel_mods.nut so a layout change can be
checked against the design without launching the game.

  py -3 preview_fs_mods.py <browse|installed|downloads|states> <outdir>
"""
import base64
import io
import json
import os
import sys

from PIL import Image

import gen_fs_mods as L
from build_ui_fs import rpc, ensure_sere

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACCENT = "ffc83d"
RED = "e8553e"
CLEAR = [0.0, 0.0, 0.0, 0.0]
OFF = [-2.0, -2.0]


def lin(hexcode, a=1.0):
    c = [int(hexcode[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return [c[0], c[1], c[2], a]


def white(a):
    return [1.0, 1.0, 1.0, a]


def black(a):
    return [0.0, 0.0, 0.0, a]


def pt(x, y):
    return [x / 1920.0, y / 1080.0]


def tp(x, y, size, head=False):
    """Position of an arg-placed centred text. SERE's preview draws centred text about
    5 px lower than the game does; the game is the reference."""
    return pt(x, y)


def tw(text, size, bold=False, head=False):
    return L.text_w(text, size, bold, head)


class Args(dict):
    def quad(self, p, x, y, w, h):
        self[p + "TL"] = pt(x, y)
        self[p + "TR"] = pt(x + w, y)
        self[p + "BL"] = pt(x, y + h)

    def hide(self, p):
        for s in ("TL", "TR", "BL"):
            self[p + s] = OFF

    def frame(self, p, x, y, w, h, t=1.0):
        self.quad(p + "T", x, y, w, t)
        self.quad(p + "B", x, y + h - t, w, t)
        self.quad(p + "L", x, y + t, t, h - 2 * t)
        self.quad(p + "R", x + w - t, y + t, t, h - 2 * t)


TILES = ["2b4a6b", "4a3566", "5a3a24", "2f4a3a", "3a3f48", "5a2a30", "24445a", "44402a"]


# ---------------------------------------------------------------------------
def shell(view, sub, hints, dl_dot=True, counts=("12", "")):
    a = Args()
    a["subIcon"] = CLEAR
    a["subPos"] = tp(L.SUB_X, L.SUB_Y, 20)
    a["subText"] = sub
    if view == 0:
        a["subIcon"] = lin(ACCENT)
        a["subPos"] = tp(L.SUB_X + 28.0, L.SUB_Y, 20)
    for i in range(3):
        on = i == view
        a["tabBg%d" % i] = white(1.0) if on else black(0.5)
        a["tabEdge%d" % i] = CLEAR if on else white(0.12)
        a["tabText%d" % i] = lin("0e0f11") if on else white(1.0)
        if i > 0:
            a["tabCount%d" % i] = lin("0e0f11", 0.6) if on else white(0.6)
            a["tabCountText%d" % i] = counts[i - 1]
    a["tabDot"] = lin(ACCENT) if dl_dot and view != 2 else CLEAR
    x = L.X1
    for i in range(L.HINTS):
        if i < len(hints):
            pass
    # right-aligned hint chips, laid out from the right edge
    slots = []
    for key, label in reversed(hints):
        lw = tw(label, 19)
        kw = tw(key, 15, bold=True) + 16.0
        x -= lw
        lx = x
        x -= 8.0 + kw
        slots.append((key, label, x, kw, lx))
        x -= 32.0
    slots.reverse()
    for i in range(L.HINTS):
        if i < len(slots):
            key, label, kx, kw, lx = slots[i]
            a.quad("hintKey%d" % i, kx, L.HINT_Y - 12.0, kw, 24.0)
            a["hintKeyPos%d" % i] = tp(kx + kw / 2.0, L.HINT_Y, 15)
            a["hintKeyText%d" % i] = key
            a["hintPos%d" % i] = tp(lx, L.HINT_Y, 19)
            a["hintText%d" % i] = label
        else:
            a.hide("hintKey%d" % i)
            a["hintKeyText%d" % i] = ""
            a["hintText%d" % i] = ""
    a.hide("toast")
    a["toastMsg"] = ""
    for k in ("stateBg", "stateEdgeCol", "stateBar", "stateKickerCol", "stateTitleCol", "stateBodyCol", "stateBtnBg", "stateBtnText"):
        a[k] = CLEAR
    for k in ("stateKicker", "stateTitle", "stateBody", "stateBtnLabel"):
        a[k] = ""
    for k in ("stateCard", "stateTop", "stateBtn"):
        a.hide(k)
    for side in "TBLR":
        a.hide("stateEdge" + side)
    return a


def state(a, kicker, title, body, btn, bar, kick_col, slot=0):
    x, y, pad = L.STATE_X, L.STATE_YS[slot], L.STATE_PAD
    a.quad("stateCard", x, y, L.STATE_W, L.STATE_H)
    a.frame("stateEdge", x, y, L.STATE_W, L.STATE_H)
    a.quad("stateTop", x, y, L.STATE_W, 4.0)
    a["stateKickerPos"] = tp(x + pad, y + pad + 10.0, 17)
    a["stateTitlePos"] = tp(x + pad, y + pad + 54.0, 38, True)
    a["stateBodyPos"] = pt(x + pad, y + pad + 82.0)
    by = y + L.STATE_H - pad - L.STATE_BTN_H
    a.quad("stateBtn", x + pad, by, 260.0, L.STATE_BTN_H)
    a["stateBtnPos"] = tp(x + pad + 130.0, by + L.STATE_BTN_H / 2.0, 22, True)
    a["stateBg"] = black(0.6)
    a["stateEdgeCol"] = white(0.1)
    a["stateBar"] = bar
    a["stateKickerCol"] = kick_col
    a["stateTitleCol"] = white(1.0)
    a["stateBodyCol"] = white(0.75)
    a["stateKicker"] = kicker
    a["stateTitle"] = title
    a["stateBody"] = body
    a["stateBtnLabel"] = btn
    a["stateBtnBg"] = white(1.0) if btn else CLEAR
    a["stateBtnText"] = lin("0e0f11") if btn else CLEAR
    return a


CARDS = [
    ("HA", "HALO", "CafeFPS", "2.0.3", "Weapons, vehicles", "", True),
    ("PG", "PORTALGUN", "CafeFPS", "1.4.0", "Weapons", "INSTALLED", True),
    ("TE", "MW2 TERMINAL", "CafeFPS", "1.2.1", "Map", "UPDATE", True),
    ("AC", "ANGEL CITY", "CafeFPS", "1.0.6", "Map", "", False),
    ("SC", "SURF CASTLE", "CafeFPS", "1.1.0", "Map, mode", "INSTALLED", False),
    ("HP", "HEIRLOOM PACK", "CafeFPS", "1.0.2", "Cosmetics", "", False),
    ("AT", "AIM TRAINER", "CafeFPS", "2.1.0", "Mode", "", True),
    ("DG", "DRYDOCK", "CafeFPS", "1.0.0", "Map", "", False),
]


def browse(sel=0, hover=-1):
    a = Args()
    a["searchBg"] = black(0.55)
    a["searchIcon"] = white(0.55)
    a["sortBg"] = black(0.55)
    a["sortGlyph"] = white(0.5)
    a["prevBg"] = black(0.5)
    a["nextBg"] = black(0.5)
    a["searchEdge"] = white(0.18)
    a["searchHint"] = "Search mods, authors"
    for i in range(len(L.CHIPS)):
        on = i == 0
        a["chipBg%d" % i] = white(1.0) if on else black(0.5)
        a["chipEdge%d" % i] = white(1.0) if on else white(0.14)
        a["chipText%d" % i] = lin("0e0f11") if on else white(0.75)
    a["sortEdge"] = white(0.12)
    a["sortText"] = "Most downloaded"
    for i, (ini, name, owner, ver, meta, badge, official) in enumerate(CARDS):
        x, y, w, h = L.card_rect(i)
        on = i == sel
        a["cardBg%d" % i] = white(0.12) if on else black(0.55)
        a["cardEdge%d" % i] = white(1.0) if on else (white(0.3) if i == hover else white(0.08))
        a["cardTile%d" % i] = lin(TILES[i])
        a["cardInit%d" % i] = ini
        if badge:
            bw = tw(badge, 15, bold=True) + 20.0
            a.quad("cardBadge%d" % i, x + w - 2.0 - bw, y + 2.0, bw, 28.0)
            a["cardBadgePos%d" % i] = tp(x + w - 2.0 - bw / 2.0, y + 16.0, 15)
            a["cardBadge%d" % i] = badge
            up = badge == "UPDATE"
            a["cardBadgeBg%d" % i] = lin(ACCENT) if up else black(0.7)
            a["cardBadgeText%d" % i] = lin("0e0f11") if up else white(1.0)
        else:
            a.hide("cardBadge%d" % i)
            a["cardBadge%d" % i] = ""
            a["cardBadgeBg%d" % i] = CLEAR
            a["cardBadgeText%d" % i] = CLEAR
        if official:
            ow = tw("OFFICIAL", 15, bold=True) + 20.0
            a.quad("cardOff%d" % i, x + 2.0, y + 2.0, ow, 28.0)
            a["cardOffPos%d" % i] = tp(x + 2.0 + ow / 2.0, y + 16.0, 15)
            a["cardOff%d" % i] = "OFFICIAL"
        else:
            a.hide("cardOff%d" % i)
            a["cardOff%d" % i] = ""
        a["cardName%d" % i] = name
        a["cardVer%d" % i] = "v" + ver
        a["cardOwner%d" % i] = owner
        a["cardCheck%d" % i] = lin(ACCENT)
        a["cardVerified%d" % i] = lin(ACCENT)
        a["cardVerifiedText%d" % i] = "VERIFIED"
        a["cardMetaPos%d" % i] = tp(x + 38.0 + tw("VERIFIED", 14, bold=True) + 14.0, y + 2.0 + L.TILE_H + 86.0, 16)
        a["cardMeta%d" % i] = meta
    a["pagerCount"] = "1-8 of 64"
    a["pagerPage"] = "PAGE 1 / 8"
    a["prevEdge"] = white(0.1)
    a["prevGlyph"] = white(0.35)
    a["nextEdge"] = white(0.25)
    a["nextGlyph"] = white(1.0)
    return a


def detail():
    a = Args()
    a["heroBg"] = lin(TILES[0])
    a["heroInit"] = "HA"
    a["dtName"] = "HALO"
    a["dtSub"] = "CafeFPS  -  v2.0.3"
    x = L.DT_IX
    for i, c in enumerate(["WEAPONS", "VEHICLES", "AUDIO"]):
        w = tw(c, 15, bold=True) + 20.0
        a.frame("dtChip%d" % i, x, L.DT_CHIP_Y, w, L.DT_CHIP_H)
        a["dtChipPos%d" % i] = tp(x + w / 2.0, L.DT_CHIP_Y + L.DT_CHIP_H / 2.0, 15)
        a["dtChip%d" % i] = c
        x += w + 6.0
    a["dtStat0"] = "184 MB"
    a["dtStat1"] = "12,480"
    a["dtStat2"] = "Oct 12"
    a["dtDesc"] = "Halo weapons, vehicles and sounds for\nFlowstate. Description text from the\npackage, wrapped to four lines in game."
    a["dtDepsLabel"] = "ALSO INSTALLS"
    a["dtDep0"] = "CafeFPS-HaloCore"
    a["dtDepState0"] = "INSTALLED"
    a["dtDep1"] = "CafeFPS-HaloSounds"
    a["dtDepState1"] = "1.1.0"
    a["dtDepRule"] = white(0.08)
    a["dtBtnBg"] = lin(ACCENT)
    a["dtBtnText"] = lin("0e0f11")
    a["dtBtn"] = "INSTALL"
    return a


ROWS = [
    ("PG", "PORTALGUN", "1.4.0", True, "", "", "CafeFPS-PortalGun  -  client and server", ""),
    ("TE", "MW2 TERMINAL", "1.2.0", True, "1.2.1", "", "CafeFPS-MW2_Terminal  -  map", ""),
    ("HA", "HALO", "2.0.3", False, "", "WILL DISABLE", "CafeFPS-Halo  -  client and server", "chg"),
    ("SC", "SURF CASTLE", "1.1.0", True, "", "WILL ENABLE", "CafeFPS-SurfCastle  -  map, mode", "chg"),
    ("AC", "ANGEL CITY", "1.0.6", True, "", "", "CafeFPS-AngelCity  -  map", ""),
    ("HP", "HEIRLOOM PACK", "1.0.2", False, "", "", "Disabled", "off"),
    ("LS", "LOCAL SETTINGS", "1.0.0", True, "", "LOCAL", "Not from Thunderstore, no updates", "plain"),
]
ROW_TILES = ["4a3566", "5a3a24", "2b4a6b", "3a3f48", "2f4a3a", "5a2a30", "33363c"]


def installed():
    a = Args()
    a["bannerBg"] = black(0.6)
    a["bannerBar"] = lin(ACCENT)
    a["bannerTextCol"] = white(0.9)
    a["bannerText"] = "2 downloaded mods are ready. They move in the next time you join a server, or on the next start."
    a["filterEdge"] = white(0.18)
    a["filterBg"] = black(0.55)
    a["filterIcon"] = white(0.55)
    a["filterHint"] = "Filter installed"
    a["listCount"] = "1-7 of 12"
    a["updAllBg"] = black(0.55)
    a["updAllEdge"] = lin(ACCENT)
    a["updAllTextCol"] = white(1.0)
    a["updAllText"] = "UPDATE ALL (1)"
    a["stagedBg"] = black(0.75)
    a["stagedRule"] = white(0.1)
    a["stagedTitleCol"] = white(1.0)
    a["stagedBodyCol"] = white(0.6)
    a["stagedTitle"] = "3 CHANGES STAGED"
    a["stagedBody"] = "Enable Surf Castle, disable Halo, load order changed. Applies the next time you join a server."
    a["discardBg"] = white(0.08)
    a["discardTextCol"] = white(1.0)
    a["applyBg"] = lin(ACCENT)
    a["applyTextCol"] = lin("0e0f11")
    return a


def rows():
    a = Args()
    for i, (ini, name, ver, on, upd, tag, det, kind) in enumerate(ROWS):
        x, y, w, h = L.row_rect(i)
        cy = y + h / 2.0
        sel = i == 2
        dim = kind == "off"
        al = 0.55 if dim else 1.0
        a["rowBg%d" % i] = white(0.12) if sel else black(0.55)
        a["rowEdge%d" % i] = white(1.0) if sel else CLEAR
        a["rowOrderCol%d" % i] = white(0.4 * al)
        a["rowOrder%d" % i] = str(i + 1)
        a["rowTile%d" % i] = lin(ROW_TILES[i], al)
        a["rowInitCol%d" % i] = white(0.9 * al)
        a["rowInit%d" % i] = ini
        a["rowNameCol%d" % i] = white(al)
        a["rowName%d" % i] = name
        vx = L.ROW_NAME_X + tw(name, 25, head=True) + 12.0
        a["rowVerPos%d" % i] = tp(vx, y + 28.0, 17)
        a["rowVerCol%d" % i] = white(0.55 * al)
        a["rowVer%d" % i] = "v" + ver
        if tag:
            tx = vx + tw("v" + ver, 17) + 12.0
            tgw = tw(tag, 14, bold=True) + 18.0
            a.quad("rowTag%d" % i, tx, y + 28.0 - 12.0, tgw, 24.0)
            a["rowTagPos%d" % i] = tp(tx + tgw / 2.0, y + 28.0, 14)
            a["rowTag%d" % i] = tag
            chg = kind == "chg"
            a["rowTagBg%d" % i] = white(1.0) if chg else white(0.14)
            a["rowTagText%d" % i] = lin("0e0f11") if chg else white(0.8)
        else:
            a.hide("rowTag%d" % i)
            a["rowTag%d" % i] = ""
            a["rowTagBg%d" % i] = CLEAR
            a["rowTagText%d" % i] = CLEAR
        a["rowDetailCol%d" % i] = white(0.5 * al)
        a["rowDetail%d" % i] = det
        if upd:
            label = "UPDATE " + upd
            uw = tw(label, 19, head=True) + 36.0
            a.quad("rowUpd%d" % i, L.ROW_UPD_R - uw, cy - 22.0, uw, 44.0)
            a["rowUpdPos%d" % i] = tp(L.ROW_UPD_R - uw / 2.0, cy, 19, True)
            a["rowUpd%d" % i] = label
            a["rowUpdBg%d" % i] = lin(ACCENT)
        else:
            a.hide("rowUpd%d" % i)
            a["rowUpd%d" % i] = ""
            a["rowUpdBg%d" % i] = CLEAR
        a["rowSwBg%d" % i] = white(0.14) if on else black(0.4)
        a["rowSwText%d" % i] = white(al) if on else white(0.55 * al)
        a["rowSw%d" % i] = "ENABLED" if on else "DISABLED"
        for key in ("Up", "Down", "Del"):
            a["row%sBg%d" % (key, i)] = white(0.06)
        a["rowUpGlyph%d" % i] = white(al)
        a["rowDownGlyph%d" % i] = white(al)
        a["rowDelGlyph%d" % i] = lin(RED, al)
    return a


def downloads():
    a = Args()
    a["actBg"] = black(0.6)
    a["actEdge"] = white(0.1)
    a["actTile"] = lin(TILES[0])
    a["actInitCol"] = white(0.9)
    a["actInit"] = "HA"
    a["actNameCol"] = white(1.0)
    a["actName"] = "HALO"
    a["actPinPos"] = tp(L.DL_INFO_X + tw("HALO", 34, head=True) + 14.0, L.DL_NAME_Y, 18)
    a["actPin"] = "CafeFPS-Halo-2.0.3  -  2 of 3"
    a["actPctCol"] = white(1.0)
    a["actPct"] = "62%"
    fills = [100, 62, 0, 0]
    for i in range(4):
        x, y, w, h = L.dl_step_rect(i)
        a["stepTrack%d" % i] = white(0.12)
        f = fills[i] / 100.0
        if f > 0:
            a.quad("stepFill%d" % i, x, y, w * f, h)
        else:
            a.hide("stepFill%d" % i)
        a["stepFillCol%d" % i] = white(1.0) if f >= 1.0 else lin(ACCENT)
        a["stepLabelCol%d" % i] = white(1.0) if i == 1 else (white(0.7) if f >= 1.0 else white(0.35))
    a["actBytes"] = "114.1 / 184.0 MB"
    a["actRatePos"] = tp(L.DL_INFO_X + 220.0, L.DL_STATS_Y, 18)
    a["actRate"] = "9.4 MB/s"
    a["actEtaPos"] = tp(L.DL_INFO_X + 360.0, L.DL_STATS_Y, 18)
    a["actEta"] = "7 s left"
    a["cancelBg"] = white(0.08)
    a["cancelTextCol"] = white(1.0)
    a["queueLabel"] = "THIS INSTALL"
    q = [("HALOCORE", "CafeFPS-HaloCore-1.0.4", "READY", "done"),
         ("HALO", "CafeFPS-Halo-2.0.3", "VERIFYING", "run"),
         ("HALOSOUNDS", "CafeFPS-HaloSounds-1.1.0", "WAITING", "wait")]
    for i in range(L.DL_QROWS):
        if i < len(q):
            name, pin, st, kind = q[i]
            a["qBg%d" % i] = black(0.55)
            a["qDot%d" % i] = white(1.0) if kind == "done" else (lin(ACCENT) if kind == "run" else white(0.25))
            a["qName%d" % i] = name
            a["qPin%d" % i] = pin
            a["qState%d" % i] = st
            a["qStateCol%d" % i] = white(0.4) if kind == "wait" else (lin(ACCENT) if kind == "run" else white(1.0))
        else:
            for k in ("qBg", "qDot", "qStateCol"):
                a["%s%d" % (k, i)] = CLEAR
            for k in ("qName", "qPin", "qState"):
                a["%s%d" % (k, i)] = ""
    a["failLabelCol"] = white(0.5)
    a["failBg"] = black(0.55)
    a["failBar"] = lin(RED)
    a["failNameCol"] = white(1.0)
    a["failName"] = "ANGEL CITY"
    a["failMsgCol"] = white(0.7)
    a["failMsg"] = "Download stopped: the server did not answer. Your mods were not changed."
    a["retryBg"] = white(1.0)
    a["retryTextCol"] = lin("0e0f11")
    a["dismissBg"] = white(0.08)
    a["dismissTextCol"] = white(1.0)
    return a


# ---------------------------------------------------------------------------
GREY = (26, 26, 26)


def render(name, args):
    graph = json.load(open(os.path.join(ROOT, "examples", name, name + ".json"), encoding="utf-8"))
    rpc("graph.set", {"graph": graph})
    merged = dict(L.defaults(name))
    merged.update(args)
    rpc("args.set", {"args": merged})
    png = base64.b64decode(rpc("preview.png", {})["png_base64"])
    return Image.open(io.BytesIO(png)).convert("RGB")


def composite(layers):
    base = Image.new("RGB", (1920, 1080), L.BACKDROP[:3])
    p0 = layers[0].load()
    bp0 = base.load()
    for y in range(1080):
        for x in range(1920):
            if p0[x, y] != GREY:
                bp0[x, y] = p0[x, y]
    bp = base.load()
    for im in layers[1:]:
        p = im.load()
        for y in range(im.size[1]):
            for x in range(im.size[0]):
                if p[x, y] != GREY:
                    bp[x, y] = p[x, y]
    # the lobby tab strip owns the top 84 px
    top = Image.new("RGB", (1920, 84), (12, 13, 15))
    base.paste(top, (0, 0))
    return base


def main():
    screen, out = sys.argv[1], sys.argv[2]
    ensure_sere()
    os.makedirs(out, exist_ok=True)
    if screen == "browse":
        layers = [render("fs_mods_shell", shell(0, "All mods listed here ready to download have been manually verified and are safe",
                                                [("F", "Install"), ("Q", "Previous page"), ("E", "Next page")])),
                  render("fs_mods_browse", browse(0, 5)), render("fs_mods_detail", detail())]
    elif screen == "installed":
        layers = [render("fs_mods_shell", shell(1, "12 installed, 10 enabled. Mods load top to bottom.", [])),
                  render("fs_mods_installed", installed()), render("fs_mods_rows", rows())]
    elif screen == "downloads":
        layers = [render("fs_mods_shell", shell(2, "Downloads keep going while you play. Nothing changes until the match ends.", [])),
                  render("fs_mods_downloads", downloads())]
    elif screen == "states":
        a = shell(0, "All mods listed here ready to download have been manually verified and are safe", [])
        state(a, "CAN'T REACH THE MOD LIST", "THE MOD LIST DIDN'T LOAD",
              "Check your connection and try again.\nYour installed mods are not affected.", "TRY AGAIN", lin(RED), lin("f08a78"))
        layers = [render("fs_mods_shell", a)]
    else:
        raise SystemExit("unknown screen " + screen)
    img = composite(layers)
    path = os.path.join(out, screen + ".png")
    img.save(path)
    print("ok", path)


if __name__ == "__main__":
    main()
