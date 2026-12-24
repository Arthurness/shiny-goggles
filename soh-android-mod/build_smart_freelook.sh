#!/bin/bash
# Build script for smart_freelook_follow mod for Android (arm64-v8a)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOD_DIR="${SCRIPT_DIR}/mods/smart_freelook_follow"
UNBOUND_ROOT="/mnt/sdcard/Unbound-Ports"

# Check for Android NDK
if [ -z "${ANDROID_NDK_HOME}" ] && [ -z "${ANDROID_NDK_ROOT}" ]; then
    echo "ERROR: ANDROID_NDK_HOME or ANDROID_NDK_ROOT not set"
    echo "Please install Android NDK and set one of these environment variables"
    exit 1
fi

NDK_PATH="${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT}}"
echo "Using Android NDK at: ${NDK_PATH}"

# Check for libsoh.so
if [ -z "${UNBOUND_ANDROID_LIB}" ]; then
    # Try to find it in the default build location
    UNBOUND_ANDROID_LIB="${UNBOUND_ROOT}/build/android/arm64-v8a/libsoh.so"
fi

if [ ! -f "${UNBOUND_ANDROID_LIB}" ]; then
    echo "ERROR: Android libsoh.so not found at: ${UNBOUND_ANDROID_LIB}"
    echo "Build Ship of Harkinian for Android first, or set UNBOUND_ANDROID_LIB"
    exit 1
fi

echo "Using libsoh.so at: ${UNBOUND_ANDROID_LIB}"

# Build directory
BUILD_DIR="${SCRIPT_DIR}/build/android_arm64"

# Configure with Android toolchain
cmake -S "${SCRIPT_DIR}" -B "${BUILD_DIR}" \
    -DCMAKE_TOOLCHAIN_FILE="${NDK_PATH}/build/cmake/android.toolchain.cmake" \
    -DANDROID_ABI=arm64-v8a \
    -DANDROID_PLATFORM=android-24 \
    -DCMAKE_BUILD_TYPE=Release \
    -DUNBOUND_ROOT="${UNBOUND_ROOT}" \
    -DUNBOUND_ANDROID_HOST_LIBRARY="${UNBOUND_ANDROID_LIB}" \
    -DUNBOUND_GAME_DIR=""

# Build
cmake --build "${BUILD_DIR}" --config Release --parallel

# Output location
PACKAGE_DIR="${BUILD_DIR}/packages/Release"
echo ""
echo "Build complete!"
echo "Mod package: ${PACKAGE_DIR}/smart_freelook_follow.o2r"
echo ""
echo "To install on Android:"
echo "1. Copy ${PACKAGE_DIR}/smart_freelook_follow.o2r to your device"
echo "2. Place it in /storage/emulated/0/Unbound/mods/ (or your chosen data folder)"
echo "3. Restart Ship of Harkinian on Android"
echo ""
echo "To test in-game:"
echo "  Open Developer Tools > Console and run:"
echo '  give custom_item "arthurcorp.hello_harkinian"'
echo '  equip custom_item "arthurcorp.hello_harkinian" cleft'
echo ""
echo "The Smart Auto-Follow Free Look mod settings are in:"
echo "  Enhancements > Camera > Smart Auto-Follow Free Look"
echo "  Enhancements > Camera > Auto-Follow Speed"
echo "  Enhancements > Camera > Auto-Follow Delay (seconds)"
echo "  Enhancements > Camera > Reverse Deadzone (degrees)"
echo "  Enhancements > Camera > Auto Pitch Leveling"
