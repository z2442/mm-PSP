#ifndef OOT_PORT_PSP_OOT_PSP_GFX_EXT_H
#define OOT_PORT_PSP_OOT_PSP_GFX_EXT_H

#include "ultra64/gbi.h"

#define OOT_PSP_HUD_ANCHOR_TAG 0x48554400U
#define OOT_PSP_VISMONO_TAG 0x4D4F4E4FU
/* Segment D points to the complete flex pose. The following NOOP carries
 * the matrix count in w0's low byte. The four bytes of w1 hold an optional
 * extended radius, its one-based matrix slot, base radius and command span.
 * Both radii use units of 128 in local coordinates. */
#define OOT_PSP_FLEX_BOUNDS_CMD 0x464C00U
#define OOT_PSP_SHADOW_CMD 0x534844U
#define OOT_PSP_FOG_PROJECTION_CMD 0x464F47U

/* Recover the original projected depth when foreground clipping uses a
 * shorter near plane: original_z/w = scale * current_z/w + offset. */
typedef struct OotPspFogProjection {
    float scale;
    float offset;
} OotPspFogProjection;

typedef enum OotPspHudAnchor {
    OOT_PSP_HUD_ANCHOR_NONE,
    OOT_PSP_HUD_ANCHOR_LEFT,
    OOT_PSP_HUD_ANCHOR_CENTER,
    OOT_PSP_HUD_ANCHOR_RIGHT,
} OotPspHudAnchor;

#define gOotPspSetHudAnchor(pkt, anchor) gDPNoOpTag((pkt), OOT_PSP_HUD_ANCHOR_TAG | (anchor))
#define gOotPspApplyVisMono(pkt) gDPNoOpTag((pkt), OOT_PSP_VISMONO_TAG)

/* NULL restores the unmodified fog curve, including on the overlay stream. */
#define gOotPspSetFogProjection(pkt, projection)     \
    do {                                           \
        Gfx* fogPkt = (pkt);                        \
        fogPkt->words.w0 = _SHIFTL(G_NOOP, 24, 8) | OOT_PSP_FOG_PROJECTION_CMD; \
        fogPkt->words.w1 = (uintptr_t)(projection); \
    } while (0)

/* A pointer-bearing NOOP extension, followed by the ordinary I8 texture load. */
#define gOotPspShadowMask(pkt, mask)                 \
    do {                                           \
        Gfx* shadowPkt = (pkt);                     \
        shadowPkt->words.w0 = _SHIFTL(G_NOOP, 24, 8) | OOT_PSP_SHADOW_CMD; \
        shadowPkt->words.w1 = (uintptr_t)(mask);    \
    } while (0)

/*
 * MM reuses the already-ordered VisMono renderer marker to request native GU
 * motion blur.  These colors are a private signature; the alpha byte remains
 * MM's original blur strength and env B carries the history-reset flag.
 */
#define MM_PSP_MOTION_BLUR_PRIM_R 0x4D
#define MM_PSP_MOTION_BLUR_PRIM_G 0x4D
#define MM_PSP_MOTION_BLUR_PRIM_B 0x42
#define MM_PSP_MOTION_BLUR_ENV_R  0x4C
#define MM_PSP_MOTION_BLUR_ENV_G  0x55
#define MM_PSP_MOTION_BLUR_RESET  0x01

/* Widescreen presentation queries implemented by the PSP renderer.
 * GetFullscreenAspectRatio returns the physical display aspect of the active
 * fullscreen viewport (for example 480/272 on the LCD, not exact 16:9).
 * GetHudPositionScale returns fullscreen aspect / (4:3): the factor that maps
 * full-width world-projected X offsets into centered 4:3 HUD pane offsets.
 * HudProjectedX applies that factor about the screen center to a screen X
 * coordinate (0..SCREEN_WIDTH, as returned by Actor_GetScreenPos), so 2D HUD
 * elements that track world-space targets stay aligned under Hor+. */
float OotPspGfx_GetFullscreenAspectRatio(void);
float OotPspGfx_GetHudPositionScale(void);
float OotPspGfx_HudProjectedX(float screenX);

#endif
