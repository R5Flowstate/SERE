"""fs_scenarios_hud: Zone Wars fight HUD, one 1920x1080 RUI.

Top centre: one row of squads, yours first, "VS" between each pair. Every
squad group is the same width, so the row is symmetric about the screen centre
for any squad count. Each chip is placed by the script (tile corners + a centre
anchor), so the same 13 chips serve 1v1 through 5v5 and two to five squads; a
chip the fight does not use is parked off screen. Chips lean with their side:
the first squad leans left, the last leans right, a middle squad fans out.

The clock block sits under the minimap on its own anchor: title and clock, the
ring line with its bar, and score / wins, in a plate with a thin ring-coloured
outline and a cut bottom-right corner.

  py -3 gen_fs_scenarios_hud.py   -> examples/fs_scenarios_hud/fs_scenarios_hud.json
"""

import json
import os

from gen_fs_mrec import Hud, srgb, WHITE, FONT_CAPS, FONT_BODY

NAME = "fs_scenarios_hud"

CHIP_W, CHIP_H = 59.4, 68.4
PORTRAIT_ASPECT = 1.875
FRIEND_SLOTS = 5
CHIP_SLOTS = 13

BAND_H = 13.5
SHIELD_DY, SHIELD_H = 10.8, 3.6
HEALTH_DY, HEALTH_H = 5.4, 2.7
BAR_PAD_L = 3.6
TAG_GAP, TAG_H, TAG_W = 2.7, 13.5, 68.4
FRAME = 1.8

# header roles: first squad, up to three middle squads, last squad
HDR_ROLES = ["left", "mid", "mid", "mid", "right"]
CHIP_SKEW = 10.8
# strips continue the chips' slant, so they share its angle
HDR_H, HDR_BAR = 21.6, 3.6
HDR_SKEW = CHIP_SKEW * HDR_H / CHIP_H
VS_SLOTS = 4

# sized to the corner minimap (244 px wide at 1080p)
PLATE_W, PLATE_H, PLATE_CUT = 244.0, 100.0, 14.0
PLATE_PAD = 15.0
TRACK_Y, TRACK_H = 62.0, 4.0

TEXT = srgb('f2f3f5')
GREY = srgb('c9d0d8')
FRIEND = srgb('58c8f0')


