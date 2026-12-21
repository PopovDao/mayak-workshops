<p align="center"><img src="Hub/art/mark.svg" width="66" alt=""></p>

# Mayak Workshops

**Preview an animated character, test where the player can start and play a new version of a level.** Mayak is a local Windows workbench for Godot, Unity and Unreal Engine. Use the desktop app, run the same checks in PowerShell or connect a local MCP client.

[**Download Windows x64 · 1.3.0**](https://github.com/PopovDao/mayak-workshops/releases/download/v1.3.0/Mayak-Workshops-1.3.0-windows-x64.zip) · [Release notes and checksum](https://github.com/PopovDao/mayak-workshops/releases/tag/v1.3.0) · [First project](START.md) · [Build from source](Documentation/Build.md)

![The character workshop with the animated Warden, clip list and geometry checks](Documentation/Characters.png)

## Start in a minute

1. Download the **Windows x64 ZIP** from [Releases](https://github.com/PopovDao/mayak-workshops/releases/latest). Verify the SHA-256 digest with the accompanying `SHA256SUMS.txt`. The executable is unsigned. The GitHub source archives require a development setup.
2. Extract the entire ZIP into a new writable folder such as `C:\Games\Mayak`. Keep `Mayak.exe`, `Mayak.pck` and the other folders together. Keep existing projects and local settings in a separate backup when upgrading.
3. Launch **Mayak.exe → Characters**. Select **Ember**, play **Cast** and pause with Space. Scrub the timeline, then press Tab to switch between two costumes at the same point. Try **In game** to judge the silhouette from above.
4. Return to **Projects → Godot 3D → Sun Gate**. Press **F6 → Start points**, pick a supported position and **Save version**. Press **F5** to play the copy. Use WASD, right-drag to look, Space to jump, Shift to dash, R to restart and Esc to return.

The Windows package includes Godot, export templates, Python and two native extensions. The first run creates four starter projects. The Godot examples and local character preview work offline without an account. Run `.\verify-workshops.cmd` in the extracted folder to check file hashes and compare the sample results. Open `Guide.html` for local instructions and interactive comparisons.

## What changed in 1.3

| Compare a pose | Find a start |
| --- | --- |
| [![Ember paused during Cast](Documentation/Ember.png)](Documentation/Character-tools.md) | [![Start points on the Sun Gate plan](Documentation/Start-points.png)](Documentation/Layouts.md) |
| Inspect a GLB, show bones, step through clips and export a copy. [Character guide](Documentation/Character-tools.md) | Check clearance and support at the current height before trying the route. [Layout guide](Documentation/Layouts.md) |

**Try the Warden in your editor.** The [example package](Characters/Example/IMPORT.txt) includes Godot and Unreal GLBs and a Unity Humanoid FBX. We imported the 52-joint character with 12 clips in all three editors. Making a new FBX requires Blender. The [asset credits](Characters/Notices/Materials.md) cover the body, wardrobe, motion and joint naming. Optional MPFB, Khronos validation and Humanoit Companion setup is separate.

**Where Rust helps.** In 25 paired runs, checking the three sample GLBs took a median of 216 ms with Rust and 474 ms with Python. One small layout command was faster in Python. See the [timings, raw data and repeatable commands](Documentation/Benchmarks.md). Python remains available for both workflows.

![The Projects view with Godot 3D selected](Documentation/Home.png)

## One design question, two playable answers

Is the entrance wide enough to dash through at an angle? The included [ten-object edit](Examples/widen.json) moves both posts, their supports and lamps, then resizes the beams. The two frames use the same camera.

| Original | Wider entrance |
| --- | --- |
| ![Two closely spaced posts](Documentation/GateBefore.png) | ![The same level with wider gates](Documentation/GateAfter.png) |

Run the same experiment in PowerShell from the extracted folder. The preview includes a revision hash. If another edit has changed the source, the last step that creates the copy will stop.

```powershell
.\studio.cmd seed
$plan = .\studio.cmd plan Atrium --file Examples\widen.json | ConvertFrom-Json
$plan.diff.edited
.\studio.cmd fork Atrium WideGate --file Examples\widen.json --expected $plan.base_hash
.\studio.cmd play WideGate
```

Choose a new ID if `WideGate` already exists. Try [a different sky](Examples/twilight.json) or [a 2D route edit](Examples/steps.json) next.

## What each workshop produces

| Target | Verified workflow on Windows x64 | Installation |
| --- | --- | --- |
| Godot 2D | Edit the platform route, add a PNG, play, replay movement checks and export a Windows game | Godot 4.7.2 Standard included |
| Godot 3D | Edit a 3D layout, add static GLB geometry, take a frame and export a Windows game | Same built-in runtime |
| [Unity 6](Templates/unity/OPEN.md) | Generate an editable `.unity` scene, play with the sample controller, review transforms, capture a camera frame and build a Windows player | Separate Unity 6000.3.31f1 editor with a valid license |
| [Unreal Engine 5](Templates/unreal/OPEN.md) | Generate an editable `.umap` with lighting, camera and Player Start, review transforms, run the map and [package a Windows prototype](Templates/unreal/OPEN.md#build-a-windows-prototype) | Unreal Editor 5.9.0 with scripting plugins. Packaging also needs its Windows tools and SDK |
| [Blender and Twinmotion](Documentation/Twinmotion.md) | Export a `.blend` file and static GLB, import into a starter scene and capture the Twinmotion viewport | Optional Blender 5.2 and Twinmotion 2027.1 |

### The same layout in four renderers

| Godot 3D | Unity |
| --- | --- |
| ![Godot gameplay view](Hub/art/g3.png) | ![Camera in the generated Unity scene](Documentation/Unity.png) |
| **Unreal Engine** | **Twinmotion** |
| ![Camera in the saved Unreal map](Documentation/Unreal.png) | ![Twinmotion evening lighting study](Documentation/Twinmotion.png) |

These are engine captures. The cameras and lights differ. F5 on a Unity or Unreal project opens a quick **Godot preview**. Use **Create .unity** or **Create .umap**, then the native frame or editor controls for the actual target. An installed editor and a successful scene test have distinct indicators.

### Try the Unreal level without the editor

After **Create .umap**, choose **Run map** for the editor's game mode or **Build Win64** for a standalone test. Mayak packages a copy, opens it offscreen and checks the startup map and a 1280 × 720 frame. The path to the frame is in the build report. A detail check catches an empty sky. Review the image yourself for framing and art direction.

| Standing at the start | Against the columns in the Windows player |
| --- | --- |
| ![View from the start of the lane](Documentation/PlayerStart.png) | ![The columns after holding W](Documentation/PlayerWalk.png) |

The two images above use the same Windows player with and without forward input. Fly with WASD and the mouse. E goes up, Q goes down. This layout test has no collectibles or scoring.

## Change a level with an assistant

An optional [local MCP server](Documentation/Interface.md#optional-mcp-setup) exposes 21 tools over standard input and output. An assistant can read a layout, propose exact changes, fork a revision, capture a preview or queue a transform proposal. It can also list characters, inspect rig data, package an import or compare start positions. The decision to apply a proposal stays in the editor.

> Read Atrium. Widen the gate enough for two players to pass. Keep the spawn fixed and show me every object you plan to change. Wait for my review.

Take a **snapshot** in the editor to bring hand adjustments into the next version. Inspect it with `.\studio.cmd live Atrium` before forking with `--live`. Read the [coordinate contract](Documentation/Interface.md#coordinate-contract) for units, allowed transforms and edge cases.

## Boundaries

- This is a prototyping tool for managed projects. The shared data includes named objects, transforms, layout settings and basic gameplay parameters. Engine-specific scripts, rigs, materials and arbitrary projects require their own workflows.
- Unreal packaging targets the standard Mayak geometry and materials with a free camera. Use your own Unreal project for custom gameplay, plugins and production builds.
- Blender exports the built-in layout geometry. A layout with custom model references must be handled separately. Twinmotion's local MCP connection is optional. Mayak does not enable the server or change its network settings.
- Settings, project history and evidence are local. Connected clients and optional editors have their own data and licensing policies. Open trusted projects only. [Security and privacy](SECURITY.md)

## Improve Mayak

[Report a reproducible issue](../../issues) or [send a contribution](CONTRIBUTING.md). An example layout, an editor compatibility result or a small failing test is especially useful. If Mayak helps your project, a star makes the repository easier to find.

Original code and examples are available under the [MIT license](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for runtime, font, character and dependency licenses.
