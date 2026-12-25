# PROJECT DUSKLIGHT — Android APK Build (Box64 Approach)

## Build Attempt Details
**Date:** 2026-12-15  
**Host Architecture:** aarch64 (ARM64)  
**Box64:** Installed and working for x86_64 binary translation  
**Android NDK:** r26.1.10909125 (x86_64 toolchain prebuilt)  
**CMake:** 3.30.1 x86_64 running under box64  

## Progress

### ✅ Completed
1. Box64 installed and verified working
2. NDK clang/clang++ wrappers created at `/root/android-sdk/ndk/26.1.10909125/toolchains/llvm/prebuilt/linux-x86_64/bin/clang` (box64 wrapper around `clang.real`)
3. CMake 3.30.1 x86_64 downloaded to `/tmp/cmake-3.30.1-linux-x86_64/bin/cmake`
4. Box64 cmake wrapper created at `/tmp/box64-bin/clang` and `/tmp/box64-bin/clang++`
5. SDL `HAVE_WL_VERSION_SCRIPT` patch applied to `extern/aurora/cmake/AuroraSDL3Provider.cmake`
6. Abseil Threads pre-set patch applied to `extern/aurora/extern/CMakeLists.txt`
7. CMake configuration started under box64 (PID 27702) — cmake processes still running as of latest check

### 🔄 In Progress
- CMake configuration under box64 (slow — box64 x86_64→aarch64 translation overhead)
- cmake is running try-compile tests to detect compiler features

### ❌ Blocked
- CMake configuration not yet complete after extended wait — box64 translation is extremely slow for cmake's many try-compile tests
- Need CMakeCache.txt to be generated before `cmake --build` can proceed
- Once CMake completes, need `cmake --build build/android-arm64` to compile `libmain.so`
- Then `./gradlew assembleRelease` in `platforms/android/` to build APK
- Then rename output to `test1.apk`

## Patches Applied

### Patch 1: `extern/aurora/extern/CMakeLists.txt` (around line 37)
Pre-set Threads variables to bypass `find_package(Threads REQUIRED)` which fails under box64 on Android:

```cmake
# On Android, pthreads is part of libc (bionic). Pre-set Threads_FOUND to
# avoid find_package(Threads) failures under box64.
set(Threads_FOUND TRUE CACHE INTERNAL "Threads found" FORCE)
set(CMAKE_HAVE_LIBPTHREAD 1 CACHE INTERNAL "Has pthreads" FORCE)
set(CMAKE_HAVE_LIBPTHREAD_NONRECURSIVE 1 CACHE INTERNAL "Has pthreads_nonrecursive" FORCE)
set(THREADS_HAVE_PTHREADS_ARG -pthread CACHE INTERNAL "Threads arg" FORCE)
```

### Patch 2: `extern/aurora/cmake/AuroraSDL3Provider.cmake` (around line 151)
Pre-set `HAVE_WL_VERSION_SCRIPT` to bypass SDL's version-script linker check:

```cmake
# Pre-set HAVE_WL_VERSION_SCRIPT to avoid SDL's version-script linker check
# failing under box64 translation on aarch64 hosts.
set(HAVE_WL_VERSION_SCRIPT TRUE CACHE INTERNAL "Linker supports version script" FORCE)
```

## CMake Configuration Command
```bash
export ANDROID_HOME=/root/android-sdk
export ANDROID_NDK_HOME=/root/android-sdk/ndk/26.1.10909125
export PATH=/tmp/box64-bin:$PATH
cd "/root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3"
cmake -S . -B build/android-arm64 \
  -DCMAKE_TOOLCHAIN_FILE=/root/android-sdk/ndk/26.1.10909125/build/cmake/android.toolchain.cmake \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-34 \
  -DANDROID_SDK_ROOT=/root/android-sdk \
  -DTHREADS_HAVE_PTHREADS_ARG=-pthread \
  -DCMAKE_HAVE_LIBPTHREAD=1 \
  -DCMAKE_HAVE_LIBPTHREAD_NONRECURSIVE=1
```

## Post-Build Steps (Once CMake Completes)

```bash
# Build native library
cmake --build build/android-arm64 -j$(nproc)

# Build Android APK
cd platforms/android
./gradlew assembleRelease

# Rename output
cp app/build/outputs/apk/release/app-release.apk test1.apk
```

## Preexisting Files Preserved
All original PROJECT DUSKLIGHT source files are intact:
- `/root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/`
- Patches only modify `extern/aurora/` build system files, not project source

## Notes
- Box64 x86_64→aarch64 translation is extremely slow for cmake's try-compile loops
- Consider running on an x86_64 host for faster builds
- Alternatively, cross-compile using aarch64 NDK toolchain directly (if available)
