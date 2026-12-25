# PROJECT DUSKLIGHT — Adreno GPU Geometry Loading Issue

## Project Location
`/root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/`

## Source
`/root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/`

## Problem Statement
On Adreno GPUs (Qualcomm Snapdragon, common in Android devices), no geometry loads — pretty much everything except UI is nonexistent. UI renders correctly, indicating WebGPU device creation, surface, and presentation all work. The failure is specific to 3D geometry rendering through the draw pipeline.

## Project Type
C++ WebGPU application using the `aurora` graphics library with WGSL shaders. Translates GameCube GX commands to WebGPU.

## Files Analyzed

| File | Purpose | Relevance |
|------|---------|-----------|
| `src/dusk/mods/svc/gfx.cpp` | WebGPU rendering service (1472 lines) | Core rendering pipeline, draw/compute/present dispatch |
| `mods/shadow_mod/res/shadow.wgsl` | Shadow composite WGSL shader | Fullscreen shadow computation |
| `mods/ao_mod/res/gtao.wgsl` | GTAO ambient occlusion WGSL shader | Compute shader with storage textures |
| `mods/ao_mod/res/preprocess_depth.wgsl` | Depth preprocessing WGSL shader | Compute shader with mip chain storage textures |
| `mods/ao_mod/res/composite.wgsl` | AO composite WGSL shader | Fullscreen AO composite |
| `src/dusk/gfx.hpp` | Graphics header | Public API declarations |
| `src/dusk/mods/svc/gfx.h` | C API header | Memory service public API |
| `libs/JSystem/src/J3DGraphBase/J3DGD.cpp` | GameCube GX to WebGPU translation | Vertex attribute format translation |
| `libs/JSystem/src/J3DGraphBase/J3DShapeDraw.cpp` | Shape drawing | Vertex buffer and draw call assembly |
| `CMakeLists.txt` | Build configuration | Build flags, Aurora integration |
| `platforms/android/app/src/main/java/com/twilitrealm/dusk/DuskActivity.java` | Android entry point | Surface creation |

## Suspected Root Causes (Ranked by Likelihood)

### 1. WGSL `texture_storage_2d<r32float, write>` — HIGHEST PROBABILITY
**Files:** `mods/ao_mod/res/gtao.wgsl` (binding 2), `mods/ao_mod/res/preprocess_depth.wgsl` (bindings 1-7)

**Issue:** `r32float` storage textures are OPTIONAL in the WebGPU spec. They require the `r32float` texture format feature which Adreno GPUs typically do NOT support. When the compute shader pipeline is created with an unsupported storage texture format, the pipeline creation fails. If the error is silently swallowed (common in mod-based rendering), the compute passes silently fail, but more importantly, if this failure cascades to the main rendering pipeline, geometry won't render.

**Fix:** Change `r32float` to `rgba8unorm` (required core WebGPU format) or add runtime feature detection with fallback.

### 2. Vertex Buffer Format — HIGH PROBABILITY
**Files:** `libs/JSystem/src/J3DGraphBase/J3DGD.cpp`, `J3DShapeDraw.cpp`

**Issue:** GameCube GX uses `GX_F32` for positions/normals and `GX_RGBA8` for colors. The translation to WebGPU vertex buffer formats through aurora may produce vertex attribute formats that Adreno doesn't support in combination with the pipeline layout. If vertex buffers are bound with incorrect strides or formats, all draw calls fail silently.

**Fix:** Audit vertex attribute format translation, ensure WebGPU-compatible formats (e.g., `float32x3` instead of `float32` if needed), verify buffer strides match attribute offsets.

### 3. Rasterizer State — HIGH PROBABILITY
**Files:** `libs/JSystem/src/J3DGraphBase/J3DGD.cpp` (J3DGDSetGenMode), `gfx.cpp`

**Issue:** GameCube uses `GX_CullMode` with specific cull settings. The translation to WebGPU `PrimitiveState` (cull mode, front face) may cause all geometry to be culled on Adreno. Adreno is particularly strict about rasterizer state consistency.

**Fix:** Audit cull mode translation, ensure front face (`ccw`/`cw`) matches the winding order of GameCube geometry, add debug output for rasterizer state.

### 4. Depth/Stencil State — MEDIUM PROBABILITY
**Files:** `gfx.cpp`, `shadow.wgsl` (comments mention reversed-Z)

