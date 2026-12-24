#include "z64items.h"
#include "functions.h"
#include "macros.h"
#include "variables.h"

#define HELLO_ITEM_KEY "arthurcorp.hello_harkinian"
#define HELLO_ITEM_PAGE 0
#define HELLO_ITEM_SLOT 0

static const char* const sRequiredHooks[] = { "OnSceneInit" };
static const SOHModRequirements sRequirements = { sizeof(SOHModRequirements), sRequiredHooks,
                                                  ARRAY_COUNT(sRequiredHooks) };

static const SOHModApi* sApi;

static bool CanUseHello(Player* player, PlayState* play) {
    return !(player->stateFlags1 & PLAYER_STATE1_IN_CUTSCENE);
}

static void UseHello(PlayState* play, Player* player) {
    sApi->Log("Hello from ARTHURCORP! This mod works on Android!");
    Sfx_PlaySfxCentered(NA_SE_SY_GET_ITEM);
}

static void OnSceneChange(int16_t sceneNum) {
    sApi->Log("Scene changed - Hello Harkinian mod is active on Android!");
}

SOH_MOD_EXPORT void ModSetApi(const SOHModApi* api) {
    sApi = api;
}

SOH_MOD_EXPORT const SOHModRequirements* ModGetRequirements(void) {
    return &sRequirements;
}

SOH_MOD_EXPORT void ModInit(void) {
    SOHCustomItemDefinition helloItem = Z64Items_Define(HELLO_ITEM_KEY, 
        "__OTR__textures/icon_item_static/gItemIconBottleFairyTex",
        "__OTR__textures/item_name_static/gBottledFairyItemNameENGTex");

    helloItem.flags |= SOH_CUSTOM_ITEM_INSTANT;
    Z64Items_SetButtons(&helloItem, SOH_CUSTOM_ITEM_C_BUTTON | SOH_CUSTOM_ITEM_DPAD);
    Z64Items_SetPlacement(&helloItem, HELLO_ITEM_PAGE, HELLO_ITEM_SLOT, 0);
    Z64Items_SetTextbox(&helloItem, "You got the %rHello Harkinian%w!&Press %y\\xA1%w to say hello&from ARTHURCORP!");
    Z64Items_SetPauseText(&helloItem, "%rHello Harkinian&%wA test mod from ARTHURCORP&that works on Android.");
    Z64Items_SetCanUse(&helloItem, CanUseHello);
    Z64Items_SetAction(&helloItem, UseHello, NULL);

    if (!Z64Items_Register(sApi, &helloItem)) {
        return;
    }
    SOH_REGISTER_HOOK(sApi, OnSceneInit, OnSceneChange);
}