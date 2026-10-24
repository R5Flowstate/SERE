"""Build every custom RUI into ONE pak + ONE module: ui_fs.rpak / ui_fs.dll.

The engine resolves a RUI's code with Pak_GetProcAddress(pak, ui->name), so one
module can serve any number of RUIs as long as each exports a function named
after its asset. One pak also means one HAS_MODULE allowlist entry instead of
one per RUI.

SERE stays a single-graph editor: it is driven over its control bridge to emit
the per-graph .ruip + .cpp, and this script does the combine, pack and deploy.
The script starts SERE itself when nothing answers on the bridge; a bridge export
never ships a per-graph pak, whatever the editor's AutoDeploy setting says.

  python build_ui_fs.py            build + deploy
  python build_ui_fs.py --no-deploy
"""

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import sere_paths
import gen_fs_recoil_practice as _rcl
import gen_fs_mrec as _mrec
import gen_fs_demo as _demo
import gen_fs_mapedit as _me
import gen_fs_scenarios_hud as _scn
import gen_fs_input as _inp
import gen_fs_heirloom_rgb as _hrgb
import gen_fs_aimt as _aimt
import gen_fs_mods as _mods
import gen_fs_lobby as _lobby
import gen_fs_lab_coll as _labcoll

BRIDGE = sere_paths.get('bridge')
SERE_ROOT = sere_paths.get('sereRoot')
REPAK = sere_paths.get('repakExe', required=True)
DEPLOY = sere_paths.get('deployDir')
WORK = os.path.join(SERE_ROOT, 'work', 'ui_fs')
PAK_NAME = 'ui_fs'

VCVARS_CANDIDATES = [
    sere_paths.get('vcvars'),
    r'C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat',
    r'C:\Program Files\Microsoft Visual Studio\2022\Professional\VC\Auxiliary\Build\vcvars64.bat',
]

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def graph_of(name):
    """A RUI's graph: this repo's ruis/ first, then a SERE examples/ tree."""
    local = os.path.join(_REPO, 'ruis', name, name + '.json')
    if os.path.exists(local):
        return local
    return os.path.join(SERE_ROOT, 'examples', name, name + '.json')


