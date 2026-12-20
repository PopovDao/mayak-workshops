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