**Issue:** The project uses reversed-Z depth (1.0 = nearest). If the WebGPU depth stencil state uses `depthCompare: 'less'` instead of `'greater'`, all geometry would fail depth tests on Adreno. Adreno is strict about depth state consistency.

**Fix:** Verify depth compare function matches reversed-Z convention (`greater`), ensure depth write enabled, verify depth stencil format is supported by Adreno (`depth24plus` or `depth24plus-stencil8`).

### 5. Bind Group Layout — MEDIUM PROBABILITY
**Files:** `shadow.wgsl`, `gtao.wgsl`, `preprocess_depth.wgsl`, `composite.wgsl`

**Issue:** Shaders use `@group(0)` with specific bindings. If the bind group layout created by aurora doesn't match the shader's expected bindings on Adreno (e.g., different binding indices, visibility stages, or resource types), draw calls fail silently.

**Fix:** Audit bind group layouts against shader bindings, ensure all bindings in shaders are declared in pipeline layout, add validation for binding compatibility.

### 6. Surface Format — MEDIUM PROBABILITY
**Files:** `gfx.cpp` (`configure_present_target`)

**Issue:** Surface configuration tries preferred format, then `aurora::gfx::color_format()`, then `capabilities.formats[0]`. If the selected format doesn't work well with Adreno's rendering pipeline (e.g., `bgra8unorm` vs `rgba8unorm`), geometry rendering could be affected while UI (which may use a separate surface or different configuration) works fine.

**Fix:** Add explicit format selection logic that prefers Adreno-compatible formats, log the selected format for debugging.

## Recommended Fixes (Priority Order)

### Fix 1: Storage Texture Format (gtao.wgsl, preprocess_depth.wgsl)
Change `texture_storage_2d<r32float, write>` to `texture_storage_2d<rgba8unorm, write>` and adjust shaders accordingly. Add fallback to compute without storage textures if unsupported.

### Fix 2: Vertex Attribute Format Audit (J3DGD.cpp, J3DShapeDraw.cpp)
Review all `GX_VtxAttrFmt` translations to WebGPU vertex attribute formats. Ensure `float32x3` for positions, `float32x3` for normals, `unorm8x4` for colors. Verify buffer strides.

### Fix 3: Rasterizer State Audit (J3DGD.cpp)
Review `J3DGDSetGenMode` cull mode translation. Ensure `cullMode` matches GameCube intent, `frontFace` matches geometry winding.

### Fix 4: Depth Stencil State Audit (gfx.cpp, shader comments)
Verify depth compare is `greater` for reversed-Z, depth write enabled, depth stencil format is `depth24plus` (Adreno-compatible).

### Fix 5: Surface Format Selection (gfx.cpp `configure_present_target`)
Add explicit Adreno-compatible format preferences. Log selected format for debugging.

### Fix 6: Bind Group Layout Validation (gfx.cpp draw type registration)
Add validation that shader bindings match pipeline layout bindings before draw calls.

## Implementation Plan

### Phase 1: Diagnosis
1. Add WebGPU error callbacks and device lost handlers
2. Add pipeline creation error logging
3. Log all WebGPU object creation results
4. Test on Adreno device to capture specific error messages

### Phase 2: Fixes
1. Fix storage texture formats in WGSL shaders
2. Fix vertex attribute formats if needed
3. Fix rasterizer/depth state if needed
4. Fix surface format selection if needed

### Phase 3: Verification
1. Rebuild and test on Adreno device
2. Verify geometry loads correctly
3. Verify UI still works
4. Document all changes

## Files to Modify

| File | Changes |
|------|---------|
| `mods/ao_mod/res/gtao.wgsl` | Change `r32float` storage textures to `rgba8unorm` |
| `mods/ao_mod/res/preprocess_depth.wgsl` | Change `r32float` storage textures to `rgba8unorm` |
| `libs/JSystem/src/J3DGraphBase/J3DGD.cpp` | Audit vertex attribute format translation |
| `libs/JSystem/src/J3DGraphBase/J3DShapeDraw.cpp` | Verify buffer strides and draw call assembly |
| `src/dusk/mods/svc/gfx.cpp` | Fix surface format selection, add error logging |

## Status
IN_PROGRESS