# Every RUI that ships inside ui_fs. `defaults` are baked as the asset's initial
# values; script overrides them at runtime with RuiSet*.
RUIS = [
    {
        "name": "fs_1v1_lobbyinfo",
        "graph": graph_of('fs_1v1_lobbyinfo'),
        "blurMask": sere_paths.art('shipped', '1v1_lobbyinfo_blur_mask.png'),
        # cardImage cannot be baked: SERE's image picker only holds names in
        # its local registry and rewrites anything else to "missing". The
        # client script sets it right after RuiCreate, like logoImage.
        "defaults": {"headerText": "", "countText": "",
                     "logoImage": "rui/flowstatecustom/1v1",
                     "queueTitle": "", "queueFilter": "",
                     "queueFilterAny": "", "graceText": "",
                     "lockClosedImage": "rui/menu/buttons/large_lock",
                     "lockOpenImage": "rui/menu/buttons/unlocked",
                     "queueInputIcon": "rui/menu/crossplatform/controller",
                     "queuePadIcon": "rui/menu/crossplatform/controller"},
    },
    {
        # FSLeaderboard frame: blur, dark fill, header band and edge bar with a
        # chamfered corner. Widget quads are the shape, so no mask gate.
        "name": "fs_lb_frame",
        "graph": graph_of('fs_lb_frame'),
        "defaults": {},
    },
    {
        # 1v1 settings board: same frame at 980x560 (tools/gen_fs_frame.py).
        "name": "fs_1v1_settings_frame",
        "graph": graph_of('fs_1v1_settings_frame'),
        "defaults": {},
    },
    {
        # Prebuilt RSX ui export. Data offsets are baked, so asset and ruiFunc must move together.
        "name": "mantle_boost",
        "prebuilt": {
            "json": os.path.join(SERE_ROOT, 'prebuilt', 'mantle_boost', 'mantle_boost.json'),
            "cpp": os.path.join(SERE_ROOT, 'prebuilt', 'mantle_boost', 'mantle_boost.cpp'),
        },
    },
    {
        # Prebuilt RSX ui export (stock guid). Data offsets are baked, so asset and ruiFunc move together.
        "name": "ash_dash_meter",
        "prebuilt": {
            "json": os.path.join(SERE_ROOT, 'prebuilt', 'ash_dash_meter', 'ash_dash_meter.json'),
            "cpp": os.path.join(SERE_ROOT, 'prebuilt', 'ash_dash_meter', 'ash_dash_meter.cpp'),
        },
    },
    {
        # Recoil practice live HUD (tools/gen_fs_recoil_practice.py).
        # Script parks unused slots at (-2,-2); the baked default must match.
        "name": "fs_recoil_practice",
        "graph": graph_of('fs_recoil_practice'),
        "defaults": _rcl.defaults('fs_recoil_practice'),
    },
    {
        # Recoil practice deep mode card.
        "name": "fs_recoil_deep",
        "graph": graph_of('fs_recoil_deep'),
        "defaults": _rcl.defaults('fs_recoil_deep'),
    },
    {
        # Movement recorder HUD (tools/gen_fs_mrec.py). Colours are runtime args.
        "name": "fs_mrec_panel",
        "graph": graph_of('fs_mrec_panel'),
        "defaults": _mrec.defaults('fs_mrec_panel'),
    },
    {
        # Map editor build panel (tools/gen_fs_mrec.py). Colours are runtime args.
        "name": "fs_mapedit_hud",
        "graph": graph_of('fs_mapedit_hud'),
        "defaults": _mrec.defaults('fs_mapedit_hud'),
    },
    {
        # Key caps for the build panel's transform rows (embedded key budget split).
        "name": "fs_mapedit_keys",
        "graph": graph_of('fs_mapedit_keys'),
        "defaults": _mrec.defaults('fs_mapedit_keys'),
    },
    *[
        {
            # Replay HUD (tools/gen_fs_demo.py): transport bar, info layer, free camera panel.
            "name": n,
            "graph": graph_of(n),
            "defaults": _demo.defaults(n),
        }
        for n in _demo.NAMES
    ],
    *[
        {
            # Map editor model browser + build hotbar (tools/gen_fs_mapedit.py). Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _me.defaults(n),
        }
        for n in _me.NAMES
    ],
    {
        # Zone Wars fight HUD (tools/gen_fs_scenarios_hud.py). Colours are runtime args.
        "name": "fs_scenarios_hud",
        "graph": graph_of('fs_scenarios_hud'),
        "defaults": _scn.defaults(),
    },
    {
        "name": "fs_1v1_vs",
        "graph": graph_of('fs_1v1_vs'),
        # Blur is shaped by widget quads, so a geometry change can silently put
        # blur outside the panel. Gate every build against the painted mask.
        "blurMask": sere_paths.art('shipped', '1v1_bg_blur_mask_cafe.png'),
        "defaults": {
            "basicImage": "rui/flowstate_custom/1v1_bg",
            "enemyPosition": "", "playerPosition": "",
            "enemyName": "", "playerName": "",
            "enemyKills": "0", "enemyDeaths": "0",
            "enemyDamage": "0", "enemyLatency": "0",
            "playerKills": "0", "playerDeaths": "0",
            "playerDamage": "0", "playerLatency": "0",
            "lockLocked": "", "lockAny": "",
            "playerInputIcon": "rui/menu/crossplatform/pc",
            "enemyInputIcon": "rui/menu/crossplatform/pc",
            "lockIcon": "rui/menu/buttons/unlocked",
        },
    },
    *[
        {
            # Input overlay (tools/gen_fs_input.py): keyboard + mouse, Xbox and DualSense. Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _inp.defaults(n),
        }
        for n in _inp.NAMES
    ],
    {
        # Lab > Mods heirloom colour selector plate (tools/gen_fs_heirloom_rgb.py). Colours are runtime args.
        "name": "fs_heirloom_rgb",
        "graph": graph_of('fs_heirloom_rgb'),
        "defaults": _hrgb.defaults('fs_heirloom_rgb'),
    },
    *[
        {
            # Aim Trainer 2.0 menus, results, pause, editor and HUD (tools/gen_fs_aimt.py). Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _aimt.defaults(n),
        }
        for n in _aimt.NAMES
    ],
    *[
        {
            # Lobby > Mods tab: browse, detail, installed, downloads (tools/gen_fs_mods.py). Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _mods.defaults(n),
        }
        for n in _mods.NAMES
    ],
    *[
        {
            # Lobby tabs: Play overlay, mode select, patch notes, servers, create, credits,
            # local match card (tools/gen_fs_lobby.py). Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _lobby.defaults(n),
        }
        for n in _lobby.NAMES
    ],
    *[
        {
            # Lab > Collection: custom content browser and item card (tools/gen_fs_lab_coll.py). Colours are runtime args.
            "name": n,
            "graph": graph_of(n),
            "defaults": _labcoll.defaults(n),
        }
        for n in _labcoll.NAMES
    ],
    {
        # Halo scope overlay (tools/gen_fs_halo_scope.py): letterboxed art + black bars.
        # Colours default to zero alpha; script fades them with the zoom fraction.
        "name": "fs_halo_scope",
        "graph": graph_of('fs_halo_scope'),
        "defaults": {"scopeImage": "rui/flowstate_custom/battlerifle_ads"},
    },
]


