# PROJECT DUSKLIGHT — Initial Technical Analysis: Adreno GPU Geometry Loading Issue

**Analyst:** Pi (Lightweight Coding & Technical Specialist)
**Date:** 2026-12-14
**Project Path:** `/root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/`

---

## Executive Summary

This analysis identifies **12 categories of potential Adreno GPU incompatibilities** in the PROJECT DUSKLIGHT rendering pipeline. The primary suspect for "geometry doesn't load" is **storage texture format support** (`R32Float` as `storage` binding) combined with **bind group storage texture count exceeding Adreno's limits**. Secondary suspects include **reversed-Z depth handling in offscreen passes**, **MSAA sample count mismatches**, and **silent shader compilation failures** due to unsupported WGSL features.

---

## 1. WebGPU/WGSL Feature Compatibility Matrix

| Feature | Used In | Adreno Risk Level | Notes |
|---------|---------|-------------------|-------|
| `texture_storage_2d<r32float, write>` | `preprocess_depth.wgsl`, `gtao.wgsl`, `denoise.wgsl` | 🔴 **CRITICAL** | Adreno WebGPU may not support R32Float as storage format. Core WebGPU requires R32Float *read* but *write* is optional. |
| `texture_storage_2d<r32uint, write>` | `gtao.wgsl` (depth_differences) | 🟠 **HIGH** | R32Uint storage write similarly optional. |
| `texture_2d<f32>` (depth textures) | `shadow.wgsl`, `gtao.wgsl`, `composite.wgsl` | 🟡 **MEDIUM** | Depth texture sampling requires `depth-clip-control` or `texture-depth` features. |
| `workgroupBarrier()` + shared memory | `preprocess_depth.wgsl` | 🟢 **LOW** | Standard WebGPU compute feature. |
| `pack4x8unorm` / `unpack4x8unorm` | `gtao.wgsl`, `denoise.wgsl` | 🟢 **LOW** | Core WGSL. |
| `mat4x4f`, `vec*`, `array<>` | All shaders | 🟢 **LOW** | Core WGSL. |
| Fullscreen triangle via `vertex_index` | `shadow.wgsl`, `composite.wgsl` | 🟢 **LOW** | Standard technique. |
| `textureLoad` (non-filtered) | All shaders | 🟢 **LOW** | Avoids filterable format requirements. Good. |
| Mipmapped storage textures (5 levels) | `preprocess_depth.wgsl` | 🟠 **HIGH** | `mipLevelCount=5` on `R32Float` storage texture. Adreno may not support mipmapped storage. |
| Multiple storage textures per bind group | `gtao.wgsl` (6 storage), `denoise.wgsl` (3 storage) | 🔴 **CRITICAL** | Adreno may have low `maxStorageTexturesPerBindGroup` or `maxStorageTexturesPerShaderStage` limits. |
| `R16Uint` texture for Hilbert LUT | `ao_mod/mod.cpp` + `gtao.wgsl` | 🟢 **LOW** | Well-supported format. |

---

## 2. Vertex Buffer / Geometry Pipeline Issues

### 2.1 Scene Geometry Path (GX → Aurora → WebGPU)
The "geometry" in Dusklight primarily comes from **GameCube GX display lists** replayed through Aurora's GX emulation, not from WebGPU vertex buffers directly.

**Flow:**
```
Game J3D draw lists → Aurora GX emulation → WebGPU draw calls (via aurora::gfx)
```

**Adreno Risk Points:**
- **Aurora's GX→WebGPU translation layer** (`extern/aurora` - not in extracted source) handles vertex format conversion
- If Aurora uses vertex formats not supported by Adreno's WebGPU backend (e.g., `unorm8x4`, `snorm8x4`, certain `uint` formats), geometry will not render
- The `GfxDrawContext` provides `vertex_buffer` and `index_buffer` but mods use fullscreen triangles (no vertex input)

