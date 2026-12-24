cmake_minimum_required(VERSION 3.24)
project(SohAndroidMod LANGUAGES C CXX)

# Unbound source checkout - set this to your Unbound checkout path
set(UNBOUND_ROOT "/mnt/sdcard/Unbound-Ports" CACHE PATH "Unbound source checkout")

# For Android builds, set the path to the matching libsoh.so from the Android build
# This is required for Android builds
set(UNBOUND_ANDROID_HOST_LIBRARY "" CACHE FILEPATH "Android libsoh.so for mod linking")

include("${UNBOUND_ROOT}/mod-sdk/cmake/UnboundModSdk.cmake")

# Add the hello_harkinian mod
unbound_add_mod(hello_harkinian
    DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/mods/hello_harkinian"
    SOURCES mods/hello_harkinian/hello_harkinian.c
    LIBRARIES z64items
)

# Add the smart_freelook_follow mod
unbound_add_mod(smart_freelook_follow
    DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/mods/smart_freelook_follow"
    SOURCES mods/smart_freelook_follow/smart_freelook_follow.c
    LIBRARIES z64items
)

# Convenience target to build all mods
add_custom_target(build_all_mods DEPENDS hello_harkinian smart_freelook_follow)

# If UNBOUND_GAME_DIR is set, mods will be copied there automatically
# For Android, you'd copy the .o2r to /storage/emulated/0/Unbound/mods/ on the device