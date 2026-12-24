#include "z64items.h"
#include "functions.h"
#include "macros.h"
#include "variables.h"
#include <math.h>
#include <stdlib.h>

#define MOD_KEY "arthurcorp.smart_freelook_follow"

#define CAM_SET_FIXED0 0x14
#define CAM_SET_FIXED1 0x15
#define CAM_SET_PREREND_FIXED 0x19

// Forward declaration for Camera_CanFreeLook (implemented below)
bool Camera_CanFreeLook(Camera* camera);

static const char* const sRequiredHooks[] = {
    "OnPlayerUpdate",
    "OnPlayerFilterInput",
    "OnCameraState"
};
static const SOHModRequirements sRequirements = {
    sizeof(SOHModRequirements), sRequiredHooks, ARRAY_COUNT(sRequiredHooks)
};

static const SOHModApi* sApi;

typedef struct {
    bool enabled;
    float followSpeed;
    float cooldownDelay;
    float reverseDeadzoneDeg;
    bool pitchLevelEnabled;
} SmartFollowConfig;

static SmartFollowConfig sConfig = {
    true,
    1.8f,
    1.2f,
    155.0f,
    false
};

static float sCooldownTimer = 0.0f;
static bool sWasManualInputActive = false;

static void UpdateConfigFromCVars(void) {
    sConfig.enabled = CVarGetInteger("gEnhancements.Camera.FreeLookAutoFollow", 1) != 0;
    sConfig.followSpeed = CVarGetFloat("gEnhancements.Camera.FreeLookAutoFollowSpeed", 1.8f);
    sConfig.cooldownDelay = CVarGetFloat("gEnhancements.Camera.FreeLookAutoFollowDelay", 1.2f);
    sConfig.reverseDeadzoneDeg = CVarGetFloat("gEnhancements.Camera.FreeLookReverseDeadzone", 155.0f);
    sConfig.pitchLevelEnabled = CVarGetInteger("gEnhancements.Camera.FreeLookAutoPitchLevel", 0) != 0;
}

static bool IsFreeLookActive(PlayState* play) {
    Camera* mainCam = Play_GetCamera(play, CAM_ID_MAIN);
    return mainCam && CVarGetInteger("gSettings.FreeLook.Enabled", 0) && Camera_CanFreeLook(mainCam);
}

bool Camera_CanFreeLook(Camera* camera) {
    (void)camera;
    return CVarGetInteger("gSettings.FreeLook.Enabled", 0) != 0;
}

static bool IsZTargeting(Player* player) {
    return player->focusActor != NULL || CHECK_BTN_ALL(gPlayState->state.input[0].cur.button, BTN_Z);
}

static bool IsAimingFirstPerson(Player* player) {
    return player->stateFlags1 & PLAYER_STATE1_FIRST_PERSON;
}

static bool IsInCutsceneOrFixedCamera(PlayState* play) {
    Camera* mainCam = play->cameraPtrs[CAM_ID_MAIN];
    if (!mainCam) return false;
    u16 setting = mainCam->setting;
    return Player_InCsMode(play) ||
           setting == CAM_SET_FIXED0 ||
           setting == CAM_SET_FIXED1 ||
           setting == CAM_SET_PREREND_FIXED;
}

static bool IsClimbingOrSpecialState(Player* player) {
    return player->stateFlags1 & (PLAYER_STATE1_CLIMBING_LADDER | PLAYER_STATE1_ON_HORSE);
}

static bool ShouldApplyAutoFollow(PlayState* play, Player* player) {
    if (!sConfig.enabled) return false;
    if (!IsFreeLookActive(play)) return false;
    if (IsZTargeting(player)) return false;
    if (IsAimingFirstPerson(player)) return false;
    if (IsInCutsceneOrFixedCamera(play)) return false;
    if (IsClimbingOrSpecialState(player)) return false;
    if (player->actor.speedXZ < 0.1f) return false;
    if (sCooldownTimer > 0.0f) return false;
    return true;
}

static float NormalizeAngleDiff(float diff) {
    while (diff > M_PI) diff -= 2.0f * M_PI;
    while (diff < -M_PI) diff += 2.0f * M_PI;
    return diff;
}