### 2.2 Mod Draw Types (Fullscreen Post-Effects)
Both `shadow_mod` and `ao_mod` use **fullscreen triangles** generated in vertex shader:
```wgsl
@vertex
fn vs_main(@builtin(vertex_index) index: u32) -> VertexOutput {
    let uv = vec2f(f32((index << 1u) & 2u), f32(index & 2u));
    out.position = vec4f(uv * vec2f(2.0, -2.0) + vec2f(-1.0, 1.0), 0.0, 1.0);
    out.uv = uv;
    return out;
}
```
- **No vertex buffer binding** — relies on `vertex_index` builtin
- **Zero risk** for Adreno vertex buffer compatibility

### 2.3 Shadow Map Geometry (Scene Replay)
`shadow_mod` creates an offscreen pass and replays opaque scene lists from light view:
```cpp
svc_gfx->create_pass(mod_ctx, mapSize, mapSize);
// ... set GX state ...
draw_opaque_scene_lists();  // Aurora GX emulation renders to offscreen pass
```
- Geometry here is **Aurora-internal**, not WebGPU vertex buffers
- Failure mode: offscreen pass creation fails, or resolve_pass returns null textures

---

## 3. Pipeline State Analysis

### 3.1 Depth/Stencil State

| Pipeline | Depth Write | Depth Compare | Format Source | Adreno Risk |
|----------|-------------|---------------|---------------|-------------|
| Shadow composite | `False` | `Always` | `targetLayout.depth_stencil_format` | 🟡 Medium |
| AO composite | `False` | `Always` | `targetLayout.depth_stencil_format` | 🟡 Medium |
| Shadow map (offscreen) | `True` (GX_LEQUAL) | `GX_LEQUAL` | Aurora internal | 🔴 High |
| Scene pass | Aurora managed | Aurora managed | `aurora::gfx::depth_format()` | 🔴 High |

**Critical Finding:** `gfx.cpp:182` shows `uses_reversed_z = aurora::gfx::uses_reversed_z()`. The entire pipeline assumes **reversed-Z (1.0 = near, 0.0 = far)**.

**Adreno Reversed-Z Risk:** 
- Adreno's WebGPU backend *should* support reversed-Z via `depth-clip-control` extension
- However, if the surface/depth texture format doesn't support it, or if `depthCompare` is misconfigured, geometry will be depth-rejected
- Shadow shader explicitly handles reversed-Z: `// Reversed depth: a larger stored value is closer to the light`

### 3.2 Rasterizer State
- **No explicit rasterizer descriptor** in pipeline creation → uses defaults
- Default: `cullMode = None`, `frontFace = CCW`, `depthBias = 0`
- **Risk:** If Aurora's scene pass uses different culling/winding, mod fullscreen triangles could be culled (unlikely with `cullMode=None`)

### 3.3 Blend State
```cpp
// Multiply blend (shadow/AO composite)
WGPUBlendState blendState{
    .color = {.operation = Add, .srcFactor = Dst, .dstFactor = Zero},
    .alpha = {.operation = Add, .srcFactor = Zero, .dstFactor = One},
};
```
- **Multiply blend** (`result = dst * src`) — standard for deferred shadow/AO
- **Adreno Risk:** Low. Well-supported blend mode.

### 3.4 MSAA Sample Count
```cpp
pipelineDesc.multisample.count = targetLayout.sample_count;  // From scene target layout
```
- Sample count comes from **Aurora's scene render target layout**
- If Aurora creates MSAA scene pass (e.g., 4x) but Adreno doesn't support that sample count for the surface format, pipeline creation fails silently
- **Check needed:** `GfxDeviceInfo.sample_count` value on Adreno

---

## 4. Bind Group Layout Issues

### 4.1 Storage Texture Count Explosion (🔴 CRITICAL)

