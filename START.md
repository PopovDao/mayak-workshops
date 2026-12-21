# Start with Mayak

Mayak Workshops is a local Windows tool for editable game prototypes. You can use it with a mouse and keyboard, the command line, or an optional MCP client. Start with the [illustrated offline guide](Guide.html) or the [full reference](Documentation/Interface.md).

## Try a character

Open **Mayak.exe → Characters** or `open-characters.cmd` in the extracted Windows release. Select **Ember**, choose **Attack**, pause with Space, then press Tab to compare two finishes. Drag to orbit and press B to view bones. The [setup guide](Documentation/Character-tools.md) covers the three engine examples and optional tools. To check installed files and run the included examples without an editor, run `.\verify-workshops.cmd`.

## Play a course

Extract the entire portable archive to a short, writable local folder. Keep the files together and open **Mayak.exe**. Select **Godot 3D**, choose **Sun Gate**, press **F5** and collect the lights. Use WASD to move, hold the right mouse button to look around, Space to jump, Shift to dash, R to restart and Esc to exit.

Return to the launcher and press **F6**. Move a block, then choose **Save version**. Play that copy and compare. Ctrl+Z undoes a draft edit. The original course stays available. Use [Start points](Documentation/Layouts.md) in the same view to test clearance. Play the copy to check the route.

To try the same layout using UE 5.9, select **Unreal Engine 5**, then **Create .umap**. Choose **Run map** or **Build Win64**. Read the [setup and controls](Templates/unreal/OPEN.md#build-a-windows-prototype) first.

If you downloaded the source code, follow [Build and verification](Documentation/Build.md) first. For optional engine paths, see [Local settings](Documentation/Interface.md#local-settings).

## If you are an assistant

1. Start in this folder and read the capability table in [README](README.md). Run `.\studio.cmd status` and `.\studio.cmd list`. A fresh source checkout may need `.\studio.cmd seed`. On MCP use `workshop_status` and `project_list`.
2. Check the selected project ID and target. Read its current scene, warnings and revision. The shared units are meters. Keep model, editor and operating system files separate from the portable layout.
3. Use `change_plan` or `studio.cmd plan`. Show which objects would change. To try the result use a new project ID for a version or queue a reviewable transform proposal. Include the revision. Only the person in the editor decides whether to apply an offer.
4. Use an explicit snapshot when the intent is to transfer hand edits. A copy made from the original source will omit those edits. Avoid replacing an existing project or importing unknown scripts.
5. Identify whether the result is a validated document, a Godot preview, a scene saved by a native editor, a camera frame or a running build. Report any failure plainly. Check the actual output. Ask before sharing files or project details with another service.

For a GLB, use `character_catalog` and pass the returned IDs to `character_inspect`. Read the clip and rig information before asking for a new derivative or package. For multiple layout options, use `spawn_candidates` and `change_plan_many` with the same base hash. A geometry check cannot determine whether a level is fun or completable.

## First command-line experiment

Run in PowerShell from the extracted folder.

```powershell
.\studio.cmd seed
.\studio.cmd check Atrium
$plan = .\studio.cmd plan Atrium --file Examples\widen.json | ConvertFrom-Json
$plan.diff.edited
.\studio.cmd fork Atrium WideGate --file Examples\widen.json --expected $plan.base_hash
.\studio.cmd play WideGate
```

Pick a different ID if `WideGate` exists. Each command prints JSON. Use the [tool reference](Documentation/Interface.md) for the MCP setup, engine commands and data limits.
