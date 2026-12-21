#include "RuiNodeEditor/RuiTarget.h"

static void WriteGlobals(std::ostream& hdr, RuiTarget_t target) {
	hdr << "// UiScriptSysVars_s -- engine globals passed to ruiFunc\n";
	hdr << "struct RuiGlobals {\n";
	hdr << "\tchar _localFromWorld[0x30];      // +0x00\n";
	hdr << "\tVector3 camOrgLocal;             // +0x30\n";
	hdr << "\tVector3 localPlayerPos;          // +0x3C\n";
	hdr << "\tfloat screenWidth;               // +0x48\n";
	hdr << "\tfloat screenHeight;              // +0x4C\n";
	hdr << "\tchar _viewProjMtx[0x40];         // +0x50\n";
	hdr << "\tuint64_t wallTime;               // +0x90\n";
	hdr << "\tfloat currentTime;               // +0x98\n";
	hdr << "\tfloat uiTime;                    // +0x9C\n";
	hdr << "\tfloat killReplayChangeTime;      // +0xA0\n";
	hdr << "\tint killReplayIsWatching;        // +0xA4\n";
	hdr << "\tint playerIsUsingController;     // +0xA8\n";
	hdr << "\tint playerIsAlive;               // +0xAC\n";
	hdr << "\tint playerIsSpectator;           // +0xB0\n";
	hdr << "\tint playerHasOpenMenu;           // +0xB4\n";
	hdr << "\tint playerIsPhaseShifted;        // +0xB8\n";
	hdr << "\tint playerIsOneHanded;           // +0xBC\n";
	hdr << "\tfloat globalAdsFrac;             // +0xC0\n";
	hdr << "\tint playerSniperScopeEquipped;   // +0xC4\n";
	hdr << "\tint playerIsViewingDeathScreen;  // +0xC8\n";
	hdr << "\tint playerIsPureSpectator;       // +0xCC\n";
	hdr << "\tint playerIsThirdPerson;         // +0xD0\n";
	hdr << "\tint playerIsDrivingHoverVehicle; // +0xD4\n";
	hdr << "\tfloat playerCrosshairADSFrac;    // +0xD8\n";
	hdr << "\tVector3 gameFriendlyTeamColor;   // +0xDC\n";
	hdr << "\tVector3 gameEnemyTeamColor;      // +0xE8\n";
	hdr << "\tVector3 gamePartyTeamColor;      // +0xF4\n";
	hdr << "\tfloat gameAnnouncementChangeTime; // +0x100\n";
	hdr << "\tint gameAnnouncementIsActive;    // +0x104\n";
	if (target == RuiTarget_t::S30) {
		// Read by S30 retail RUIs; meaning not yet identified.
		hdr << "\tint field_108;                   // +0x108\n";
		hdr << "\tint nxMode;                      // +0x10C\n";
	}
	else {
		hdr << "\tint nxMode;                      // +0x108\n";
		hdr << "\tint _padding;                    // +0x10C\n";
	}
	hdr << "};\n";
	hdr << "static_assert(offsetof(RuiGlobals, currentTime) == 0x98);\n";
	hdr << "static_assert(offsetof(RuiGlobals, gameAnnouncementIsActive) == 0x104);\n";
	hdr << "static_assert(offsetof(RuiGlobals, nxMode) == " << (target == RuiTarget_t::S30 ? "0x10C" : "0x108") << ");\n\n";
}

