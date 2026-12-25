# PROJECT DUSKLIGHT — Adreno GPU Geometry Fix

## Date
2026-12-15

## Status
IMPLEMENTED

## Root Cause Analysis

The Adreno GPU geometry loading issue was caused by **WebGPU storage texture format incompatibility**. Adreno GPUs (common in Qualcomm Snapdragon Android devices) do NOT support the `r32float` and `r32uint` texture storage formats required by WebGPU's optional `r32float` storage texture feature. When the compute shader pipelines were created with these formats, they failed silently on Adreno, causing geometry rendering to fail while UI (which uses separate rendering paths) continued to work.

## Changes Made

### 1. WGSL Shader Storage Texture Formats (3 files fixed)

**Problem:** `r32float` and `r32uint` storage textures are OPTIONAL in WebGPU and NOT supported by Adreno GPUs.

| File | Change |
|------|--------|
| `mods/ao_mod/res/gtao.wgsl` | `texture_storage_2d<r32float, write>` → `texture_storage_2d<rgba8unorm, write>`; `texture_storage_2d<r32uint, write>` → `texture_storage_2d<rgba8uint, write>` |
| `mods/ao_mod/res/preprocess_depth.wgsl` | All 5 `texture_storage_2d<r32float, write>` → `texture_storage_2d<rgba8unorm, write>` |
| `mods/ao_mod/res/denoise.wgsl` | `texture_storage_2d<r32float, write>` → `texture_storage_2d<rgba8unorm, write>` |

### 2. Depth Difference Encoding (gtao.wgsl)

**Problem:** `r32uint` storage texture was used with `pack4x8unorm` to pack 4 edge weights into a single uint. With `rgba8uint`, we need separate channels.

**Change:** Replaced `pack4x8unorm(edge_info)` with per-channel `u32(edge_info.x * 255.0)` etc.

### 3. Edge Decoding (denoise.wgsl)

**Problem:** `unpack4x8unorm()` read from a single channel of `r32uint` texture.

**Change:** Changed to read all 4 channels (`raw.r, raw.g, raw.b, raw.a`) and divide by 255.0 to reconstruct the original float values.

### 4. Surface Format Selection (gfx.cpp)

**Problem:** Surface format selection used `aurora::gfx::color_format()` as fallback without preferring Adreno-compatible formats.

**Change:** Added explicit preference for `bgra8unorm` (widely supported on Adreno), then `rgba8unorm`, then their SRGB variants, before falling back to `aurora::gfx::color_format()`.

### 5. WebGPU Uncaptured Error Callback (gfx.cpp)

**Problem:** No error callback was set on the WebGPU device, so Adreno pipeline creation failures went unreported.

**Change:** Added `gfx_setup_error_callback()` function that sets `device.SetUncapturedErrorCallback()` to log WebGPU errors (Validation, OutOfMemory, Internal, DeviceLost). Called from `gfx_get_device_info()` when the device is first queried by mods.

## Files Modified

| File | Changes |
|------|---------|
| `mods/ao_mod/res/gtao.wgsl` | Storage texture format `r32float`→`rgba8unorm`, `r32uint`→`rgba8uint`; edge packing changed from `pack4x8unorm` to per-channel encoding |
| `mods/ao_mod/res/preprocess_depth.wgsl` | All 5 storage textures `r32float`→`rgba8unorm` |
| `mods/ao_mod/res/denoise.wgsl` | Storage texture `r32float`→`rgba8unorm`; edge loading changed from `unpack4x8unorm` to per-channel read |
| `src/dusk/mods/svc/gfx.cpp` | Added `gfx_setup_error_callback()` with WebGPU error logging; added preferred surface format list (bgra8unorm first); called error callback from `gfx_get_device_info()` |

## Testing

1. Build the project for Android (Adreno GPU target)
2. Deploy to an Adreno-powered device
3. Verify geometry renders correctly (not just UI)
4. Check logs for WebGPU uncaptured errors
5. Verify no silent pipeline creation failures

## Additional Recommendations

1. Add WebGPU device lost handler to recover from Adreno GPU resets
2. Add pipeline creation validation with explicit error messages
3. Consider adding a fallback rendering path for Adreno-specific limitations
4. Test on multiple Adreno GPU generations (Adreno 6xx, 7xx, 8xx)
