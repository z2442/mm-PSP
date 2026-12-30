#!/usr/bin/env python3
"""Check Hor+ widescreen geometry, 4:3 HUD panes, anchors and reticle alignment.

Exercises the real video-mode table/pixel-aspect helper, renderer screen
metrics, orthographic pane projection selection, fullscreen-view aspect
selection, depth readback, texture-upload guards and CLUT invalidation hooks on
the host. No PSP or ROM is required.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
video = (ROOT / "src/port/psp/backend/oot_psp_video.c").read_text()
interpreter = (ROOT / "src/port/psp/backend/gfx/gfx_fast3d.c").read_text()
view = (ROOT / "src/code/z_view.c").read_text()
actor = (ROOT / "src/code/z_actor.c").read_text()
backend = (ROOT / "src/port/psp/backend/gfx/gfx_scegu.c").read_text()
texman = (ROOT / "src/port/psp/backend/gfx/psp_texture_manager.c").read_text()


def section(source, start, end):
    offset = source.index(start)
    return source[offset:source.index(end, offset)]


preamble = r'''
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "oot_psp_video.h"
#define OOT_PSP_DVE_CABLE_COMPOSITE 1
static int tvAvailable = 1, cable = 0;
int OotPspVideo_IsTvAvailable(void) { return tvAvailable; }
static int OotPspDve_GetCable(void) { return cable; }
static OotPspVideoOutput sOotPspVideoOutput = OOT_PSP_VIDEO_OUTPUT_LCD;
static OotPspVideoResolution sOotPspVideoResolution = OOT_PSP_VIDEO_RESOLUTION_480P;
static OotPspVideoAspect sOotPspVideoAspect = OOT_PSP_VIDEO_ASPECT_16_9;
static OotPspVideoOutput sOotPspVideoActiveOutput = OOT_PSP_VIDEO_OUTPUT_LCD;
static OotPspVideoResolution sOotPspVideoActiveResolution = OOT_PSP_VIDEO_RESOLUTION_480P;
static OotPspVideoAspect sOotPspVideoActiveAspect = OOT_PSP_VIDEO_ASPECT_16_9;

#define TARGET_PSP 1
#define PLATFORM_PSP 1
#define GFX_PSP_GE 1
#define SCREEN_WIDTH 320
#define SCREEN_HEIGHT 240
enum { OOT_PSP_HUD_ANCHOR_NONE = 0, OOT_PSP_HUD_ANCHOR_LEFT, OOT_PSP_HUD_ANCHOR_CENTER,
       OOT_PSP_HUD_ANCHOR_RIGHT };
static struct { unsigned width, height; float aspect_ratio; } gfx_current_dimensions = {480, 272, 480.0f / 272.0f};
static struct { float P_matrix[4][4]; } rsp;
static float uploadedProjection[4][4];
static void gfx_upload_projection_matrix(const float m[4][4]) { memcpy(uploadedProjection, m, sizeof(uploadedProjection)); }
static int sHudAnchor = OOT_PSP_HUD_ANCHOR_NONE;
static bool sHudViewportFullscreen = true, sProjectionOrtho, sStretchWorld;
static bool gfx_hud_anchor_enabled(void) { return sHudAnchor != OOT_PSP_HUD_ANCHOR_NONE; }
int OotPspVideo_IsStretchActive(void) {
    return sOotPspVideoActiveAspect == OOT_PSP_VIDEO_ASPECT_16_9_STRETCH;
}
typedef float f32;
#define CLAMP(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
static float sNdcAspectScale = 1.0f, sWidescreenMarginPixels;
static float sHudAnchorOffsetPixels, sHudAnchorOffsetNdc;
static float gfx_hud_anchor_direction(void) {
    if (sHudAnchor == OOT_PSP_HUD_ANCHOR_LEFT) return -1.0f;
    if (sHudAnchor == OOT_PSP_HUD_ANCHOR_RIGHT) return 1.0f;
    return 0.0f;
}
'''

video_code = video[video.index("static void OotPspVideo_ResolveMode("):]
metrics = section(interpreter, "static float gfx_display_pixel_aspect(void)",
                  "struct ShaderProgram {")
ortho_detect = section(interpreter, "static bool gfx_is_orthographic_projection(",
                       "static GFX_DL_HANDLER void gfx_sp_matrix(")
apply_projection = section(interpreter,
                           "static inline bool gfx_should_adjust_projection(void) {",
                           "static void gfx_apply_modelview_matrix(")

view_helper = r'''
typedef struct { struct { int leftX, rightX, topY, bottomY; } viewport; } View;
''' + section(view, "#if PLATFORM_PSP\nstatic f32 View_PspProjectionAspect(", "s32 View_ApplyPerspective(") + r'''
'''

reticle_snippet = section(actor, "        projectedPos.x = ((SCREEN_WIDTH / 2)", "        projectedPos.y =")
reticle_pre = r'''
static float reticleX(float ndcX, float projectedPosScale) {
    struct { float x; } projectedPos = { ndcX };
    float invW = 1.0f;
''' + reticle_snippet + r'''
    return projectedPos.x;
}
'''

tests = r'''
static void set_mode(OotPspVideoOutput out, OotPspVideoResolution res, OotPspVideoAspect aspect) {
    sOotPspVideoOutput = sOotPspVideoActiveOutput = out;
    sOotPspVideoResolution = sOotPspVideoActiveResolution = res;
    sOotPspVideoAspect = sOotPspVideoActiveAspect = aspect;
}

static float mode_presentation_aspect(const OotPspVideoMode* mode) {
    return ((float)mode->viewportWidth / (float)mode->viewportHeight) * OotPspVideo_GetPixelAspect();
}

static void check_presentation_matches_video_mode(void) {
    OotPspVideoMode mode;
    tvAvailable = 1;
    set_mode(OOT_PSP_VIDEO_OUTPUT_LCD, OOT_PSP_VIDEO_RESOLUTION_480P, OOT_PSP_VIDEO_ASPECT_4_3);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.viewportWidth == 362 && mode.viewportHeight == 272 && !mode.tvOutput);
    assert(OotPspVideo_GetPixelAspect() == 1.0f);
    assert(fabsf(mode_presentation_aspect(&mode) - 362.0f / 272.0f) < 0.00001f);

    set_mode(OOT_PSP_VIDEO_OUTPUT_LCD, OOT_PSP_VIDEO_RESOLUTION_480P, OOT_PSP_VIDEO_ASPECT_16_9);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.viewportWidth == 480 && mode.viewportHeight == 272);
    /* 480x272 is 1.765:1, not exact 16:9; the renderer must use this value. */
    assert(fabsf(mode_presentation_aspect(&mode) - 480.0f / 272.0f) < 0.00001f);
    assert(fabsf(mode_presentation_aspect(&mode) - 16.0f / 9.0f) > 0.01f);

    /* TV 480i/480p scans a 720x480 frame that is anamorphic for the TV. */
    set_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480P, OOT_PSP_VIDEO_ASPECT_4_3);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.tvOutput && mode.displayWidth == 720 && mode.displayHeight == 480);
    assert(mode.viewportWidth == 672 && mode.viewportHeight == 448);
    assert(fabsf(OotPspVideo_GetPixelAspect() - 8.0f / 9.0f) < 0.00001f);
    assert(fabsf(mode_presentation_aspect(&mode) - 4.0f / 3.0f) < 0.00001f);

    set_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480I, OOT_PSP_VIDEO_ASPECT_16_9);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.viewportWidth == 690 && mode.viewportHeight == 460);
    assert(fabsf(OotPspVideo_GetPixelAspect() - 32.0f / 27.0f) < 0.00001f);
    assert(fabsf(mode_presentation_aspect(&mode) - 16.0f / 9.0f) < 0.00001f);

    /* Stretch fills the same 16:9 TV display as the widescreen mode. */
    set_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480P, OOT_PSP_VIDEO_ASPECT_16_9_STRETCH);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.viewportWidth == 690 && mode.viewportHeight == 460);
    assert(fabsf(OotPspVideo_GetPixelAspect() - 32.0f / 27.0f) < 0.00001f);
    assert(fabsf(mode_presentation_aspect(&mode) - 16.0f / 9.0f) < 0.00001f);

    /* Native 320x240 240p is a 4:3 square-pixel signal. */
    set_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_240P, OOT_PSP_VIDEO_ASPECT_16_9);
    OotPspVideo_GetActiveMode(&mode);
    assert(mode.viewportWidth == 320 && mode.viewportHeight == 240 && mode.crt240p);
    assert(OotPspVideo_GetPixelAspect() == 1.0f);
    assert(fabsf(mode_presentation_aspect(&mode) - 4.0f / 3.0f) < 0.00001f);

    /* Without a TV the LCD mode is used even if TV was requested. */
    tvAvailable = 0;
    set_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480P, OOT_PSP_VIDEO_ASPECT_16_9);
    OotPspVideo_GetActiveMode(&mode);
    assert(!mode.tvOutput && mode.viewportWidth == 480 && mode.viewportHeight == 272);
    assert(OotPspVideo_GetPixelAspect() == 1.0f);
    assert(fabsf(mode_presentation_aspect(&mode) - 480.0f / 272.0f) < 0.00001f);
    tvAvailable = 1;
}

static void check_hor_plus_and_pane_for_mode(OotPspVideoOutput out, OotPspVideoResolution res,
                                              OotPspVideoAspect aspect) {
    OotPspVideoMode mode;
    set_mode(out, res, aspect);
    OotPspVideo_GetActiveMode(&mode);
    gfx_current_dimensions.width = mode.viewportWidth;
    gfx_current_dimensions.height = mode.viewportHeight;
    sHudAnchor = OOT_PSP_HUD_ANCHOR_NONE;
    gfx_update_screen_metrics();

    const float W = (float)gfx_current_dimensions.width;
    const float displayAspect = mode_presentation_aspect(&mode);
    const float wide43 = (4.0f / 3.0f);
    const float hudScale = OotPspGfx_GetHudPositionScale();
    const float k = displayAspect / wide43;
    const float paneScale = 1.0f / k;
    float margin = W * (1.0f - paneScale) * 0.5f;
    if (margin < 0.0f) margin = 0.0f;

    assert(fabsf(gfx_current_dimensions.aspect_ratio - displayAspect) < 0.00001f);
    assert(fabsf(OotPspGfx_GetFullscreenAspectRatio() - displayAspect) < 0.00001f);
    assert(fabsf(hudScale - k) < 0.00001f);
    assert(fabsf(sNdcAspectScale - paneScale) < 0.00001f);
    assert(fabsf(sWidescreenMarginPixels - margin) < 0.001f);
    assert(fabsf(gfx_hud_x_scale() - W * paneScale / 320.0f) < 0.00001f);

    /* Hor+: the horizontal field of view widens by k while vertical FOV and
     * depth are unchanged because only the projection aspect changes. */
    const float tanHalfFovY = 0.75f;
    const float aspect43 = (4.0f / 3.0f);
    const float aspectMode = displayAspect;
    const float tanHalfFovX43 = tanHalfFovY * aspect43;
    const float tanHalfFovXMode = tanHalfFovY * aspectMode;
    assert(fabsf(tanHalfFovXMode / tanHalfFovX43 - k) < 0.00001f);
    /* A point at logical NDC x43=0.6 is at the same vertical NDC y in 16:9. */
    const float x43 = 0.6f, y = -0.25f, z = -2.0f;
    const float worldX = x43 * tanHalfFovY * aspect43 * (-z);
    const float worldY = y * tanHalfFovY * (-z);
    const float ndcX43 = worldX / (-z) / (tanHalfFovY * aspect43);
    const float ndcXMode = worldX / (-z) / (tanHalfFovY * aspectMode);
    const float ndcY43 = worldY / (-z) / tanHalfFovY;
    const float ndcYMode = worldY / (-z) / tanHalfFovY;
    assert(fabsf(ndcX43 - x43) < 0.00001f && fabsf(ndcY43 - y) < 0.00001f);
    assert(fabsf(ndcYMode - y) < 0.00001f);
    assert(fabsf(ndcXMode - x43 / k) < 0.00001f);

    /* Centered 4:3 HUD geometry lands on the same framebuffer pixel as the
     * world projected through the Hor+ perspective matrix. */
    const float worldScreenX = (ndcXMode + 1.0f) * W * 0.5f;
    const float hudLogicalX = 160.0f + x43 * 160.0f;
    const float hudNdc = hudLogicalX / 160.0f - 1.0f;
    const float hudScreenX = ((hudNdc * paneScale) + 1.0f) * W * 0.5f;
    assert(fabsf(worldScreenX - hudScreenX) < 0.01f);

    /* Perspective 2D (pause/title quads at NDC +1) under Hor+ covers exactly
     * the centered 4:3 pane that orthographic HUD texrects use (anchor NONE). */
    const float persp2DEast = ((1.0f / k) + 1.0f) * W * 0.5f;
    const float ortho2DEast = ((1.0f * paneScale) + 1.0f) * W * 0.5f;
    assert(fabsf(persp2DEast - ortho2DEast) < 0.0001f);
    if (paneScale <= 1.0f) {
        assert(fabsf((W - persp2DEast) - margin) < 0.0001f);
    }

    /* Lock-on reticle: world-projected X converted into HUD pane space must
     * land on the world-projected target pixel. */
    const float reticleScale = 0.9f;
    const float reticleScreenRaw =
        ((reticleX(ndcXMode, reticleScale) / 160.0f) * paneScale + 1.0f) * W * 0.5f;
    const float worldTargetScreenX = (ndcXMode * reticleScale + 1.0f) * W * 0.5f;
    assert(fabsf(reticleScreenRaw - worldTargetScreenX) < 0.01f);

    /* Shop cursors start from Actor_GetScreenPos, which reports the world
     * projection's NDC mapped to 0..320. Converting that through the HUD pane
     * must land the 2D cursor on the same pixel as the world target. */
    const float actorScreenX = 160.0f + (ndcXMode * 160.0f);
    const float cursorPaneX = OotPspGfx_HudProjectedX(actorScreenX);
    const float cursorScreenX = ((cursorPaneX / 160.0f - 1.0f) * paneScale + 1.0f) * W * 0.5f;
    assert(fabsf(cursorScreenX - worldScreenX) < 0.01f);

    /* Anchors move the same pane to either edge; center keeps it centered. */
    sHudAnchor = OOT_PSP_HUD_ANCHOR_LEFT;
    gfx_update_screen_metrics();
    assert(fabsf(sHudAnchorOffsetPixels + margin) < 0.0001f);
    assert(fabsf(sHudAnchorOffsetNdc + (2.0f * margin / W)) < 0.0001f);
    sHudAnchor = OOT_PSP_HUD_ANCHOR_RIGHT;
    gfx_update_screen_metrics();
    assert(fabsf(sHudAnchorOffsetPixels - margin) < 0.0001f);
    sHudAnchor = OOT_PSP_HUD_ANCHOR_CENTER;
    gfx_update_screen_metrics();
    assert(fabsf(sHudAnchorOffsetPixels) < 0.0001f);

    /* 4:3 presentations do not pillarbox. Exact 4:3 viewports use a 1:1
     * pane scale; the 362x272 LCD 4:3 mode is 0.2% narrower than 4:3. */
    if (displayAspect <= wide43 + 0.0001f) {
        assert(sWidescreenMarginPixels < 0.001f);
    }
    if (fabsf(displayAspect - wide43) < 0.0001f) {
        assert(fabsf(sNdcAspectScale - 1.0f) < 0.0001f);
    }
}

static void check_fullscreen_projection_selection(void) {
    View full = {{0, SCREEN_WIDTH, 0, SCREEN_HEIGHT}};
    View sub = {{10, 310, 20, 220}};
    gfx_current_dimensions.width = 480;
    gfx_current_dimensions.height = 272;
    gfx_update_screen_metrics();
    float wide = OotPspGfx_GetFullscreenAspectRatio();
    assert(fabsf(View_PspProjectionAspect(&full, 4.0f / 3.0f) - wide) < 0.00001f);
    assert(fabsf(View_PspProjectionAspect(&sub, 300.0f / 200.0f) - 1.5f) < 0.00001f);

    /* Stretch keeps the original 4:3 world projection, which the full-screen
     * viewport expands; HUD pane metrics still follow the display aspect. */
    sOotPspVideoActiveAspect = OOT_PSP_VIDEO_ASPECT_16_9_STRETCH;
    gfx_update_screen_metrics();
    assert(sStretchWorld);
    assert(fabsf(OotPspGfx_GetFullscreenAspectRatio() - 4.0f / 3.0f) < 0.00001f);
    assert(fabsf(View_PspProjectionAspect(&full, 4.0f / 3.0f) - 4.0f / 3.0f) < 0.00001f);
    assert(fabsf(View_PspProjectionAspect(&sub, 300.0f / 200.0f) - 1.5f) < 0.00001f);
    assert(fabsf(sNdcAspectScale - (4.0f / 3.0f) / (480.0f / 272.0f)) < 0.00001f);
    assert(fabsf(OotPspGfx_GetHudPositionScale() - (480.0f / 272.0f) / (4.0f / 3.0f)) < 0.00001f);
    sOotPspVideoActiveAspect = OOT_PSP_VIDEO_ASPECT_16_9;
    gfx_update_screen_metrics();
    assert(!sStretchWorld);

    /* Orthographic and perspective products are distinguished so only
     * fullscreen 2D orthographic views receive the pane scale. */
    float ortho[4][4] = {{0}}, persp[4][4] = {{0}};
    ortho[0][0] = 0.5f; ortho[1][1] = 0.5f; ortho[2][2] = -0.01f;
    ortho[3][3] = 1.0f; ortho[3][0] = -1.0f; ortho[3][2] = -1.0f;
    persp[0][0] = 1.0f; persp[1][1] = 1.0f; persp[2][2] = -1.01f;
    persp[2][3] = -1.0f; persp[3][2] = -4.0f;
    assert(gfx_is_orthographic_projection(ortho));
    assert(!gfx_is_orthographic_projection(persp));

    /* The uploaded projection scales only fullscreen orthographic panes. */
    memset(&rsp.P_matrix, 0, sizeof(rsp.P_matrix));
    for (int i = 0; i < 4; i++) rsp.P_matrix[i][i] = 1.0f;
    sHudAnchor = OOT_PSP_HUD_ANCHOR_NONE;
    gfx_update_screen_metrics();
    sProjectionOrtho = true; sHudViewportFullscreen = true;
    gfx_apply_projection_matrix();
    assert(fabsf(uploadedProjection[0][0] - sNdcAspectScale) < 0.00001f);
    assert(uploadedProjection[3][0] == 0.0f);
    sProjectionOrtho = false;
    gfx_apply_projection_matrix();
    assert(uploadedProjection[0][0] == 1.0f && uploadedProjection[3][0] == 0.0f);
    sHudAnchor = OOT_PSP_HUD_ANCHOR_RIGHT;
    gfx_update_screen_metrics();
    sProjectionOrtho = true;
    gfx_apply_projection_matrix();
    assert(fabsf(uploadedProjection[3][0] - sHudAnchorOffsetNdc) < 0.00001f);
    sHudViewportFullscreen = false;
    gfx_apply_projection_matrix();
    assert(uploadedProjection[0][0] == 1.0f && uploadedProjection[3][0] == 0.0f);
    sHudViewportFullscreen = true;
    sProjectionOrtho = false;
    sHudAnchor = OOT_PSP_HUD_ANCHOR_NONE;
    gfx_update_screen_metrics();

    /* Stretch skips world aspect scaling and preserves only anchored HUD. */
    sHudViewportFullscreen = true;
    sProjectionOrtho = true;
    sOotPspVideoActiveAspect = OOT_PSP_VIDEO_ASPECT_16_9_STRETCH;
    gfx_update_screen_metrics();
    gfx_apply_projection_matrix();
    assert(uploadedProjection[0][0] == 1.0f && uploadedProjection[3][0] == 0.0f);
    sProjectionOrtho = false;
    gfx_apply_projection_matrix();
    assert(uploadedProjection[0][0] == 1.0f && uploadedProjection[3][0] == 0.0f);
    sProjectionOrtho = true;
    sHudAnchor = OOT_PSP_HUD_ANCHOR_LEFT;
    gfx_update_screen_metrics();
    gfx_apply_projection_matrix();
    assert(fabsf(uploadedProjection[0][0] - sNdcAspectScale) < 0.00001f);
    assert(fabsf(uploadedProjection[3][0] - sHudAnchorOffsetNdc) < 0.00001f);
    sOotPspVideoActiveAspect = OOT_PSP_VIDEO_ASPECT_16_9;
    sHudAnchor = OOT_PSP_HUD_ANCHOR_NONE;
    sProjectionOrtho = false;
    sStretchWorld = false;
    gfx_update_screen_metrics();
}

int main(void) {
    check_presentation_matches_video_mode();
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_LCD, OOT_PSP_VIDEO_RESOLUTION_480P,
                                     OOT_PSP_VIDEO_ASPECT_4_3);
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_LCD, OOT_PSP_VIDEO_RESOLUTION_480P,
                                     OOT_PSP_VIDEO_ASPECT_16_9);
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480P,
                                     OOT_PSP_VIDEO_ASPECT_4_3);
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480P,
                                     OOT_PSP_VIDEO_ASPECT_16_9);
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_480I,
                                     OOT_PSP_VIDEO_ASPECT_16_9);
    check_hor_plus_and_pane_for_mode(OOT_PSP_VIDEO_OUTPUT_TV, OOT_PSP_VIDEO_RESOLUTION_240P,
                                     OOT_PSP_VIDEO_ASPECT_16_9);
    check_fullscreen_projection_selection();
    puts("Widescreen: LCD/TV presentation aspects, Hor+ FOV, 4:3 HUD pane, anchors, reticle and shop cursor alignment passed");
}
'''

# Source-level checks for wiring that is impractical to compile in isolation.
run_body = section(interpreter, "void gfx_run(Gfx *commands) {", "void gfx_end_frame(void) {")
assert "rendering_state.backend_state_dirty = true;" in run_body
assert run_body.index("gfx_rapi->start_frame();") < run_body.index("rendering_state.backend_state_dirty = true;")
matrix_body = section(interpreter, "static GFX_DL_HANDLER void gfx_sp_matrix(",
                      "static void gfx_sp_pop_matrix(")
assert "sProjectionOrtho = gfx_is_orthographic_projection(rsp.P_matrix);" in matrix_body
for cursor_actor in ("src/overlays/actors/ovl_En_Fsn/z_en_fsn.c",
                     "src/overlays/actors/ovl_En_Ossan/z_en_ossan.c",
                     "src/overlays/actors/ovl_En_Sob1/z_en_sob1.c",
                     "src/overlays/actors/ovl_En_Trt/z_en_trt.c"):
    assert "OotPspGfx_HudProjectedX(screenPosX)" in (ROOT / cursor_actor).read_text()
assert view.count("View_PspProjectionAspect(view, aspect)") == 2
assert "OotPspGfx_GetFullscreenAspectRatio()" in view
assert "texman_invalidate_clut();" in section(backend, "void gfx_scegu_render_home_menu(",
                                              "#endif // TARGET_SCEGU")
assert "texman_invalidate_clut();" in section(backend, "void gfx_scegu_render_first_boot_progress(",
                                              "static void gfx_scegu_render_controller_mapping(")
assert "texman_invalidate_clut();" in section(backend, "static void gfx_scegu_invalidate_mode_state(void) {",
                                              "static PspGeContext sSuspendGeContext")
assert "texman_invalidate_clut();" in section(backend, "int gfx_scegu_restore_suspend_context(void) {",
                                              "int gfx_scegu_apply_video_mode(void) {")
invalidate_binding = section(texman, "void texman_invalidate_binding(void) {", "\n}")
assert "sIntensityClutApplied" not in invalidate_binding
assert "void texman_invalidate_clut(void) {\n    sIntensityClutApplied = 0;\n}" in texman


def compile_and_run(name, source):
    with tempfile.TemporaryDirectory(prefix="oot-" + name + "-") as directory:
        path = Path(directory)
        (path / "test.c").write_text(source)
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                        "-I", str(ROOT / "src/port/psp/backend"),
                        str(path / "test.c"), "-lm", "-o", str(path / "test")], check=True)
        subprocess.run([str(path / "test")], check=True)


compile_and_run("widescreen", preamble + video_code + metrics + ortho_detect +
                apply_projection + view_helper + reticle_pre + tests)

# Depth readback must sample the same viewport-relative pixel the GE drew.
depth_code = section(backend, "static bool gfx_scegu_read_depth(", "bool gfx_scegu_depth_is_clear(")
depth_stubs = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
static int SCR_WIDTH, SCR_HEIGHT, BUF_WIDTH;
static struct { int width, height; } gfx_current_dimensions;
static uint16_t depthPixels[768 * 480];
static void* sDepthBuffer = depthPixels;
static void OotPspVideoThread_Wait(void) {}
static int OotPspMeRender_IsActive(void) { return 0; }
static void* gfx_scegu_vram_cpu_addr(const void* address) { return (void*)address; }
'''
depth_tests = r'''
static void check_depth_mode(int scrW, int scrH, int bufW, int viewW, int viewH) {
    SCR_WIDTH = scrW; SCR_HEIGHT = scrH; BUF_WIDTH = bufW;
    gfx_current_dimensions.width = viewW; gfx_current_dimensions.height = viewH;
    for (int y = 0; y < scrH; y++) for (int x = 0; x < scrW; x++)
        depthPixels[y * bufW + x] = (uint16_t)((y * 3 + x) ^ 0x5A00);
    int originX = (scrW - viewW) / 2, originY = (scrH - viewH) / 2;
    for (int y = 0; y < 240; y += 37) for (int x = 0; x < 320; x += 41) {
        uint16_t depth = 0;
        assert(gfx_scegu_read_depth(x, y, &depth));
        int ex = originX + (int)((float)x * (float)viewW / 320.0f);
        int ey = originY + (int)((float)y * (float)viewH / 240.0f);
        assert(ex >= 0 && ex < scrW && ey >= 0 && ey < scrH);
        assert(depth == depthPixels[ey * bufW + ex]);
    }
}
int main(void) {
    check_depth_mode(480, 272, 512, 480, 272);
    check_depth_mode(480, 272, 512, 362, 272);
    check_depth_mode(720, 480, 768, 672, 448);
    check_depth_mode(720, 480, 768, 690, 460);
    check_depth_mode(720, 480, 768, 320, 240);
    SCR_WIDTH = 480; SCR_HEIGHT = 272; BUF_WIDTH = 512;
    gfx_current_dimensions.width = 480; gfx_current_dimensions.height = 272;
    uint16_t depth = 0;
    assert(!gfx_scegu_read_depth(-1, 0, &depth));
    assert(!gfx_scegu_read_depth(320, 0, &depth));
    assert(!gfx_scegu_read_depth(0, 240, &depth));
    puts("Depth readback: LCD/TV viewport origin and scale mapping passed");
}
'''
compile_and_run("depth", depth_stubs + depth_code + depth_tests)

# Oversized or un-resamplable images must be rejected before touching the
# 256x256 scratch buffer.
upload_code = section(backend, "static inline int ispow2(uint32_t x) {",
                      "static inline void gfx_scegu_apply_tmu_state(")
upload_code += section(backend, "/* Used for rescaling textures", "static void gfx_scegu_set_depth_test(")
upload_stubs = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define GU_PSM_8888 3
#define GU_PSM_5551 1
#define GU_PSM_4444 2
static int uploadCalls, lastW, lastH;
static unsigned int lastType;
static void texman_upload_swizzle(int width, int height, unsigned int type, const void* buffer) {
    (void)buffer;
    uploadCalls++; lastW = width; lastH = height; lastType = type;
}
'''
upload_tests = r'''
int main(void) {
    static uint32_t input[512 * 512];
    static uint16_t half[200 * 100];
    memset(input, 0x11, sizeof(input));
    memset(half, 0x22, sizeof(half));
    gfx_scegu_upload_texture(NULL, 64, 64, GU_PSM_8888); assert(uploadCalls == 0);
    gfx_scegu_upload_texture((const uint8_t*)input, 0, 64, GU_PSM_8888); assert(uploadCalls == 0);
    gfx_scegu_upload_texture((const uint8_t*)input, 1024, 16, GU_PSM_8888); assert(uploadCalls == 0);
    gfx_scegu_upload_texture((const uint8_t*)input, 300, 300, GU_PSM_8888); assert(uploadCalls == 0);
    gfx_scegu_upload_texture((const uint8_t*)input, 512, 512, GU_PSM_8888);
    assert(uploadCalls == 1 && lastW == 512 && lastH == 512 && lastType == GU_PSM_8888);
    gfx_scegu_upload_texture((const uint8_t*)input, 256, 256, GU_PSM_8888);
    assert(uploadCalls == 2 && lastW == 256 && lastH == 256);
    gfx_scegu_upload_texture((const uint8_t*)input, 200, 100, GU_PSM_8888);
    assert(uploadCalls == 3 && lastW == 256 && lastH == 128 && lastType == GU_PSM_8888);
    gfx_scegu_upload_texture((const uint8_t*)half, 100, 50, GU_PSM_4444);
    assert(uploadCalls == 4 && lastW == 128 && lastH == 64 && lastType == GU_PSM_4444);
    puts("Texture upload: oversize and non-power-of-two resample guards passed");
}
'''
compile_and_run("upload", upload_stubs + upload_code + upload_tests)