# Arenas RUIs S21 does not ship, as prebuilt ruiFunc bodies (skipped when prebuilt/ is absent).
ARENAS_RUIS = ['arenas_intro', 'gamestate_info_fullmap_arenas', 'gamestate_info_arenas', 'gamestate_arenas_nested', 'arenas_round_summary_score', 'arenas_weapon_button', 'arenas_buy_button', 'arenas_optic_slot', 'arenas_round_summary_score_pip', 'arenas_text_label', 'arenas_round_summary_tie_pip', 'arenas_weapon_tab', 'arenas_basic_image', 'arenas_player_loadout', 'arenas_equipment_icon', 'arenas_total_materials', 'arenas_round_summary_triangle_frame', 'arenas_airdrop_preview']
RUIS += [
    {
        "name": n,
        "prebuilt": {
            "json": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.json'),
            "cpp": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.cpp'),
        },
    }
    for n in ARENAS_RUIS
]

# Lifeline D.O.C. RUIs S21 lacks, prebuilt the same way.
LIFELINE_RUIS = ['meddrone_is_following_you_rui', 'meddrone_targeting_rui', 'ally_drone_leashed_hud']
RUIS += [
    {
        "name": n,
        "prebuilt": {
            "json": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.json'),
            "cpp": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.cpp'),
        },
    }
    for n in LIFELINE_RUIS
]
# Sparrow RUIs S21 lacks, prebuilt the same way.
SPARROW_RUIS = ['mantle_launch', 'in_world_targeted_speed_boost', 'in_world_sparrow_ult_icon', 'scan_marker_hitlist']
RUIS += [
    {
        "name": n,
        "prebuilt": {
            "json": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.json'),
            "cpp": os.path.join(SERE_ROOT, 'prebuilt', n, n + '.cpp'),
        },
    }
    for n in SPARROW_RUIS
]
LIFTED_RUIS = ARENAS_RUIS + LIFELINE_RUIS + SPARROW_RUIS