**GTAO Bind Group (gtao.wgsl @group(0)):**
```
binding(0): texture_2d<f32>              // preprocessed_depth (sampled)
binding(1): texture_2d<u32>              // hilbert_index_lut (sampled)
binding(2): texture_storage_2d<r32float> // ambient_occlusion (storage WRITE)
binding(3): texture_storage_2d<r32uint>  // depth_differences (storage WRITE)
binding(4): uniform buffer
binding(5): texture_2d<f32>              // scene_normals (sampled)
```
→ **2 storage textures + 3 sampled textures**

**Preprocess Depth Bind Group (preprocess_depth.wgsl @group(0)):**
```
binding(0): texture_2d<f32>                 // input_depth (sampled)
binding(1-4): texture_storage_2d<r32float>  // preprocessed_depth_mip0-3 (storage WRITE) — 4 storage!
binding(5): uniform buffer
binding(6): texture_2d<f32>                 // preprocessed_depth_mip3_in (sampled) — for mip4
binding(7): texture_storage_2d<r32float>    // preprocessed_depth_mip4 (storage WRITE)
```
→ **5 storage textures in one bind group (preprocess), 1 in mip4 dispatch**

**Denoise Bind Group (denoise.wgsl @group(0)):**
```
binding(0): texture_2d<f32>              // ambient_occlusion_noisy (sampled)
binding(1): texture_2d<u32>              // depth_differences (sampled)
binding(2): texture_storage_2d<r32float> // ambient_occlusion (storage WRITE)
binding(3): uniform buffer
```
→ **1 storage texture**

### 4.2 Adreno Limits (Estimated from Qualcomm WebGPU Implementation)
| Limit | Typical Desktop | Adreno (Est.) | Required |
|-------|-----------------|---------------|----------|
| `maxStorageTexturesPerBindGroup` | 8-16 | **4-8** | **5** (preprocess) |
| `maxStorageTexturesPerShaderStage` | 16-32 | **8-16** | **5** (preprocess) + 2 (GTAO) = 7 |
| `maxSampledTexturesPerShaderStage` | 16-32 | **16** | 3-5 (OK) |
| `maxBindGroups` | 4-8 | **4** | 1 (OK) |

**VERDICT:** The **preprocess_depth** shader's 5 storage textures in one bind group **likely exceeds Adreno's `maxStorageTexturesPerBindGroup` limit**. This would cause pipeline creation to fail or bind group creation to return null.

---

## 5. Texture Format Compatibility

### 5.1 Formats Used

| Texture | Format | Usage | Adreno Support |
|---------|--------|-------|----------------|
| Scene color | `aurora::gfx::color_format()` | RenderAttachment | Likely `BGRA8Unorm` — OK |
| Scene depth | `aurora::gfx::depth_format()` | DepthStencilAttachment | Likely `Depth24PlusStencil8` — OK |
| Shadow map (depth) | Same as scene depth | Sampled in shader | Needs `texture-depth` feature |
| Scene depth snapshot | `R32Float` (resolved) | Sampled in shader | OK if readable |
| Preprocessed depth MIPs | `R32Float` | **Storage WRITE** | 🔴 **UNLIKELY** |
| AO noisy/final | `R32Float` | **Storage WRITE** | 🔴 **UNLIKELY** |
| Depth differences | `R32Uint` | **Storage WRITE** | 🟠 **MAYBE** |
| Hilbert LUT | `R16Uint` | Sampled | ✅ OK |
| Light color (shadow) | `R32Float`/`RGBA32Float` | Sampled | OK |
| Present target | Surface-dependent | RenderAttachment | Configurable |

### 5.2 Present Target Configuration (gfx.cpp:200-260)
```cpp
auto format = preferredFormat;
if (format == Undefined || !surface_supports(format)) format = aurora::gfx::color_format();
if (format == Undefined || !surface_supports(format)) format = capabilities.formats[0];
```
- Falls back to surface's first supported format
- **Risk:** If `aurora::gfx::color_format()` returns format not supported by Adreno surface, fallback works
- **Alpha mode:** Falls back to `capabilities.alphaModes[0]` — OK

---

