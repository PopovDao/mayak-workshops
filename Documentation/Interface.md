# Commands, scene data and AI clients

[Start here](../START.md) · [Gate example](../Examples/widen.json) · [Build and verification](Build.md)

Commands below use PowerShell in the workshop root. The portable app includes the interpreter used by `studio.cmd`. The optional MCP server uses a separate, standard Python environment. A command prints a JSON result on standard output. An error returns a nonzero exit code and a JSON error when available. Run `.\studio.cmd COMMAND --help` for exact arguments.

## Local settings

For a portable installation, keep Runtime next to Mayak.exe. Mayak also looks in standard Unity and Epic installation directories and checks local Epic installation records. Choose an exact Editor binary if several installations are available. Set an environment variable for the current process or put paths in `mayak.local.json` at the root. Relative paths in this file resolve from the workshop. Environment variables take precedence.

```json
{
  "MAYAK_GODOT": "Runtime/Godot/Godot_v4.7.2-stable_win64_console.exe",
  "MAYAK_TEMPLATES": "Runtime/Templates",
  "MAYAK_UNITY": "C:/Program Files/Unity/Hub/Editor/6000.3.31f1/Editor/Unity.exe",
  "MAYAK_UNREAL": "C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe",
  "MAYAK_BLENDER": "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe",
  "MAYAK_TWINMOTION": "C:/Program Files/Epic Games/Twinmotion2027.1/Twinmotion/Binaries/Win64/TwinmotionCookedEditor-Win64-Shipping.exe"
}
```

Remove entries for tools you do not have. Use the Godot Standard console executable on Windows. `MAYAK_TEMPLATES` is a **directory** containing `windows_release_x86_64.exe`. Choose matching editor and template versions. Only use trusted installations. Refresh the Projects page after editing the file. The dashboard reuses a successful Godot version check while the executable paths, sizes and timestamps stay unchanged. Run the status command to force a fresh version check.

The desktop status **Editor found** means a binary was located. A completed Unity or Unreal round trip produces **Scene test passed** for that editor and implementation. Changing the adapter, adapter test, or editor executable invalidates that evidence. The version under a Godot card comes from its version command. Checks and logs remain local.

## Working with projects

| Command after `studio.cmd` | Effect |
| --- | --- |
| `status`, `list`, `library` | Inspect editor availability, managed projects and catalogued assets. |
| `seed` | Add any missing examples. Keep existing IDs. |
| `create godot3d Course --template measure` | Make a ruler scene. Targets are godot2d, godot3d, unity and unreal. Templates are blank, measure and sample. |
| `inspect Course`, `check Course` | Read a layout and hash, or verify placement, descriptor and asset checks. |
| `scan "C:\Games\Example"` | Inventory an existing project. This local command does not import or execute the game. |
| `plan Atrium --file Examples\widen.json` | Validate an edit and show its diff and warnings. |
| `fork Atrium Wide --file Examples\widen.json` | Create an independent project. Use `--expected` with the source hash for reviewed changes. |
| `new-from godot3d Fresh layout.json` | Create a managed project from a portable scene file. |
| `play Atrium`, `capture Atrium --clean` | Run the Godot template or capture a Godot frame. Unity and Unreal use a separate Godot preview for these two commands. |
| `test Atrium` | Replay example inputs and inspect `all_targets`, marker counts, jump, dash and reset. An empty course returns null for `all_targets`. Try your own input on custom routes. |
| `editor Course`, `folder Course` | Open a trusted project in its editor or reveal its folder. |
| `build Course` | Export and start a Godot Windows player, generate a Unity scene, or generate an Unreal map according to the target. |
| `export AtriumUnity` | Build a Windows player from the latest generated Unity scene and run a 60-frame headless test. Godot also accepts export. |
| `native-frame AtriumUnity` | Capture the camera of the last generated scene in the target editor. Create and save the scene first. |
| `native-check unity`, `native-check unreal` | Exercise an actual editor with a new disposable project. No existing project is used. |
| `play-map AtriumUnreal` | Start the saved level using Unreal Editor in game mode. Use Alt+F4 to close. |
| `test-map AtriumUnreal` | Check map startup headlessly. This does not render a frame. |
| `export AtriumUnreal` | [Package the last saved standard map](../Templates/unreal/OPEN.md) into a new Windows Development player. Check startup and a rendered frame. The editor, SDK and a working GPU are required. |
| `live Course` | Read the latest explicit editor snapshot and compare it with the source. |
| `blender Atrium` | Export a static layout to Blender and GLB, with mesh counts and a verification report. |
| `twinmotion Atrium` | Prepare a verified static GLB and report the optional editor path. No import occurs. |
| `tm-status` | Check the running Twinmotion server and whether a starter scene is open. |
| `tm-import PATH --starter` | Bring a generated Layout.glb into the active Twinmotion starter, frame it and save a screenshot. |
| `tm-frame PATH` | Capture the current view for an already imported GLB. |

