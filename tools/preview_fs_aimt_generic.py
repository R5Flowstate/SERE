"""Layout check for any fs_aimt RUI: every colour arg filled, every string arg shows its
own name, every vec2 arg parked off screen. Catches overlaps and clipped text without
the script's state logic.

  py -3 preview_fs_aimt_generic.py <outdir> [rui ...]
"""
import base64
import io
import json
import os
import sys

from PIL import Image

import gen_fs_aimt as L
from build_ui_fs import rpc, ensure_sere

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    out = sys.argv[1]
    names = sys.argv[2:] or L.NAMES
    ensure_sere()
    os.makedirs(out, exist_ok=True)
    for name in names:
        graph = json.load(open(os.path.join(ROOT, "examples", name, name + ".json"), encoding="utf-8"))
        args = dict(L.defaults(name))
        for n in graph["Nodes"]:
            if n.get("Category") != "Argument":
                continue
            a = n["ArgName"]
            if n["Name"] == "Color Arg":
                args[a] = [0.6, 0.6, 0.65, 0.55]
            elif n["Name"] == "String Arg":
                args[a] = a
            elif n["Name"] == "Vector2 Arg":
                args[a] = [-2.0, -2.0]
        rpc("graph.set", {"graph": graph})
        rpc("args.set", {"args": args})
        png = base64.b64decode(rpc("preview.png", {})["png_base64"])
        Image.open(io.BytesIO(png)).save(os.path.join(out, name + ".png"))
        print("ok", name)


if __name__ == "__main__":
    main()
