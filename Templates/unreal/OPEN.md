# Open this workshop in Unreal Engine

Use Unreal Editor 5.9 for Windows. This is a content-only project. It enables Python Editor Script Plugin and Editor Scripting Utilities for the editor. Review the scripts in `Content/Python` before opening a project you received from anyone else.

1. Open `Mayak.uproject`. Let shaders and plugins initialize. A new project starts in the empty entry level.
2. Save any modified maps. Choose **Mayak → 1 Build new map**. Each build creates a map under `/Game/Mayak/Maps`. Reopen an existing map there to continue editing it. The workshop remembers the latest generated map in `MayakBuilt.json`.
3. Move a named object without changing its Mayak tags. Keep it upright and avoid parenting it under a transformed actor. Save. Choose **Mayak → 2 Snapshot active map** to write `MayakLive.json` in this folder.
4. Use **Mayak → 3 Review proposal** when an edit is pending. Review the object list, then apply, decline or leave it for later. Applied changes form one editor transaction. Use Ctrl+Z to undo, then save and take another snapshot to update the workshop.
5. If the menu is missing, check both plugins and the Output Log. The same commands are available through **Execute Python Script**. Use `mayak_build.py`, `mayak_snapshot.py` or `mayak_review.py` in `Content/Python`.

Close this project before using a batch command that opens Unreal. From the workshop root, substitute your project ID for `AtriumUnreal`.

```powershell
.\studio.cmd build AtriumUnreal
.\studio.cmd editor AtriumUnreal
.\studio.cmd live AtriumUnreal
.\studio.cmd fork AtriumUnreal ReturnTrip --live --target unity
```

Take a snapshot before the last two commands. The editor uses centimeters. The portable layout and snapshots use meters. The geometry, lights, camera and Player Start belong to this level. Design your own gameplay, pawn and packaging settings in Unreal. A Godot preview runs the shared layout independently.

## Build a Windows prototype

Use a standard Epic Games installation of Unreal Editor 5.9 for Windows, including AutomationTool, Win64 support and a compatible Windows SDK. The workbench uses Godot 4.7.2 to read the PNG. The portable ZIP includes Godot. Allow at least 8 GiB free on the project drive. Use short local paths with letters, digits, spaces, dots, hyphens or underscores for both installations.

1. Choose **Create .umap**. Save your changes and close the editor. If the layout changed since the map was generated, review it and generate a new map.
2. Choose **Run map** for game mode in Unreal Editor. Choose **Build Win64** for a self-contained test build. From the workbench root, the equivalent command is `studio.cmd export AtriumUnreal`.
3. The first cook can take several minutes. A separate temporary project gets the saved map, generated materials and the standard descriptor. The source project, other maps and local settings stay in place.
4. Mayak runs the result offscreen, checks the expected level and exit, and measures horizontal detail in a startup frame. Open `Reports/Packaged/<build>/Start.png` to judge the view yourself. An intentionally blank scene or a very dark view can fail this check. Inspect `Cook.log` and `Game.log` in the same folder for errors.
5. Open `Builds/<build>/Windows/Mayak.exe` and keep the entire Windows folder together. Fly with WASD, use the mouse to turn, E or Space to rise, Q or Ctrl to descend and Alt+F4 to close. The UE template uses a standard flying pawn. Play the Godot course to collect lights.

Use this workflow only with trusted, generated maps. It stages the built-in primitives and color materials. External assets, custom gameplay, levels with additional dependencies and modified project descriptors require a separate export in Unreal Editor. A successful startup test covers the current machine. Review your engine and asset licenses and test on target hardware before distributing a game.