See [Twinmotion review](Twinmotion.md) before using a live import. The built-in Twinmotion MCP server and the Mayak stdio server are separate. Set the environment variable `MAYAK_TM_PORT` only if your Twinmotion settings use a different local port.

Batch commands require that the selected project be closed in its editor. They run local code from the project. Use them only on trusted workshop folders. A build is written to a new subdirectory under Builds. Open [Unity instructions](../Templates/unity/OPEN.md) or [Unreal instructions](../Templates/unreal/OPEN.md) for each editor's controls.

### Try a revision without overwriting anything

```powershell
.\studio.cmd seed
$source = .\studio.cmd inspect Atrium | ConvertFrom-Json
$review = .\studio.cmd plan Atrium --file Examples\widen.json | ConvertFrom-Json
$review.diff.edited
.\studio.cmd fork Atrium WideGate --file Examples\widen.json --expected $review.base_hash
.\studio.cmd test WideGate
.\studio.cmd fork WideGate NightGate --file Examples\twilight.json
.\studio.cmd fork Ink ShortHop --file Examples\steps.json
```

A project ID starts with an ASCII letter. Use up to 55 letters, digits, underscores or hyphens. Titles may contain Unicode. Existing IDs and reserved Windows device names are rejected. Choose a fresh ID for every version.

### Review inside a native editor

Open the target scene, inspect the diff and explicitly queue it.

```powershell
$plan = .\studio.cmd plan Atrium --file Examples\widen.json | ConvertFrom-Json
$plan.diff
.\studio.cmd offer Atrium --file Examples\widen.json --expected $plan.base_hash
```

Review the proposal in the **Mayak** dock in Godot or use **Mayak → 3 Review proposal** in Unity or Unreal. Only position, size and yaw changes on existing named objects are available for live review. Change a Unity or Unreal spawn capsule's size in a new variant. One pending offer is allowed per project. If a target has changed by hand, inspect it before deciding to decline, undo your edit, or make a new version from a snapshot. Save the scene after applying. An undo in the editor does not rewrite the original layout or resubmit the proposal.

Take a snapshot from the editor. Check the snapshot time and any unsupported edits. Then create a new project from it.

```powershell
.\studio.cmd live Atrium
.\studio.cmd fork Atrium IntoUnity --target unity --live
.\studio.cmd build IntoUnity
.\studio.cmd native-frame IntoUnity
```

A source hash protects the layout document. The editor also checks its actual transforms before an edit. A snapshot captures a point in time. Newer manual changes require a fresh snapshot. Keep backups or version control for work you care about.

## Coordinate contract

The portable 3D layout is in meters with +X right, +Y up and +Z forward. Yaw is in degrees. Position is the object center except for the spawn, which starts at the feet. Dimensions are full extents. The editor adapter converts primitive scaling and the Unreal Player Start capsule offset. Keep parents unscaled, objects upright and IDs intact.

| Target | Position from (x, y, z) | Full size from (w, h, d) | Rotation |
| --- | --- | --- | --- |
| Godot 2D | (64x, −64y) pixels | (64w, 64h) pixels | yaw |
| Godot 3D | (x, y, −z) | (w, h, d) | −yaw |
| Unity | (x, y, z) | (w, h, d) | yaw |
| Unreal | (100z, 100x, 100y) cm | (100d, 100w, 100h) cm | yaw |

Portable scenes use version 1, one spawn and at most 500 items. Types include box, pillar, lamp, mark, spawn, mesh and sprite. Object IDs are unique, begin with a letter and use up to 48 ASCII letters, digits and underscores. A batch contains 1–256 edits. The examples cover `set`, `scene`, `add` and `clone`. To remove a part in a new version, use `{"op":"remove","id":"LanternOne"}`. Movement includes speed, jump, gravity and dash. Themes are dawn, dusk and night. The amount of visual detail depends on the target.

A 2D side view stays 2D. A 3D transfer recreates supported layout data with the destination template. Hand-authored code, physics setups, custom shaders, rigging and arbitrary scene graphs stay in their original projects. PNG sprites and GLB models are available for Godot. For a 3D model transfer, explicitly use `--geometry` to represent unsupported models by layout proxies. Keep original art for a separate import.

## Assets

```powershell
.\studio.cmd add-asset "C:\Art\Lantern.glb" --credit "Original mesh. Permission recorded."
.\studio.cmd attach Atrium WithLight --path "C:\Art\Lantern.glb" --position 1 1 3 --size 1 2 1
.\studio.cmd attach Ink WithSign --path "C:\Art\Sign.png" --position 2 2 0 --size 1 1 1
```

