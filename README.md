# DeskPal: a Desktop Mate-style AI companion for Android

A character floats above your other apps, wanders along the bottom of the screen, falls asleep
when ignored, and chats with you by text or voice using an LLM.

**Status: first scaffold, written without access to an Android toolchain, so it has not been
compiled or run. Expect to fix a few small compile errors on first sync.**

## What's here

| Piece | File |
|---|---|
| Floating overlay + chat UI + drag/tap | `OverlayService.kt` |
| Wander / stand / sleep behaviour | `character/IdleBehavior.kt` |
| Character abstraction (Live2D plugs in here) | `character/CharacterView.kt` |
| Placeholder blob so it runs with no model | `character/PlaceholderCharacterView.kt` |
| Cloud LLM (Claude Messages API) | `ai/CloudLlmBackend.kt` |
| On-device LLM (MediaPipe, Gemma `.task`) | `ai/LocalLlmBackend.kt` |
| Speech-to-text, text-to-speech, lip-sync flap | `voice/VoiceIO.kt` |
| Persona prompt + `[happy]`-style emotion tags | `Persona.kt` |
| Settings screen | `MainActivity.kt` |

The model is told to start every reply with an emotion tag. `Persona.parse` turns that into a
`CharState`, so the character reacts to what it says.

## Run it

1. Open this folder in Android Studio (Gradle 8.7 / JDK 17). Let it sync.
2. Run on a real device (Android 8+; emulator overlays and speech work poorly).
3. In the app: grant overlay permission, grant mic/notifications, enter your API key, Start.
4. Tap the character to open the chat box. Drag to move it. Leave it alone for 90 s and it sleeps.

On-device mode: download a MediaPipe-compatible model (e.g. a Gemma `.task` file), then
`adb push model.task /sdcard/Android/data/com.example.deskpal/files/model.task`.

## Adding Live2D

Live2D's Cubism SDK needs you to accept its licence on their site, so it can't be bundled here.

1. Download **Cubism SDK for Java** from live2d.com, and check its licence terms for your use
   (free for small/individual use, paid above a revenue threshold; published apps need the
   Cubism SDK release licence).
2. Copy the SDK's `Core` (`live2dcubismcore.aar`/`.so`) and `Framework` sources into the project, and
   add your model folder (`.model3.json`, `.moc3`, textures, motions) to `app/src/main/assets/`.
3. Create `Live2DCharacterView : GLSurfaceView, CharacterView` using the SDK's sample
   renderer (`LAppModel`/`LAppView` in the Demo project). Make it transparent:
   ```kotlin
   setEGLContextClientVersion(2)
   setEGLConfigChooser(8, 8, 8, 8, 16, 0)
   setZOrderOnTop(true)
   holder.setFormat(PixelFormat.TRANSLUCENT)
   ```
4. Implement the interface:
   - `setState` -> start a motion group / expression (STAND -> `Idle`, HAPPY -> expression `f01`, etc.;
     names depend on your model).
   - `setMouthOpen` -> set parameter `ParamMouthOpenY` each frame.
   - `setFacingLeft` -> flip the model matrix horizontally.
   - Optional: drive `ParamAngleX/Y` from drag position for head-follow.
5. In `OverlayService`, change the `character` field type to `CharacterView` and construct your
   Live2D view instead of `PlaceholderCharacterView`, adding `character.view` to the layout.
   (The few `character.setOnTouchListener` calls go on `character.view`.)

## Known rough edges / next steps

- Keyboard over an overlay window can be fussy; `SOFT_INPUT_ADJUST_RESIZE` is set but behaviour
  varies by device and keyboard.
- Wandering moves the whole window with `updateViewLayout` at 20 Hz. Fine for a prototype; for smoother
  motion animate the character inside a full-width, touch-through window instead.
- API key is stored in plain SharedPreferences. For anything you distribute, route requests through
  your own server (change `endpoint` in `CloudLlmBackend`).
- Ideas: persistent memory of past chats, reacting to the foreground app, proactive check-ins via
  notifications, wake-word, streaming replies.

## Voice commands, actions and characters (v2)

**Instant commands** (no AI call): "go left", "go right", "stop", "come here", "sleep", "wake up", "faster", "slower".

**AI actions.** The AI can add `[do: ...]` tags to its reply: `open_app`, `open_url`, `take_photo`
(opens the camera; you press the shutter), `torch_on/off`, `uninstall_app`, and with Full control
`go_home`, `go_back`, `recents`, `notifications`, `screenshot`, `scroll_up/down`, `tap`, `read_screen`.

Safety rules built in:
- Uninstalling, tapping on screen and reading the screen always ask you first (Yes/No bubble).
- Uninstall only opens Android's own confirmation; system apps are refused.
- The accessibility service refuses to act on Android's installer/permission dialogs.
- Screen text is never saved to chat history. With a cloud AI it is sent to that provider when you approve a read.

**Full control setup.** Settings > Accessibility > DeskPal > On. On Android 13+ sideloaded apps may first need
App info > three-dot menu > "Allow restricted settings".

**Characters.** Name, gender, personality, speaking style, hair/body colour, look (cat ears / spiky / long hair),
voice pitch and speed are all editable. Three starting templates are included. The companion also keeps
a short memory of facts you tell it (`[remember: ...]`) and the last 30 messages across restarts.

## 3D characters (v3)

Import a `.glb` in the app (Settings > 3D character). It is rendered with Filament and its built-in
animations are mapped to poses (stand, walk, sleep, talk, happy, sad, surprised) by name, editable in settings.
- `.obj` is converted to `.glb` on import (grey, geometry only, no animations).
- FBX/USD and others are not read on the phone. Convert to `.glb` first (Blender, or a free online converter).
- "Add animations" merges animations from a second `.glb` by matching bone names, so it only works when both files
  use the same skeleton (e.g. Mixamo). Bone scale/rest-pose differences can still make it look off.
- If something crashes, the app now shows the last error at the top of its screen with a Copy button.