## 6. Silent Shader Compilation Failures

### 6.1 No Error Checking on Shader Module Creation
```cpp
// shadow_mod/mod.cpp:480-490
WGPUShaderModule module = wgpuDeviceCreateShaderModule(g_deviceInfo.device, &moduleDesc);
if (module == nullptr) { return false; }  // Only checks null, not compilation errors!
```

**WebGPU async compilation:** `wgpuDeviceCreateShaderModule` returns non-null even with compilation errors. Errors delivered via **device error callback** or `wgpuShaderModuleGetCompilationInfo` (async).

**Current code:** **Never checks compilation info**. If Adreno rejects WGSL (e.g., unsupported storage texture format), module handle is valid but pipeline creation fails later with no clear error.

### 6.2 Pipeline Creation Error Handling
```cpp
// shadow_mod/mod.cpp:520
outPipeline = wgpuDeviceCreateRenderPipeline(g_deviceInfo.device, &pipelineDesc);
if (outPipeline == nullptr) { return false; }
```
- Pipeline creation *can* fail synchronously for layout/format mismatches
- But shader compilation errors may only surface here
- **No debug label propagation** to help diagnose

### 6.3 Missing Device Lost / Error Callbacks
- No `wgpuDeviceSetUncapturedErrorCallback` or `wgpuDeviceSetDeviceLostCallback` registered
- Adreno device loss (common on mobile) would go undetected

---

## 7. Reversed-Z Depth Analysis

### 7.1 Usage Throughout Pipeline
- **Scene depth:** `uses_reversed_z = true` (gfx.cpp:182, GfxDrawContext)
- **Shadow map:** Rendered via GX with `GX_LEQUAL` (standard), but light projection uses reversed-Z convention in shader
- **Shadow shader:** Explicitly handles reversed-Z:
  ```wgsl
  // Reversed depth: a larger stored value is closer to the light
  fn shadow_test(texel: vec2<i32>, receiver: f32) -> f32 {
      return select(0.0, 1.0, load_shadow(texel) > receiver + uniforms.bias);
  }
  ```
- **AO shaders:** Use `reconstruct_view_space_position` with `inverse_projection` assuming reversed-Z

### 7.2 Adreno Reversed-Z Support
- WebGPU standard: `depth-clip-control` feature enables `depthClipMode = Unclipped` for reversed-Z
- Aurora must enable this feature on device creation
- **If not enabled:** Depth values outside [0,1] clipped → geometry disappears at far/near planes
- **Check needed:** Does `aurora::gfx` request `depth-clip-control` feature?

---

## 8. Offscreen Pass / Shadow Map Rendering

### 8.1 Shadow Map Creation Flow
```cpp
// shadow_mod/mod.cpp:1050
if (svc_gfx->create_pass(mod_ctx, mapSize, mapSize) != MOD_OK) { return; }
// ... GX state setup ...
draw_opaque_scene_lists();
// ...
svc_gfx->resolve_pass(mod_ctx, &resolveDesc, &resolved);
```

### 8.2 Failure Points on Adreno
1. **`create_pass`** — Creates Aurora offscreen render target. If Adreno doesn't support requested size/format/MSAA, fails silently
2. **GX viewport/scissor** — Set to `mapSize` (1024/2048/4096). 4096 may exceed Adreno max texture size
3. **`resolve_pass`** — Requests color+depth. If depth format not readable (e.g., `Depth24PlusStencil8` without `R32Float` resolve), `resolved.depth` = null
4. **Texture view creation** — `resolved.depth` used as `texture_2d<f32>` in shader. Format mismatch → bind group creation fails

### 8.3 Depth Format Mismatch Risk
```cpp
// gfx.cpp:160-165 (gfx_render_target_layout)
result.depth_stencil_format = static_cast<WGPUTextureFormat>(layout.depthStencilFormat);
```
- Scene depth format from Aurora
- Shadow shader expects `texture_2d<f32>` (float depth)
- If Aurora uses `Depth24PlusStencil8` or `Depth32FloatStencil8`, **cannot bind as `texture_2d<f32>`**
- **Fix:** Need separate depth-only texture (`R32Float`) for shader sampling, or use `texture_depth_2d` + `textureLoad` with depth aspect

