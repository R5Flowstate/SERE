# SERE (R5Flowstate)

**S**implified **E**ditor for **R**ui **E**lements — visual node editor for
Respawn RUI. This fork exports for **Season 21** and **Season 30**: both stamp
`ruiVersion=42` (V42.1 widget sizes) and preview loads S21/S30 `uiia` v2 /
font-v12 paks. Upstream SERE (RoyalBlue1) targets older RUI / uimg-era paks.

Upstream: [RoyalBlue1/SERE](https://github.com/RoyalBlue1/SERE).

## What this fork adds

- Export: `packageVersion=2`, **`ruiVersion=42`**, widget sizes
  `[28,50,30,30,48,14]`, S16 transform strides.
- Export target **S21** or **S30** (Settings > Export for). S30 emits the S30
  `RuiFunctions_t` table (adds `AssetStateBelow2` / `AssetHandleOp`, `0x190`
  bytes) and the S30 `RuiGlobals` (`nxMode` at `0x10C`).
- Preview: S21 `uiia` v2 images + font atlas v12 (not uimg).
- Auto RPak build via RePak after export.
- Transform / ellipse / asset / style-descriptor layouts fixed for S21.
- Full `RuiGlobals` emit, 28 global nodes, HSL preview, session system.

## Building

CMake + Visual Studio. Open the generated `SERE` project and build Release.
