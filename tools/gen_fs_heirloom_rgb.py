"""fs_heirloom_rgb: plate behind the Lab > Mods heirloom colour selector.

Draw only. The interactive parts are VGUI controls laid over it by lab_mods.res
(retail settings_color_slider for hue/shade, reticle_palette swatches, RGB text
entries); this RUI draws the frame, the current/previous colour chips and the
RGB readout. Colours are runtime args (they cannot
be baked through the bridge), so the script sets every one on show.

Layout, in element pixels (lab_mods.res pins the controls to the same numbers).
The sliders keep the retail ColorSlider size: its art is anchored to the control's
right edge at its native width, so a narrower control pushes the bar outside.
  sliders    x 20, y 50, retail size, stacked 8 apart   (VGUI)
  chips      x 20..206, y 228..288   readout right of them
  swatches   x 360 + 62*i, y 232, 52x52                 (VGUI)
  rgb fields x 880..1010, y 245                         (VGUI)

  py -3 gen_fs_heirloom_rgb.py  -> examples/fs_heirloom_rgb/fs_heirloom_rgb.json
"""

import gen_fs_mrec as m

NAME = "fs_heirloom_rgb"
W, H = 1040.0, 300.0
NAMES = [NAME]


def build():
    m.CANVAS_W, m.CANVAS_H = W, H
    hud = m.Hud()
    g = hud.g

    c_plate = g.color(m.CARD, 0.62)
    c_band = g.color(m.WHITE, 0.06)
    c_frame = g.color(m.WHITE, 0.35)
    c_current = g.arg_color("currentColor")
    c_previous = g.arg_color("previousColor")

    hud.rect(0, 0, W, H, c_plate, 0)
    hud.rect(0, 0, W, 40, c_band, 1)
    hud.rect(0, 40, W, 1, hud.c_rule, 2)
    hud.rect(0, 0, 3, H, c_current, 2)

    hud.rect(20, 228, 150, 60, c_current, 2)
    hud.rect(170, 228, 36, 60, c_previous, 2)
    hud.rect(170, 228, 1, 60, c_frame, 3)
    for x, y, w, h in ((20, 228, 186, 1), (20, 287, 186, 1), (20, 228, 1, 60), (205, 228, 1, 60)):
        hud.rect(x, y, w, h, c_frame, 3)

    title = hud.style("title", m.FONT_BODY, 24, hud.c_text)
    readout = hud.style("readout", m.FONT_CAPS, 18, hud.c_sub)
    hud.text(title, g.px(20, 20), anchor=g.v2(0.0, 0.5), arg="title", layer=4)
    hud.text(readout, g.px(226, 258), anchor=g.v2(0.0, 0.5), arg="rgbText", layer=4)

    g.args["title"] = "NEBULA COLOR"
    return hud.save(NAME)


def defaults(name):
    return m.defaults(name)


if __name__ == "__main__":
    build()