---

## 9. Compute Pipeline Dispatch Issues

### 9.1 Workgroup Size & Dispatch Count
```cpp
// ao_mod/mod.cpp:580-600
wgpuComputePassEncoderDispatchWorkgroups(pass, div_ceil(data.width, 16), div_ceil(data.height, 16), 1);  // preprocess 8x8=64 threads, 2x2 texels each
wgpuComputePassEncoderDispatchWorkgroups(pass, div_ceil(std::max(data.width >> 4, 1u), 8), ...);  // mip4
wgpuComputePassEncoderDispatchWorkgroups(pass, div_ceil(data.width, 8), div_ceil(data.height, 8), 1);  // gtao 8x8
wgpuComputePassEncoderDispatchWorkgroups(pass, div_ceil(data.width, 8), div_ceil(data.height, 8), 1);  // denoise 8x8
```
- All use 8x8x1 = 64 threads (within WebGPU 256 limit)
- Dispatch counts scale with resolution — OK

### 9.2 Barrier Synchronization
- `workgroupBarrier()` in `preprocess_depth.wgsl` — correct for shared memory
- **No cross-dispatch barriers** — relies on implicit compute pass ordering (sequential in same pass)
- **Correct:** All 4 dispatches in same `ComputePassEncoder` → sequential execution guaranteed

---

## 10. Specific "Geometry Doesn't Load" Failure Modes

| # | Failure Mode | Symptom | Likelihood | Detection |
|---|--------------|---------|------------|-----------|
| 1 | **R32Float storage texture unsupported** | Compute pipelines fail to create; AO/shadow maps empty | 🔴 **VERY HIGH** | Check `wgpuDeviceCreateComputePipeline` return + compilation info |
| 2 | **maxStorageTexturesPerBindGroup exceeded (5 > limit)** | Preprocess pipeline/bind group creation fails | 🔴 **VERY HIGH** | Check bind group creation return value |
| 3 | **Depth texture format mismatch** | Shadow/AO bind groups fail; `resolved.depth` null or wrong format | 🟠 **HIGH** | Log `GfxDeviceInfo.depth_format` and `resolved.depth` format |
| 4 | **Reversed-Z not enabled on device** | Geometry clipped at far plane; shadows wrong | 🟠 **HIGH** | Check `aurora::gfx` device feature requests |
| 5 | **MSAA sample count unsupported** | Pipeline creation fails for composite passes | 🟡 **MEDIUM** | Log `GfxDeviceInfo.sample_count` |
| 6 | **Offscreen pass size > maxTextureDimension2D** | `create_pass` fails for 4096 shadow map | 🟡 **MEDIUM** | Clamp mapSize to device limits |
| 7 | **Silent shader compilation error** | Pipeline creation returns null; no error logged | 🟠 **HIGH** | Add compilation info callback |
| 8 | **Device lost during operation** | All subsequent WebGPU calls fail silently | 🟡 **MEDIUM** | Register device lost callback |
| 9 | **Bind group layout mismatch** | `wgpuDeviceCreateBindGroup` returns null | 🟡 **MEDIUM** | Check return values |
| 10 | **Surface format incompatible** | Present target configure fails | 🟢 **LOW** | Fallback logic handles this |
| 11 | **Uniform buffer offset alignment** | `push_uniform` returns range; offset not 256-byte aligned | 🟢 **LOW** | WebGPU requires 256-byte alignment |
| 12 | **Hilbert LUT format (R16Uint) unsupported** | GTAO bind group fails | 🟢 **LOW** | Well-supported format |

---

## 11. Recommended Diagnostic Steps