static void OnPlayerUpdate(void) {
    PlayState* play = gPlayState;
    if (!play) return;

    UpdateConfigFromCVars();

    Player* player = GET_PLAYER(play);
    if (!player) return;

    Camera* mainCam = Play_GetCamera(play, CAM_ID_MAIN);
    if (!mainCam) return;

    if (!IsFreeLookActive(play)) {
        sCooldownTimer = 0.0f;
        sWasManualInputActive = false;
        return;
    }

    float dt = 1.0f / 60.0f;

    if (sCooldownTimer > 0.0f) {
        sCooldownTimer -= dt;
        if (sCooldownTimer < 0.0f) sCooldownTimer = 0.0f;
    }

    Input* input = &play->state.input[0];
    float rightStickX = input->cur.right_stick_x;
    float rightStickY = input->cur.right_stick_y;
    bool manualInputActive = (fabsf(rightStickX) > 0.1f || fabsf(rightStickY) > 0.1f);

    if (manualInputActive && !sWasManualInputActive) {
        sCooldownTimer = sConfig.cooldownDelay;
    }
    sWasManualInputActive = manualInputActive;

    if (!ShouldApplyAutoFollow(play, player)) return;

    Vec3f playerPos = player->actor.world.pos;
    Vec3f camAt = mainCam->at;
    Vec3f camEye = mainCam->eye;

    float dx = playerPos.x - camAt.x;
    float dz = playerPos.z - camAt.z;
    float targetYawRad = atan2f(dx, dz);

    float currentYawRad = play->camX * (M_PI / 32768.0f);
    float yawDiff = NormalizeAngleDiff(targetYawRad - currentYawRad);
    float yawDiffDeg = fabsf((float)(yawDiff * (180.0f / M_PI)));

    if (yawDiffDeg > sConfig.reverseDeadzoneDeg) return;

    float moveDirRad = atan2f(player->actor.speedXZ * sinf(player->actor.world.rot.y * (M_PI / 32768.0f)),
                              player->actor.speedXZ * cosf(player->actor.world.rot.y * (M_PI / 32768.0f)));

    float camForwardRad = currentYawRad;
    float lateralComponent = sinf(NormalizeAngleDiff(moveDirRad - camForwardRad));

    float followAmount = sConfig.followSpeed * fabsf(lateralComponent) * (player->actor.speedXZ / 5.0f);
    followAmount = CLAMP(followAmount, 0.0f, sConfig.followSpeed);

    float newYawRad = currentYawRad + yawDiff * (1.0f - expf(-followAmount * dt));
    play->camX = (s16)(newYawRad * (32768.0f / M_PI));

    if (sConfig.pitchLevelEnabled) {
        float currentPitchRad = play->camY * (M_PI / 32768.0f);
        float targetPitchRad = -0.2f;
        float pitchDiff = NormalizeAngleDiff(targetPitchRad - currentPitchRad);
        float pitchFollowAmount = 0.5f * (player->actor.speedXZ / 5.0f);
        pitchFollowAmount = CLAMP(pitchFollowAmount, 0.0f, 0.5f);
        float newPitchRad = currentPitchRad + pitchDiff * (1.0f - expf(-pitchFollowAmount * dt));
        play->camY = (s16)(newPitchRad * (32768.0f / M_PI));
    }
}

static void OnPlayerFilterInput(Player* player, Input* input) {
    if (input && (abs(input->cur.right_stick_x) > 0 || abs(input->cur.right_stick_y) > 0)) {
        sCooldownTimer = sConfig.cooldownDelay;
    }
}

static void OnCameraState(PlayState* play) {
    if (!IsFreeLookActive(play)) {
        sCooldownTimer = 0.0f;
        sWasManualInputActive = false;
    }
}

SOH_MOD_EXPORT void ModSetApi(const SOHModApi* api) {
    sApi = api;
}

SOH_MOD_EXPORT const SOHModRequirements* ModGetRequirements(void) {
    return &sRequirements;
}

SOH_MOD_EXPORT void ModInit(void) {
    SOH_REGISTER_HOOK(sApi, OnPlayerUpdate, OnPlayerUpdate);
    SOH_REGISTER_HOOK(sApi, OnPlayerFilterInput, OnPlayerFilterInput);
    SOH_REGISTER_HOOK(sApi, OnCameraState, OnCameraState);

    sApi->RegisterMenuSidebar("Enhancements", "Smart Free Look");

    sApi->RegisterMenuWidget(&(SOHModMenuWidget){
        .structSize = sizeof(SOHModMenuWidget),
        .section = "Enhancements",
        .sidebar = "Smart Free Look",
        .type = SOH_MOD_MENU_CHECKBOX,
        .label = "Smart Auto-Follow Free Look",
        .cvar = "gEnhancements.Camera.FreeLookAutoFollow",
        .defaultInt = 1,
    });

    sApi->RegisterMenuWidget(&(SOHModMenuWidget){
        .structSize = sizeof(SOHModMenuWidget),
        .section = "Enhancements",
        .sidebar = "Smart Free Look",
        .type = SOH_MOD_MENU_FLOAT_SLIDER,
        .label = "Auto-Follow Speed",
        .cvar = "gEnhancements.Camera.FreeLookAutoFollowSpeed",
        .defaultFloat = 1.8f,
        .minFloat = 0.5f,
        .maxFloat = 5.0f,
    });

    sApi->RegisterMenuWidget(&(SOHModMenuWidget){
        .structSize = sizeof(SOHModMenuWidget),
        .section = "Enhancements",
        .sidebar = "Smart Free Look",
        .type = SOH_MOD_MENU_FLOAT_SLIDER,
        .label = "Auto-Follow Delay (seconds)",
        .cvar = "gEnhancements.Camera.FreeLookAutoFollowDelay",
        .defaultFloat = 1.2f,
        .minFloat = 0.0f,
        .maxFloat = 3.0f,
    });

    sApi->RegisterMenuWidget(&(SOHModMenuWidget){
        .structSize = sizeof(SOHModMenuWidget),
        .section = "Enhancements",
        .sidebar = "Smart Free Look",
        .type = SOH_MOD_MENU_FLOAT_SLIDER,
        .label = "Reverse Deadzone (degrees)",
        .cvar = "gEnhancements.Camera.FreeLookReverseDeadzone",
        .defaultFloat = 155.0f,
        .minFloat = 120.0f,
        .maxFloat = 180.0f,
    });

    sApi->RegisterMenuWidget(&(SOHModMenuWidget){
        .structSize = sizeof(SOHModMenuWidget),
        .section = "Enhancements",
        .sidebar = "Smart Free Look",
        .type = SOH_MOD_MENU_CHECKBOX,
        .label = "Auto Pitch Leveling",
        .cvar = "gEnhancements.Camera.FreeLookAutoPitchLevel",
        .defaultInt = 0,
    });
}