# Art a prebuilt RUI needs that S21 does not already carry. GUID is StringToGuid of ui_image/<path>.rpak.
IMAGES = [
    # Images the prebuilt Sparrow RUIs load that S21 does not carry (unnamed ones keep their GUID).
    {
        "path": "rui/hud/character_abilities/sparrow_wall_launch",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'mantle_launch', 'images', 'sparrow_wall_launch.uiia'),
        "guid": "0x5ED77466F7FD10E5",
    },
    {
        "path": "lifted/0x78182C8CADE83F92",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'scan_marker_hitlist', 'images', '0x78182C8CADE83F92.uiia'),
        "guid": "0x78182C8CADE83F92",
    },
    {
        "path": "rui/hud/crosshairs/superglide_hud_bracket",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'mantle_boost', 'images',
                             'superglide_hud_bracket.uiia'),
        "guid": "0xA74A654ECAE97BF5",
    },
    {
        "path": "rui/hud/crosshairs/superglide_hud_ring",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'mantle_boost', 'images',
                             'superglide_hud_ring.uiia'),
        "guid": "0x58813072CE39F74D",
    },
    {
        # One-segment fill slab the ash_dash_meter ruiFunc loads by this guid; the widget stretches it per segment.
        "path": "rui/hud/Ash/dash_bar_fill",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'ash_dash_meter', 'images', 'dash_bar_fill.uiia'),
        "guid": "0xED041866ADFA0B0F",
    },
    {
        # Thin 512px ring, stretched per degree ring by the recoil practice RUIs.
        "path": "rui/hud/crosshairs/vkp_ring",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'vkp', 'vkp_ring.uiia'),
        "guid": "0x3D98AD851B9027FD",
    },
    {
        "path": "rui/hud/gamestate/fps_swings",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'arenas_images', 'fps_swings.uiia'),
        "guid": "0x22605CCA777B9E99",
    },
    {
        "path": "rui/hud/player_info/player_info_equipment_bracket",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'arenas_images', 'player_info_equipment_bracket.uiia'),
        "guid": "0x36CCB2E6A053A78B",
    },
    {
        "path": "rui/hud/player_info/player_info_equipment_bg_bracketless",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'arenas_images', 'player_info_equipment_bg_bracketless.uiia'),
        "guid": "0xAC8A670876789A69",
    },
    {
        "path": "rui/arenas/arenas_store_weapon_box_discount",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'arenas_images', 'arenas_store_weapon_box_discount.uiia'),
        "guid": "0xFB64CA646AF78209",
    },
    # Images the prebuilt Lifeline RUIs load that S21 does not carry (unnamed ones keep their GUID).
    {
        "path": "lifted/0x0358D60B3C5D0668",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x0358D60B3C5D0668.uiia'),
        "guid": "0x0358D60B3C5D0668",
    },
    {
        "path": "lifted/0x4D1ACEC18D3DDFF2",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x4D1ACEC18D3DDFF2.uiia'),
        "guid": "0x4D1ACEC18D3DDFF2",
    },
    {
        "path": "lifted/0x2661213DF71553C1",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x2661213DF71553C1.uiia'),
        "guid": "0x2661213DF71553C1",
    },
    {
        "path": "lifted/0x32A3A6DF82115D37",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x32A3A6DF82115D37.uiia'),
        "guid": "0x32A3A6DF82115D37",
    },
    {
        "path": "lifted/0x01ECBA27F2B41515",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x01ECBA27F2B41515.uiia'),
        "guid": "0x01ECBA27F2B41515",
    },
    {
        "path": "lifted/0x27B885FAE14D9D53",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x27B885FAE14D9D53.uiia'),
        "guid": "0x27B885FAE14D9D53",
    },
    {
        "path": "lifted/0x26E8A765AD3DC6CA",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x26E8A765AD3DC6CA.uiia'),
        "guid": "0x26E8A765AD3DC6CA",
    },
    {
        "path": "rui/hud/tactical_icons/icon_tactical_lifeline_diamond_frame",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', 'icon_tactical_lifeline_diamond_frame.uiia'),
        "guid": "0x6F87BF17166DD8F3",
    },
    {
        "path": "lifted/0x6803A5DB33B1C73B",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x6803A5DB33B1C73B.uiia'),
        "guid": "0x6803A5DB33B1C73B",
    },
    {
        "path": "lifted/0x339204A9D425DD9A",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x339204A9D425DD9A.uiia'),
        "guid": "0x339204A9D425DD9A",
    },
    {
        "path": "lifted/0x197CB9141EE25A8E",
        "uiia": os.path.join(SERE_ROOT, 'prebuilt', 'lifeline_images', '0x197CB9141EE25A8E.uiia'),
        "guid": "0x197CB9141EE25A8E",
    },
    # Controller line art, thumb caps and press-fill shapes for the input overlay pads.
    *_inp.images(),
]