### 11.1 Immediate Logging Additions
```cpp
// In mod_initialize, after get_device_info:
svc_log->info(mod_ctx, "Device: color_fmt={} depth_fmt={} samples={} reversed_z={}",
    g_deviceInfo.color_format, g_deviceInfo.depth_format, 
    g_deviceInfo.sample_count, g_deviceInfo.uses_reversed_z);

// After every pipeline creation:
if (pipeline == nullptr) {
    svc_log->error(mod_ctx, "Pipeline creation failed for {}", label);
    // Add wgpuDeviceGetLimits logging here
}

// Shader compilation info callback:
wgpuDeviceSetUncapturedErrorCallback(device, [](WGPUErrorType type, const char* msg, void*) {
    svc_log->error(mod_ctx, "WebGPU error [{}]: {}", type, msg);
}, nullptr);
```

### 11.2 Storage Texture Workaround
If `R32Float` storage unsupported:
- Use `R16Float` storage (half precision) — check `shader-f16` feature
- Or use `RGBA8Unorm` storage + encode depth in channels
- Or reduce to single storage texture + ping-pong between reads/writes

### 11.3 Bind Group Restructuring
Split `preprocess_depth` into **multiple compute passes** (one per MIP level) to reduce concurrent storage textures to 1 per bind group.

### 11.4 Depth Texture Sampling Fix
Ensure shadow/AO shaders use correct binding type for depth:
```wgsl
// If depth format is Depth24PlusStencil8:
@group(0) @binding(0) var scene_depth: texture_depth_2d;  // not texture_2d<f32>
fn load_depth(uv: vec2f) -> f32 {
    return textureLoad(scene_depth, vec2<i32>(uv * size), 0).r;
}
```

---

## 12. Priority Fix Recommendations

| Priority | Fix | Files to Modify |
|----------|-----|-----------------|
| **P0** | Add shader compilation error callbacks + pipeline creation logging | `shadow_mod/src/mod.cpp`, `ao_mod/src/mod.cpp` |
| **P0** | Query and log `WGPULimits` at startup (maxStorageTexturesPerBindGroup, etc.) | `shadow_mod/src/mod.cpp`, `ao_mod/src/mod.cpp` |
| **P0** | Restructure `preprocess_depth.wgsl` to use 1 storage texture per pass (5 passes) | `mods/ao_mod/res/preprocess_depth.wgsl`, `ao_mod/src/mod.cpp` |
| **P0** | Verify depth texture format compatibility; use `texture_depth_2d` if needed | `shadow.wgsl`, `gtao.wgsl`, `composite.wgsl`, `preprocess_depth.wgsl` |
| **P1** | Clamp shadow map size to `limits.maxTextureDimension2D` | `shadow_mod/src/mod.cpp` |
| **P1** | Add device lost callback + recovery path | `gfx.cpp` (service level) or mods |
| **P1** | Validate uniform buffer offset alignment (256-byte) | `svc_gfx->push_uniform` usage in both mods |
| **P2** | Test with `R16Float` storage format fallback | `preprocess_depth.wgsl`, `gtao.wgsl`, `denoise.wgsl` |
| **P2** | Add `depth-clip-control` feature request to Aurora device creation | `extern/aurora` (outside extracted source) |

---

## 13. Conclusion

The **most probable root cause** for "geometry doesn't load on Adreno" is a **cascade failure** starting with:

1. **`R32Float` storage texture format not supported** → compute pipeline creation fails
2. **5 storage textures in preprocess bind group exceeds Adreno's limit** → bind group creation fails
3. **Silent failure** (no compilation error callback) → mod initializes but compute chain never executes
4. **AO/shadow textures remain null** → composite draws bind empty bind groups → no visual effect
5. **If scene pass also affected** (reversed-Z, MSAA, depth format) → base geometry also missing

**Immediate action:** Add comprehensive WebGPU error logging and limits querying to both mods. This will pinpoint the exact failure within minutes on an Adreno device.

---

*End of Analysis*