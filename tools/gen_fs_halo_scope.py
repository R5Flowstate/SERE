"""Halo scope overlay: ui/fs_halo_scope.rpak.

A fullscreen RUI. The 16:9 scope art always fits the screen height (layout
opcode 6, RigidCopyY), so the lens keeps its size on every aspect: narrower
screens (4:3, 5:4) crop the art's black sides, wider ones get the four black
bars that hang off the art rect, reaching 2x its width past each side.

Args: scopeImage (image), scopeColor and barColor (color; script drives the
alpha with the zoom fraction).

Usage: py gen_fs_halo_scope.py
"""

import json
import os
import sere_paths

NAME = "fs_halo_scope"
W, H = 1920.0, 1080.0
SIZE_MAX = 12000.0


def build():
    nodes, links = [], []

    def node(**kw):
        nodes.append(kw)
        return kw["Id"]

    def link(ln, lp, rn, rp):
        links.append({"LeftNode": ln, "LeftPin": lp, "RightNode": rn, "RightPin": rp})

    def vec2(i, x, y, py):
        return node(Name="Vector2 Constant", Category="Constant", Min=-2.0, Max=2.0,
                    Value_X=x, Value_Y=y, PosX=-1800, PosY=py, Id=i)

    def size(i, w, h, py):
        return node(Name="Size Constant", Category="Constant", Min=0.0, Max=SIZE_MAX,
                    Value_0=w, Value_1=0.0, Value_2=0.0, Value_3=h, PosX=-1800, PosY=py, Id=i)

    CENTER = vec2(1, 0.5, 0.5, 0)
    ART = size(2, W, H, 80)
    FRAME = node(Name="Transform 6", Category="Transform", PosX=-1500, PosY=0, Id=3)
    link(CENTER, "Value", FRAME, "Val_0")
    link(CENTER, "Value", FRAME, "Val_3")
    link(ART, "Value", FRAME, "Size")

    IMAGE = node(Name="Image Arg", Category="Argument", ArgName="scopeImage", PosX=-1800, PosY=200, Id=4)
    SCOPE_COLOR = node(Name="Color Arg", Category="Argument", ArgName="scopeColor", PosX=-1800, PosY=280, Id=5)
    BAR_COLOR = node(Name="Color Arg", Category="Argument", ArgName="barColor", PosX=-1800, PosY=360, Id=6)
    WHITE = node(Name="Asset Constant", Category="Constant", AssetName="white", PosX=-1800, PosY=440, Id=7)

    next_id = [100]
    py = [600]

    def widget(transform, asset, color, layer):
        wid = next_id[0]
        next_id[0] += 1
        node(Name="Render Image Image Mask", Category="Image Render", Layer=layer,
             PosX=-900, PosY=py[0], Id=wid)
        link(asset, "Value", wid, "Main Asset")
        link(color, "Value", wid, "Main Color")
        link(transform, "Out", wid, "Transform")

    def bar(cx, cy, w, h):
        # cx/cy are fractions of the art rect; w/h in art pixels
        a, b, t = next_id[0], next_id[0] + 1, next_id[0] + 2
        next_id[0] += 3
        vec2(a, cx, cy, py[0])
        size(b, w, h, py[0] + 60)
        node(Name="Transform 2", Category="Transform", PosX=-1200, PosY=py[0], Id=t)
        link(FRAME, "Out", t, "Parent")
        link(a, "Value", t, "Val_0")
        link(CENTER, "Value", t, "Val_3")
        link(b, "Value", t, "Size")
        widget(t, WHITE, BAR_COLOR, 0)
        py[0] += 160

    # left/right reach 2W past each side, top/bottom 2H past each edge
    bar(-1.0, 0.5, 2 * W, 5 * H)
    bar(2.0, 0.5, 2 * W, 5 * H)
    bar(0.5, -1.0, 5 * W, 2 * H)
    bar(0.5, 2.0, 5 * W, 2 * H)

    widget(FRAME, IMAGE, SCOPE_COLOR, 1)

    out = os.path.join(sere_paths.get("sereRoot"), "examples", NAME, NAME + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    doc = {"Nodes": nodes, "Links": links, "RuiWidth": W, "RuiHeight": H}
    with open(out, "wb") as f:
        f.write(json.dumps(doc, indent=2).encode("utf-8"))
    print("wrote", out, len(nodes), "nodes", len(links), "links")


if __name__ == "__main__":
    build()