SERE_EXE = sere_paths.get('sereExe')
# Client side waits a little longer than the editor's own per-method limit, so the
# editor's timeout message (which names what the main thread is stuck on) arrives first.
RPC_TIMEOUT = {"export": 660}
RPC_TIMEOUT_DEFAULT = 150


def _post(method, params, timeout):
    body = json.dumps({"method": method, "params": params or {}}).encode()
    req = urllib.request.Request(BRIDGE, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def health():
    """Answered by the bridge's socket thread; None when nothing is listening."""
    try:
        return _post("health", None, 5)
    except (urllib.error.URLError, OSError):
        return None


def rpc(method, params=None):
    try:
        out = _post(method, params, RPC_TIMEOUT.get(method, RPC_TIMEOUT_DEFAULT))
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit("SERE bridge %s failed (%s); editor state: %s" % (method, e, health()))
    if not out.get("ok"):
        raise SystemExit("SERE bridge error on %s: %s" % (method, out.get("error")))
    return out


def ensure_sere():
    """Start SERE if nothing answers, then wait until its main thread is pumping."""
    h = health()
    if h is None:
        if not os.path.isfile(SERE_EXE):
            raise SystemExit("SERE is not running and %s does not exist (set sereExe)" % SERE_EXE)
        print('starting', SERE_EXE)
        subprocess.Popen([SERE_EXE], cwd=os.path.dirname(SERE_EXE), close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    deadline = time.time() + 180
    while time.time() < deadline:
        h = health()
        if h and h.get("editor") and not h.get("stalled"):
            return
        time.sleep(1)
    raise SystemExit("SERE bridge never became ready: %s" % h)


def export_one(rui):
    graph = json.load(open(rui["graph"], encoding='utf-8'))
    rpc("graph.set", {"graph": graph})
    live = rpc("health")["nodes"]
    if live != len(graph["Nodes"]):
        raise SystemExit("%s: SERE holds %d nodes, file has %d"
                         % (rui["name"], live, len(graph["Nodes"])))
    rpc("args.set", {"args": rui["defaults"]})
    started = time.time()
    msg = rpc("export", {"name": rui["name"]})["message"]
    print('  export:', msg)

    # Take the path SERE reports. Guessing a directory picks up a stale .ruip
    # from an earlier export and silently bakes its defaults into the pak.
    m = re.search(r'Exported:\s*(.+?\.ruip)', msg)
    if not m:
        raise SystemExit("%s: could not read the .ruip path out of %r"
                         % (rui["name"], msg))
    ruip = m.group(1).strip()
    base = os.path.dirname(ruip)
    if os.path.basename(base).lower() == 'ui':
        base = os.path.dirname(base)
    cpp = os.path.join(base, rui["name"] + '.cpp')
    for p in (ruip, cpp):
        if not os.path.exists(p):
            raise SystemExit("%s: %s missing" % (rui["name"], p))
        if os.path.getmtime(p) < started - 5:
            raise SystemExit("%s: %s is stale (not rewritten by this export)"
                             % (rui["name"], p))

    # The element size is baked into the asset. If the graph declares a canvas,
    # the package must carry exactly that, otherwise the editor's last canvas
    # was used and every normalised position still looks right while the aspect
    # is silently wrong.
    want = (graph.get("RuiWidth"), graph.get("RuiHeight"))
    if want[0] and want[1]:
        import struct
        got = struct.unpack_from('<ff', open(ruip, 'rb').read(), 16)
        if abs(got[0] - want[0]) > 0.5 or abs(got[1] - want[1]) > 0.5:
            raise SystemExit("%s: baked element %gx%g but the graph declares %gx%g"
                             % (rui["name"], got[0], got[1], want[0], want[1]))
        print('  element: %g x %g' % got)
    else:
        print('  WARNING: %s declares no RuiWidth/RuiHeight, element size is '
              'whatever the editor last had' % rui["name"])
    return base, ruip, cpp


def prepare_prebuilt(rui):
    """Package an RSX ui JSON export + hand-written ruiFunc into a .ruip."""
    src = rui["prebuilt"]
    base = os.path.dirname(src["json"])
    ruip = os.path.join(base, rui["name"] + '.ruip')
    conv = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'ui_json_to_ruip.py')
    r = subprocess.run([sys.executable, conv, src["json"], ruip],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(ruip):
        raise SystemExit("%s: ruip conversion failed: %s"
                         % (rui["name"], (r.stderr or r.stdout)[-2000:]))
    print('  ' + r.stdout.strip())

    import struct
    js = json.load(open(src["json"], encoding='utf-8'))
    got = struct.unpack_from('<ff', open(ruip, 'rb').read(), 16)
    want = (js["elementWidth"], js["elementHeight"])
    if abs(got[0] - want[0]) > 0.5 or abs(got[1] - want[1]) > 0.5:
        raise SystemExit("%s: baked element %gx%g but the export declares %gx%g"
                         % (rui["name"], got[0], got[1], want[0], want[1]))
    print('  element: %g x %g' % got)
    return base, ruip, src["cpp"]


def find_vcvars():
    for c in VCVARS_CANDIDATES:
        if os.path.exists(c):
            return c
    raise SystemExit("vcvars64.bat not found")


def sources_present(rui):
    if rui.get("prebuilt"):
        return all(os.path.exists(v) for v in rui["prebuilt"].values())
    return os.path.exists(rui["graph"])


def main():
    ensure_sere()
    if os.path.isdir(WORK):
        shutil.rmtree(WORK)
    os.makedirs(os.path.join(WORK, 'ui'))
    os.makedirs(os.path.join(WORK, 'build'))

    headers = None
    cpps = []
    for rui in RUIS:
        if not sources_present(rui):
            print('[%s] skipped, source not in this tree' % rui["name"])
            continue
        print('[%s]' % rui["name"])
        if rui.get("prebuilt"):
            base, ruip, cpp = prepare_prebuilt(rui)
        else:
            base, ruip, cpp = export_one(rui)
        shutil.copy2(ruip, os.path.join(WORK, 'ui', os.path.basename(ruip)))
        shutil.copy2(cpp, os.path.join(WORK, os.path.basename(cpp)))
        cpps.append(os.path.basename(cpp))
        if rui.get("blurMask"):
            gate = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'verify_blur_from_ruip.py')
            g = subprocess.run([sys.executable, gate, ruip, cpp, rui["blurMask"]],
                               capture_output=True, text=True)
            for line in g.stdout.strip().splitlines():
                print('  ' + line)
            if g.returncode != 0:
                if 'SPILL=' not in g.stdout:
                    raise SystemExit("%s: blur gate failed to run: %s"
                                     % (rui["name"], g.stderr[-2000:]))
                raise SystemExit("%s: blur spills outside the painted mask, "
                                 "refit with fit_blur_geom.py" % rui["name"])
        # Prebuilt entries must not contribute RuiHeaders.h; a stale copy shadows the live ABI.
        h = os.path.join(base, 'RuiHeaders.h')
        if not rui.get("prebuilt") and os.path.exists(h):
            headers = h
    for img in IMAGES:
        if not os.path.exists(img["uiia"]):
            print('[image] %s skipped, not in this tree' % img["path"])
            continue
        dst = os.path.join(WORK, 'ui_image', img["path"] + '.uiia')
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(img["uiia"], dst)
        print('[image] %s -> %s' % (img["path"], img["guid"]))

    if not headers:
        raise SystemExit("RuiHeaders.h not produced by any export")
    shutil.copy2(headers, os.path.join(WORK, 'RuiHeaders.h'))

    print('\ncompiling %s.dll from %d translation unit(s)' % (PAK_NAME, len(cpps)))
    log = os.path.join(WORK, 'cl_output.txt')
    batPath = os.path.join(WORK, '_build_dll.bat')
    with open(batPath, 'w', encoding='utf-8') as f:
        f.write('@echo off\r\n')
        f.write('call "%s" >nul 2>&1\r\n' % find_vcvars())
        f.write('cd /d "%s"\r\n' % WORK)
        f.write('cl /LD /O2 /EHsc /std:c++17 %s /Fe:%s.dll > "%s" 2>&1\r\n'
                % (' '.join(cpps), PAK_NAME, log))
    subprocess.run(['cmd', '/c', batPath], capture_output=True, text=True)
    dll = os.path.join(WORK, PAK_NAME + '.dll')
    if not os.path.exists(dll):
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("compile failed, see " + log)
    print('  ->', dll, os.path.getsize(dll), 'bytes')

    # Lifted bodies load constants with movaps; a lifted export that is not 16-aligned
    # faults on its first constant load (reported as an access violation at -1).
    import pefile
    pe = pefile.PE(dll)
    exports = {e.name.decode(): e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
    lifted = [n for n in exports if n.split('__')[0] in LIFTED_RUIS]
    misaligned = ['%s @ %#x' % (n, exports[n]) for n in lifted if exports[n] % 16]
    if misaligned:
        raise SystemExit('lifted exports not 16-aligned: ' + ', '.join(misaligned))
    print('  lifted exports 16-aligned: %d' % len(lifted))

    manifest = {
        "version": 8,
        "hasDynamicLibrary": True,
        # 0x20 is required by the S21 native loader or the pak is rejected.
        "headerFlags": 32,
        "name": PAK_NAME,
        "assetsDir": WORK.replace('\\', '/') + '/',
        "outputDir": os.path.join(WORK, 'build').replace('\\', '/') + '/',
        "buildDate": int(time.time()),
        "files": [{"_type": "ui", "_path": "ui/%s.rpak" % r["name"]}
                  for r in RUIS if sources_present(r)]
               + [{"_type": "uiia", "_path": "ui_image/%s.uiia" % i["path"],
                   "$guid": i["guid"]}
                  for i in IMAGES if os.path.exists(i["uiia"])],
    }
    mpath = os.path.join(WORK, PAK_NAME + '_repak.json')
    open(mpath, 'wb').write(json.dumps(manifest, indent=4).encode('utf-8'))

    print('packing')
    r = subprocess.run([REPAK, mpath], capture_output=True, text=True)
    pak = os.path.join(WORK, 'build', PAK_NAME + '.rpak')
    if not os.path.exists(pak):
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("repak failed")

    import struct
    b = open(pak, 'rb').read()
    flags = struct.unpack_from('<H', b, 6)[0]
    headPage = struct.unpack_from('<I', b, 0x88)[0]
    print("  -> %s %d bytes  flags=0x%04X  headPage=%d"
          % (pak, len(b), flags, headPage))
    if not flags & 0x20:
        raise SystemExit("pak header flag 0x20 missing, S21 will reject it")
    # SF_HEAD is 112B per RUI plus 64B per uiia. A 104-byte RUI stride means repak.exe is stale.
    nUi = sum(1 for r in RUIS if sources_present(r))
    nImg = sum(1 for i in IMAGES if os.path.exists(i["uiia"]))
    wantHead = 112 * nUi + 64 * nImg
    if headPage != wantHead:
        raise SystemExit("head page is %d, expected %d (%d ui x 112 + %d uiia x 64)"
                         % (headPage, wantHead, nUi, nImg))

    if '--no-deploy' in sys.argv:
        print('\nnot deploying (--no-deploy)')
        return
    shutil.copy2(pak, os.path.join(DEPLOY, PAK_NAME + '.rpak'))
    shutil.copy2(dll, os.path.join(DEPLOY, PAK_NAME + '.dll'))
    print('\ndeployed %s.rpak + %s.dll -> %s' % (PAK_NAME, PAK_NAME, DEPLOY))
    for r in RUIS:
        if sources_present(r):
            print('  contains ui/%s.rpak  (module export "%s")' % (r["name"], r["name"]))


if __name__ == '__main__':
    main()
