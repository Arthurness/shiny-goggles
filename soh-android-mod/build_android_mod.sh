#!/bin/bash
# build_android_mod.sh - Build the hello_harkinian mod for Android (arm64-v8a)
#
# Prerequisites:
# 1. Android NDK installed (r25c or later recommended)
# 2. ANDROID_NDK_HOME or ANDROID_NDK_ROOT environment variable set
# 3. A built Android version of Ship of Harkinian (libsoh.so)
#
# Usage:
#   export ANDROID_NDK_HOME=/path/to/android-ndk-r25c
#   export UNBOUND_ANDROID_LIB=/path/to/Unbound-Ports/build/android/arm64-v8a/libsoh.so
#   ./build_android_mod.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOD_DIR="${SCRIPT_DIR}/mods/hello_harkinian"
UNBOUND_ROOT="${SCRIPT_DIR}/../Unbound-Ports"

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
echo "Mod package: ${PACKAGE_DIR}/hello_harkinian.o2r"
echo ""
echo "To install on Android:"
echo "1. Copy ${PACKAGE_DIR}/hello_harkinian.o2r to your device"
echo "2. Place it in /storage/emulated/0/Unbound/mods/ (or your chosen data folder)"
echo "3. Restart Ship of Harkinian on Android"
echo ""
echo "To test in-game:"
echo "  Open Developer Tools > Console and run:"
echo '  give custom_item "arthurcorp.hello_harkinian"'
echo '  equip custom_item "arthurcorp.hello_harkinian" cleft'