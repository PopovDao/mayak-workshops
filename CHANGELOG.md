# Changelog

## 1.3.0

- Preview embedded GLBs, compare two looks at the same pose, inspect joints and step through clips in the Characters workshop.
- Include the Warden, a 52-joint sample with 12 animations, plus import examples for Godot, Unity Humanoid and Unreal Interchange. Add optional configuration for Blender, MPFB, Khronos validation and Humanoit Companion.
- Check player clearance and floor support on the 2D and 3D plans. Compare independent batches of layout edits against one revision.
- Expand the optional local MCP server from 13 to 21 tools. Character actions use catalog IDs.
- Build two Rust extensions for the portable release and retain Python implementations. Publish [paired measurements](Documentation/Benchmarks.md), parity tests, a local verifier and [asset credits](Characters/Notices/Materials.md).

## 1.2.0

- Package a stock Unreal level as a Windows Development build. The workbench verifies a rendered frame in the packaged player and keeps logs outside the output.
- Keep the editor game mode and Windows export as separate controls.
- Replay all five supplied movement examples. Short taps account for the taller jump. The camera check now follows the moved gatepost.
- Retry the Godot editor import once for a specific shutdown diagnostic. Keep both logs and stop on other errors.
- Flag missed targets in the movement report. The trace remains an example input sequence, so a custom path can require different controls.

## 1.1.0

First public Windows release.

- Start from a playable 2D route or 3D courtyard and edit a plan with undo and separate versions.
- Compare a change with a revision check, transfer a layout or review transforms in a native editor.
- Build Windows players with Godot and Unity. Generate and run a map with Unreal Editor.
- Capture native frames separately from the fast Godot preview.
- Create an editable Blender layout and static GLB. Optionally review the GLB through Twinmotion's local MCP service.
- Connect an assistant through 13 optional stdio tools. Keep confirmation in the editor.
- Check the portable package against its file manifest and follow the illustrated offline guide.

See [Build and verification](Documentation/Build.md) for test boundaries and [the command reference](Documentation/Interface.md) for editor settings.