Replace those example paths and credits. Use trusted, self-contained GLB 2.0 geometry or a PNG. The file limit is 128 MiB. PNG dimensions are limited to 8192 pixels per side and 32 million pixels in total. Keep a separate record of your rights. For Blender, begin with a 3D layout without imported models. The exporter writes editable .blend and static .glb files. It does not export gameplay code.

## Characters and start points

With a release, open `Characters/Guide.html` to compare the Warden at a paused frame. Use the [character setup](Character-tools.md) for optional integrations and [layout guide](Layouts.md) for clearance checks. A short local check is available in PowerShell.

```powershell
.\verify-workshops.cmd --json
.\characters.cmd catalog
.\characters.cmd inspect Characters\Library\Warden-Motion.glb
.\studio.cmd seed
.\variants.cmd Atrium Variants\Gates.json --summary
```

## Optional MCP setup

Use a disposable workspace for the verification scripts. They create test results. Install a separate Python 3.12 environment and the pinned MCP SDK in the root. Network access is needed to install dependencies. The desktop application works without this step.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
.\.venv\Scripts\python.exe -B Verification\bridge_test.py
.\studio.cmd seed
.\.venv\Scripts\python.exe -B Characters\Tests\bridge_check.py
```

In **AI access**, copy the generated MCP settings after creating the environment. Paste them into a client that accepts an `mcpServers` object, or use its equivalent stdio setup. A generic example follows. Replace the sample installation folder in both paths.

```json
{
  "mcpServers": {
    "mayak": {
      "command": "C:/Games/Mayak/.venv/Scripts/python.exe",
      "args": ["-B", "-X", "utf8", "C:/Games/Mayak/Characters/server.py"]
    }
  }
}
```

The combined server exposes 21 tools. The original `studio/bridge.py` remains available for clients that need only the 13 project tools. Alternatively, use `mcp.cmd` from a client able to launch a Windows batch script. It waits on standard input. `codex-workshops.cmd` starts an existing Codex CLI with session-specific flags. The helper does not edit your global configuration. No AI account or API key is included.

| Tool | What it can do |
| --- | --- |
| workshop_status | Report available programs and the latest relevant verification. |
| project_list, project_read, project_check | Inspect managed projects, layouts, hashes and warnings. |
| inspect_game | Inventory a folder under Projects without executing project code. |
| asset_catalog | Return catalogued filenames, identifiers and credits. |
| project_create | Create a project with an unused ID. |
| change_plan | Preview validated operations and compare revisions. |
| project_fork, project_attach | Make a new version or add one catalogued asset in a new version. |
| editor_snapshot, editor_offer | Read the latest snapshot or queue a transform edit for a person. |
| layout_frame | Render an isolated layout with the included Godot template. External assets are excluded. |
| character_catalog, character_inspect | List GLBs, then check geometry, joints, weights and clips by catalog ID. |
| character_validate | Run the optional local Khronos validator on one catalog entry. |
| character_derive, character_palette | Write a new derivative with a selected bone profile or clips, or generate an alternate Warden finish. |
| character_package | Create a new import package. Unity FBX export invokes Blender. |
| spawn_candidates | Check candidate starts on a saved layout at a given revision. |
| change_plan_many | Compare independent edits against the same revision, with no project changes. |

A useful first prompt is “Read Atrium. Tell me the width of the gate and propose a wider entrance without moving the spawn. Show the diff before writing any files.” Decide separately whether you want a new project or a pending proposal.

The Mayak MCP server uses standard input and output. Mayak opens no HTTP listener. It does not expose a shell, arbitrary installation, a project deletion tool or an editor approval tool. The client can still send paths, project data and results to its own provider. Inspect your client's permissions and avoid sensitive project folders.

## Storage and troubleshooting

- **Characters/Inbox** is for trusted GLBs. Keep your **Characters/Results** and **Characters/Captures** when upgrading. **characters.local.json** holds optional settings and **Cache/Settings** can hold backups.
- **Projects** contains your work. **Assets** holds imports and credits. Keep both when upgrading. Make a backup first and never merge generated code into a project automatically.
- **Builds** contains separate exports. **Reports** holds local logs, frames and verification receipts. **Cache** contains disposable previews and test projects. Close editors before moving or cleaning any of these folders.
- For a missing editor, check the path, exact version, installation completion and license. The first native run can compile shaders or resolve packages for several minutes.
- If the project is new, create its native scene or map first. If the editor is already running on that project, use its menu or close it before batch work.
- On an older template, create a new version before trying a newer feature. Old generated files stay intact. Reapply custom code by hand.
- If an open project shows no snapshot, use the Mayak panel to capture one. For unsupported transforms, reset scale or tilt, check object IDs and save a fresh snapshot.
- Keep unredacted receipts, application data, local settings and crash logs off public issue trackers.