def build():
    h = Hud()
    g = h.g

    def arg_img(name, default="white"):
        g.args[name] = default
        return g.node("Image Arg", "Argument", ArgName=name)

    shadowed = set()

    def style(key, font, size, col, offset=2.0, blur=2.5):
        """A text style with the soft drop shadow and slight thickening the stock HUD text carries."""
        st = h.style(key, font, size, col)
        if key not in shadowed:
            shadowed.add(key)
            g.link(g.color((0.0, 0.0, 0.0), 1.0), "Value", st, "scndColor")
            g.link(g.fconst(1.0, 0, 1), "Value", st, "Dropshadow Hardness")
            g.link(g.v2(offset, offset), "Value", st, "Dropshadow Offset")
            g.link(g.fconst(blur, 0, 16), "Value", st, "Dropshadow Blur")
            g.link(g.fconst(0.12, 0, 1), "Value", st, "Boltness")
        return st

    def box(parent, x, y, w, hh, bw, bh, anchor=None):
        """Axis-aligned child of `parent` (a bw x bh box) at pixel (x, y)."""
        return h.transform(g.v2(x / bw, y / bh), g.size(w, hh), anchor=anchor, parent=parent)

    def pin3(parent, bw, bh, tl, tr, bl):
        """Tripin whose corners are pixel points inside `parent` (a bw x bh box)."""
        return h.tripin(*(g.v2(p[0] / bw, p[1] / bh) for p in (tl, tr, bl)), parent=parent)

    c_tile = g.color(srgb('1f242b'), 1.0)
    c_strip = g.color(srgb('080a0d'), 0.66)
    c_band = g.color(srgb('080a0d'), 0.78)

    # -- chips -----------------------------------------------------------------
    # The tile is a tripin from three args, so the script picks the lean. Every
    # slanted part hangs off the tile in its own unit space and follows it; the
    # portrait, icon, name tag and YOU tag hang off an upright centre anchor.
    for i in range(CHIP_SLOTS):
        p = "s%d" % i
        tile = h.tripin(g.arg_v2(p + "TL"), g.arg_v2(p + "TR"), g.arg_v2(p + "BL"))
        W, H = 1.0, 1.0
        fu, fv = FRAME / CHIP_W, FRAME / CHIP_H
        frame = pin3(tile, W, H, (-fu, -fv), (1 + fu, -fv), (-fu, 1 + fv))
        h.image(frame, g.arg_color(p + "Frame"), 1)
        h.image(tile, c_tile, 2)

        mid = h.transform(g.arg_v2(p + "Pos"), g.size(CHIP_W, CHIP_H), anchor=h.anchor_c)
        port = box(mid, CHIP_W / 2.0, CHIP_H / 2.0, CHIP_H * PORTRAIT_ASPECT, CHIP_H, CHIP_W, CHIP_H, anchor=h.anchor_c)
        h.image(port, g.arg_color(p + "Portrait"), 3, art=arg_img(p + "Img"), clip=tile)

        h.image(tile, g.arg_color(p + "Overlay"), 4)
        h.image(pin3(tile, W, H, (0, 0), (1, 0), (0, 2.7 / CHIP_H)), g.arg_color(p + "Accent"), 5)

        icon = box(mid, CHIP_W / 2.0, (CHIP_H - BAND_H) / 2.0, 24.0, 24.0, CHIP_W, CHIP_H, anchor=h.anchor_c)
        h.image(icon, g.arg_color(p + "IconColor"), 6, art=arg_img(p + "Icon"))

        bv = (CHIP_H - BAND_H) / CHIP_H
        h.image(pin3(tile, W, H, (0, bv), (1, bv), (0, 1)), c_band, 5)
        # the band is the bars' empty track; each bar's right end is an arg in tile space
        u0 = BAR_PAD_L / CHIP_W
        for bar, dy, bh in (("Shield", SHIELD_DY, SHIELD_H), ("Health", HEALTH_DY, HEALTH_H)):
            v0, v1 = (CHIP_H - dy) / CHIP_H, (CHIP_H - dy + bh) / CHIP_H
            quad = h.tripin(g.v2(u0, v0), g.arg_v2(p + bar + "TR"), g.v2(u0, v1), parent=tile)
            h.image(quad, g.arg_color(p + bar), 7)

        tag = box(mid, CHIP_W / 2.0, CHIP_H + TAG_GAP, TAG_W, TAG_H, CHIP_W, CHIP_H, anchor=h.anchor_t)
        h.image(tag, h.c_blur, 0, art=h.blur)
        h.image(tag, c_strip, 2)
        st_name = style("name%d" % i, FONT_BODY, 13, g.arg_color(p + "NameColor"))
        h.text(st_name, g.v2(0.5, (CHIP_H + TAG_GAP + TAG_H / 2.0) / CHIP_H), anchor=h.anchor_c,
               arg=p + "Name", layer=6, parent=mid)

    # the viewer's tag, top centre inside their tile; parked off screen when out
    you = h.transform(g.arg_v2("youPos"), g.size(25.0, 11.7), anchor=h.anchor_t)
    h.image(you, g.color(FRIEND, 1.0), 7)
    h.text(style("you", FONT_CAPS, 10, g.color(srgb('0b0d10'), 1.0)), g.v2(0.5, 0.5), anchor=h.anchor_c, literal="YOU", layer=8, parent=you)

    # -- squad headers -------------------------------------------------------------
    # One strip per role from three corner args the script lines up with the
    # squad's outer chip edges. Texts and the end bar hang off upright HxH boxes
    # pinned to the strip's top-left and top-right corners. The first squad's
    # strip leans left with its bar outside, the last leans right, a middle strip
    # is square with a line along the top. The count sits on the end nearest a VS.
    H = HDR_H
    hy = H / 2.0 + 1.0
    half = HDR_SKEW / 2.0
    for e, role in enumerate(HDR_ROLES):
        p = "h%d" % e
        tl, tr, bl = g.arg_v2(p + "TL"), g.arg_v2(p + "TR"), g.arg_v2(p + "BL")
        strip = h.tripin(tl, tr, bl)
        lbox = h.transform(tl, g.size(H, H), anchor=h.anchor_tl)
        rbox = h.transform(tr, g.size(H, H), anchor=h.anchor_tr)
        h.image(strip, h.c_blur, 0, art=h.blur)
        h.image(strip, c_strip, 1)

        c_squad = g.color(FRIEND, 1.0) if e == 0 else g.arg_color(p + "Color")
        if role == "left":
            mark = pin3(lbox, H, H, (0, 0), (HDR_BAR, 0), (HDR_SKEW, H))
        elif role == "right":
            mark = pin3(rbox, H, H, (H - HDR_BAR, 0), (H, 0), (H - HDR_BAR - HDR_SKEW, H))
        else:
            mark = h.tripin(g.v2(0, 0), g.v2(1, 0), g.v2(0, 1.8 / H), parent=strip)
        h.image(mark, c_squad, 2)

        st_label = style("hdr%d" % e, FONT_CAPS, 13, c_squad)
        st_count = style("hdrCount", FONT_BODY, 18, g.color(TEXT, 1.0))
        label = dict(literal="YOUR SQUAD") if e == 0 else dict(arg=p + "Label")
        if role == "right":
            h.text(st_count, g.v2((8.0 - half) / H, (hy - 1.0) / H), anchor=g.v2(0.0, 0.5), arg=p + "Num", parent=lbox)
            h.text(st_label, g.v2((H - half - HDR_BAR - 8.0) / H, hy / H), anchor=g.v2(1.0, 0.5), parent=rbox, **label)
        else:
            lead = HDR_BAR if role == "left" else 0.0
            edge = half if role == "left" else 0.0
            h.text(st_label, g.v2((edge + lead + 8.0) / H, hy / H), anchor=g.v2(0.0, 0.5), parent=lbox, **label)
            h.text(st_count, g.v2((H + edge - 8.0) / H, (hy - 1.0) / H), anchor=g.v2(1.0, 0.5), arg=p + "Num", parent=rbox)

    # -- VS marks: bare text with a dark outline and shadow ---------------------------
    st_vs = style("vs", FONT_BODY, 22, g.color(TEXT, 1.0), offset=1.5, blur=3.5)
    for v in range(VS_SLOTS):
        h.text(st_vs, g.arg_v2("vs%dPos" % v), anchor=h.anchor_c, literal="VS", layer=8)

    # -- clock plate under the minimap ------------------------------------------------
    plate = h.transform(g.arg_v2("plateOrg"), g.size(PLATE_W, PLATE_H))
    PW, PH = PLATE_W, PLATE_H

    # the cut corner: a big parallelogram whose one edge runs along the cut
    SPAN = 1000.0
    helper = box(plate, PW / 2.0, PH / 2.0, SPAN, SPAN, PW, PH, anchor=h.anchor_c)
    off_x, off_y = SPAN / 2.0 - PW / 2.0, SPAN / 2.0 - PH / 2.0
    line = PW + PH - PLATE_CUT
    # corner order keeps the clip's winding positive, like every other clip here
    p1 = (line + 400.0, -400.0)
    p2 = (line - 400.0, 400.0)
    p3 = (p1[0] - 600.0, p1[1] - 600.0)
    cut = pin3(helper, SPAN, SPAN, *((x + off_x, y + off_y) for x, y in (p1, p2, p3)))

    body = box(plate, 0.0, 0.0, PW, PH, PW, PH)
    h.image(body, h.c_blur, 0, art=h.blur, clip=cut)
    h.image(body, g.color(srgb('090b0e'), 0.74), 1, clip=cut)

    c_accent = g.arg_color("accent")
    for x, y, w, hh in ((0, 0, PW, 1), (0, 0, 1, PH), (PW - 1, 0, 1, PH - PLATE_CUT), (0, PH - 1, PW - PLATE_CUT, 1)):
        h.image(box(plate, x, y, w, hh, PW, PH), c_accent, 3)
    h.image(pin3(plate, PW, PH, (PW - PLATE_CUT, PH), (PW, PH - PLATE_CUT), (PW - PLATE_CUT - 0.7, PH - 0.7)), c_accent, 3)

    x0, x1 = PLATE_PAD, PW - PLATE_PAD
    h.text(style("title", FONT_CAPS, 12, g.color(GREY, 1.0)), g.v2(x0 / PW, 21.0 / PH), anchor=g.v2(0.0, 0.5), arg="title", parent=plate)
    h.text(style("clock", FONT_BODY, 36, g.arg_color("clockColor")), g.v2(x1 / PW, 21.0 / PH), anchor=g.v2(1.0, 0.5), arg="clock", parent=plate)
    h.text(style("clockWord", FONT_BODY, 24, g.arg_color("clockColor")), g.v2(x1 / PW, 21.0 / PH), anchor=g.v2(1.0, 0.5), arg="clockWord", parent=plate)

    ry = 48.0
    h.text(style("ringL", FONT_CAPS, 16, c_accent), g.v2(x0 / PW, ry / PH), anchor=g.v2(0.0, 0.5), arg="ringLabel", parent=plate)
    h.text(style("ringT", FONT_BODY, 20, g.color(srgb('d9dde2'), 1.0)), g.v2(x1 / PW, ry / PH), anchor=g.v2(1.0, 0.5), arg="ringTime", parent=plate)
    h.text(style("sub", FONT_CAPS, 14, c_accent), g.v2(0.5, ry / PH), anchor=h.anchor_c, arg="subLine", parent=plate)

    h.image(box(plate, x0, TRACK_Y, x1 - x0, TRACK_H, PW, PH), g.color(WHITE, 0.12), 2)
    fill = h.tripin(g.v2(x0 / PW, TRACK_Y / PH), g.arg_v2("ringFillTR"), g.v2(x0 / PW, (TRACK_Y + TRACK_H) / PH), parent=plate)
    h.image(fill, c_accent, 3)

    st_pill = style("pill", FONT_CAPS, 12, g.color(GREY, 1.0))
    h.text(st_pill, g.v2(x0 / PW, 85.0 / PH), anchor=g.v2(0.0, 0.5), arg="scoreText", parent=plate)
    h.text(st_pill, g.v2(114.0 / PW, 85.0 / PH), anchor=g.v2(0.0, 0.5), arg="winsText", parent=plate)

    return h.save(NAME)


def defaults(name=NAME):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(root, "examples", name, name + ".args.json")
    return json.load(open(p, encoding="utf-8"))


if __name__ == "__main__":
    build()
