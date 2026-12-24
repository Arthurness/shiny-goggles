# Hello Harkinian - Android-Compatible Mod for Ship of Harkinian

A basic mod demonstrating how to create Android-compatible mods for Ship of Harkinian: Unbound.

## Mod Overview

This mod adds a simple "Hello Harkinian" custom item that:
- Appears in the pause menu (C-Left slot by default)
- When used, logs a message and plays a sound effect
- Demonstrates the basic mod structure for Android compatibility

## Structure

```
soh-android-mod/
├── CMakeLists.txt              # CMake build configuration
├── build_android_mod.sh        # Android build script
├── README.md                   # This file
└── mods/
    └── hello_harkinian/
        ├── manifest.json       # Mod metadata
        └── hello_harkinian.c   # Mod source code
```

## Building for Android

### Prerequisites

1. **Android NDK** (r25c or later)
   - Download from: https://developer.android.com/ndk/downloads
   - Set `ANDROID_NDK_HOME` or `ANDROID_NDK_ROOT` environment variable

2. **Ship of Harkinian Android Build**
   - You need a built `libsoh.so` from the Android build of Unbound-Ports
   - This is the game's native library that mods link against

### Build Steps

```bash
# 1. Set up environment variables
export ANDROID_NDK_HOME=/path/to/android-ndk-r25c
export UNBOUND_ANDROID_LIB=/path/to/Unbound-Ports/build/android/arm64-v8a/libsoh.so

# 2. Run the build script
cd soh-android-mod
./build_android_mod.sh
```

### Output

The build produces: `build/android_arm64/packages/Release/hello_harkinian.o2r`

This `.o2r` file contains:
- `manifest.json` - Mod metadata
- `bin/android_arm64/hello_harkinian.so` - The compiled mod binary for Android ARM64

## Installing on Android

1. **Copy the mod to your device:**
   ```bash
   adb push build/android_arm64/packages/Release/hello_harkinian.o2r \
       /sdcard/Unbound/mods/
   ```

2. **Or manually copy via file manager:**
   - Copy `hello_harkinian.o2r` to `/storage/emulated/0/Unbound/mods/` on your device

3. **Restart Ship of Harkinian** on your Android device

## Testing the Mod

1. Launch Ship of Harkinian on Android
2. Load a save file
3. Open **Developer Tools > Console** (in the menu bar)
4. Run these commands:
   ```
   give custom_item "arthurcorp.hello_harkinian"
   equip custom_item "arthurcorp.hello_harkinian" cleft
   ```
5. Press **C-Left** (or the touch equivalent) to activate the item
6. Check the log output - you should see "Hello from ARTHURCORP!"

## Mod Source Explanation

### manifest.json
```json
{
    "name": "hello_harkinian",
    "author": "ARTHURCORP",
    "version": "1.0.0",
    "description": "A basic Android-compatible mod..."
}
```
- `name`: Unique identifier for the mod
- `author`: Your name/handle
- `version`: Semantic version
- `description`: Shown in the mod list

### hello_harkinian.c
Key components:
1. **`ModSetApi`** - Receives the mod API table from the game
2. **`ModGetRequirements`** - Lists required hooks (prevents loading on incompatible game versions)
3. **`ModInit`** - Registers the custom item and hooks
4. **Custom Item** - Uses `Z64Items` helpers to define an instant-use C-button item

## Building for Other Platforms

To build for Windows, Linux, or macOS, use the standard build script:

```bash
cd soh-android-mod
python ../Unbound-Ports/mod-sdk/build_mods.py --game /path/to/SoH/Unbound
```

This produces a universal `.o2r` with binaries for all platforms.

## Android-Specific Notes

- **Architecture**: Only `arm64-v8a` (64-bit ARM) is supported for mods
- **API Level**: Minimum Android 7.0 (API 24)
- **Linking**: Mods link against `libsoh.so` from the matching Android game build
- **Loading**: The game loads `bin/android_arm64/modname.so` from the `.o2r` on Android

## Troubleshooting

### "ANDROID_NDK_HOME not set"
Install Android NDK and set the environment variable:
```bash
export ANDROID_NDK_HOME=/opt/android-ndk-r25c
```

### "libsoh.so not found"
Build Ship of Harkinian for Android first, or point to the correct location:
```bash
export UNBOUND_ANDROID_LIB=/path/to/your/libsoh.so
```

### Mod doesn't load on Android
- Check the game log at `/storage/emulated/0/Unbound/logs/`
- Ensure the `.o2r` is in the correct `mods/` folder
- Verify the mod was built for `android_arm64` platform

### "Missing hook" error
The mod requires `OnSceneInit` hook. Update the game to a newer Unbound release that includes this hook.

## Extending the Mod

To add more features, see the Unbound Mod SDK documentation:
- [Items](https://github.com/HarbourMasters/Shipwright/blob/unbound-mod-nei/mod-sdk/docs/ITEMS.md) - Custom items, equipment, upgrades
- [Forms](https://github.com/HarbourMasters/Shipwright/blob/unbound-mod-nei/mod-sdk/docs/FORMS.md) - Transformations
- [Actors](https://github.com/HarbourMasters/Shipwright/blob/unbound-mod-nei/mod-sdk/docs/ACTORS.md) - Custom enemies/NPCs
- [Hooks](https://github.com/HarbourMasters/Shipwright/blob/unbound-mod-nei/mod-sdk/docs/HOOKS.md) - Game events and callbacks

## License

This example mod is provided as a template for ARTHURCORP mod development.