static void WriteFunctions(std::ostream& hdr, RuiTarget_t target) {
	hdr << "// Engine UI_* table. Slot 0 kills the instance; slot 1 only hides it.\n";
	hdr << "struct RuiFunctions_t {\n";
	hdr << "\tvoid  (*Die)(RuiInstance* inst);\n";
	hdr << "\tvoid  (*SetHidden)(RuiInstance* inst);\n";
	hdr << "\tvoid  (*SetErrorWithReason)(RuiInstance* inst, const char* msg);\n";
	hdr << "\t__m128* (*GetTransformSize)(RuiInstance* inst);\n";
	hdr << "\t__m128 (*GetTextSize)(RuiInstance* inst, int renderJobByteOffset, int cacheIdx);\n";
	hdr << "\tvoid* GetGroupSize;\n";
	hdr << "\tvoid  (*executeTransform)(RuiInstance* inst, int transformDataSize);\n";
	hdr << "\tvoid  (*executeTransformAndResize)(RuiInstance* inst, int transformDataSize);\n";
	hdr << "\tconst char* (*SNPrintF)(RuiInstance* inst, const char* fmt, ...);\n";
	hdr << "\tconst char* (*Localize)(RuiInstance* inst, const char* key, int64_t a3, int64_t a4, int64_t a5, int64_t a6, int64_t a7);\n";
	hdr << "\tconst char* (*ToUpper)(RuiInstance* inst, char* text);\n";
	hdr << "\tconst char* (*FormatNumber)(RuiInstance* inst, const char* fmt, float n);\n";
	hdr << "\tconst char* (*LocalizeNumber)(RuiInstance* inst, float number);\n";
	hdr << "\tconst char* (*FormatAndLocalizeNumber)(RuiInstance* inst, const char* fmt, float number);\n";
	hdr << "\tbool  (*IsLanguageRTL)();\n";
	hdr << "\tbool  (*IsLanguageCJK)();\n";
	hdr << "\t__m128 (*SrgbToLinear)(__m128 c);\n";
	hdr << "\tfloat (*SinNorm)(RuiInstance* inst, float val);\n";
	hdr << "\tfloat (*Atan2Norm)(RuiInstance* inst, float y, float x);\n";
	hdr << "\tfloat (*RandomFloat)(RuiInstance* inst, float min, float max);\n";
	hdr << "\t__m128 (*ProjectWorldPoint)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\t__m128 (*LetterboxSize)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\t__m128 (*NestedUiSize)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tint32_t (*LoadAsset)(RuiInstance* inst, int prevValue, const char* imageName, uint64_t optionalHash);\n";
	if (target == RuiTarget_t::S30) {
		hdr << "\tbool  (*AssetStateBelow2)(int assetHandle);\n";
		hdr << "\tvoid* AssetHandleOp;\n";
	}
	hdr << "\tconst char* (*ImageToIconString)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tfloat (*Animate1D)(RuiInstance* inst, int animIdx, float time);\n";
	hdr << "\t__m128 (*Animate2D)(RuiInstance* inst, int animIdx, float time);\n";
	hdr << "\t__m128 (*Animate3D)(RuiInstance* inst, int animIdx, float time);\n";
	hdr << "\t__m128 (*Animate4D)(RuiInstance* inst, int animIdx, float time);\n";
	hdr << "\t__m128 (*NestedUiFinalSize)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tuint16_t (*UiFontNameHash)(const char* str);\n";
	hdr << "\t__m128 (*GetKeyColor)(RuiInstance* inst, int colorId, int mode);\n";
	hdr << "\tfloat (*GetViewportScale)(RuiInstance* inst);\n";
	hdr << "\t__m128 (*NestedUiAutoSize)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tfloat (*FlexGetRemainingSpace)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tfloat (*FlexGetWidgetSize)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tfloat (*EstimateTextWidth)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\t__m128 (*ProjectionHelper)(int64_t a1, int64_t a2, __m128 a3, __m128 a4, __m128* a5);\n";
	hdr << "\tfloat (*GetArrowRotation)(RuiInstance* inst, int64_t a2);\n";
	hdr << "\tvoid  (*Msg)();\n";
	hdr << "\tuint32_t (*HashString)(const char* str);\n";
	for (int i = 0; i < 7; i++)
		hdr << "\tconst char* (*GetLocString" << i << ")(RuiInstance* inst, int64_t a2);\n";
	hdr << "};\n";

	const bool s30 = target == RuiTarget_t::S30;
	hdr << "static_assert(offsetof(RuiFunctions_t, GetTextSize) == 0x20);\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, executeTransform) == 0x30);\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, NestedUiSize) == 0xB0);\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, LoadAsset) == 0xB8);\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, UiFontNameHash) == " << (s30 ? "0x100" : "0xF0") << ");\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, HashString) == " << (s30 ? "0x150" : "0x140") << ");\n";
	hdr << "static_assert(offsetof(RuiFunctions_t, GetLocString0) == " << (s30 ? "0x158" : "0x148") << ");\n";
	hdr << "static_assert(sizeof(RuiFunctions_t) == " << (s30 ? "0x190" : "0x180") << ");\n";
}

void RuiTarget_WriteHeaders(std::ostream& hdr, RuiTarget_t target) {
	hdr << "#pragma once\n";
	hdr << "// Auto-generated by SERE (target " << RuiTarget_Name(target) << ") - do not edit manually\n";
	hdr << "#include <stdint.h>\n";
	hdr << "#include <stddef.h>\n";
	hdr << "#include <cmath>\n";
	hdr << "#include <immintrin.h>\n\n";
	hdr << "typedef unsigned char _BYTE;\n";
	hdr << "typedef uint64_t _QWORD;\n";
	hdr << "typedef uint32_t _DWORD;\n";
	hdr << "typedef uint16_t _WORD;\n";
	hdr << "struct _OWORD { uint64_t lo; uint64_t hi; };\n\n";
	hdr << "struct Vector2 { float x, y; Vector2()=default; Vector2(float x_,float y_):x(x_),y(y_){} };\n";
	hdr << "struct Vector3 { float x, y, z; Vector3()=default; Vector3(float x_,float y_,float z_):x(x_),y(y_),z(z_){} };\n";
	hdr << "struct Color { float r, g, b, a; Color()=default; Color(float r_,float g_,float b_,float a_):r(r_),g(g_),b(b_),a(a_){} };\n\n";
	hdr << "struct RuiInstance;\n\n";
	WriteGlobals(hdr, target);
	WriteFunctions(hdr, target);
}
