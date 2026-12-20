# Build and verify Mayak

The supported development target is Windows x64. Run examples in PowerShell at the repository root. Use a short writable path. The portable [release](../../../releases/latest) already contains the components required for Godot projects.

## Run the source

1. Install Python 3.12 x64 and make `python.exe` available on PATH. Use a regular installation for development. The isolated Python inside a packaged release is dedicated to the desktop tools.
2. Extract the [Godot 4.7.2 Standard Windows x64 release and matching export templates](https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable). Keep both the console and GUI editor files. A TPZ is a ZIP. Extract the `templates` folder containing `windows_release_x86_64.exe`. Choose the Standard edition for both.
3. Adjust the two local paths in this example or create [mayak.local.json](Interface.md#local-settings). Run the import command once to build the editor's asset cache.

```powershell
$env:MAYAK_GODOT = 'C:\Tools\Godot\Godot_v4.7.2-stable_win64_console.exe'
$env:MAYAK_TEMPLATES = 'C:\Tools\Godot\templates'
.\studio.cmd status
.\studio.cmd seed
& $env:MAYAK_GODOT --headless --editor --path Hub --quit-after 60 --max-fps 60
& $env:MAYAK_GODOT --path Hub
```

Optional editors are discovered at runtime. You can use Godot with no Unity or Unreal installation. Refer to [Unity](../Templates/unity/OPEN.md), [Unreal](../Templates/unreal/OPEN.md) and [Twinmotion](Twinmotion.md) for extra workflows.

## Verification

Use a disposable checkout. Generated projects, reports and local settings are ignored by Git. Keep the starter IDs for the example tests. The desktop test creates another temporary workspace and requires an interactive Windows desktop with graphics support.

```powershell
.\studio.cmd seed
python.exe -B Verification\validate_data.py
python.exe -B Verification\unreal_contract.py
python.exe -B Verification\unreal_package_test.py
python.exe -B Verification\twinmotion_test.py
python.exe -B Verification\desktop_test.py
.\studio.cmd test Ink
.\studio.cmd test Atrium
.\studio.cmd build Ink
.\studio.cmd build Atrium
```

| Evidence | What it covers |
| --- | --- |
| Data tests | Template validation, coordinate inversion, operations, rejected inputs and immutable versions |
| Unreal contract double | Decision and transform logic without an editor |
| Unreal staging checks | File selection, startup and input settings, changes to source files, missing evidence and empty-frame rejection |
| Twinmotion tests | Import rules, camera bounds and response handling using local fixtures |
| Desktop test | Real controls, dragging, undo, revision creation, transfer and dialogs. The Twinmotion dialog uses a fixture. |
| Movement and export commands | Input replay in Godot and fresh Windows exports with a startup check |
| [Optional MCP test](Interface.md#optional-mcp-setup) | A real local stdio client, the 13 workshop tools and rejected operations |

### With licensed editors installed

Close open instances of each test project. The first run may take several minutes to resolve packages, import content or compile shaders. The tests produce local editor data and reports. Check those reports if a command exits with an error.

```powershell
.\studio.cmd native-check unity
.\studio.cmd native-check unreal
.\studio.cmd build AtriumUnity
.\studio.cmd native-frame AtriumUnity
.\studio.cmd export AtriumUnity
.\studio.cmd build AtriumUnreal
.\studio.cmd native-frame AtriumUnreal
.\studio.cmd test-map AtriumUnreal
# Optional Windows package with UE 5.9, Windows SDK and a working GPU
.\studio.cmd export AtriumUnreal
```

A native check uses a new asymmetric scene. It exercises transforms, a conflicting edit, editor decisions, save and reload. It verifies that the source layout is unchanged. Unity also exercises undo and redo. A check is tied to the editor and adapter files on that machine. The status indicator is invalidated by relevant changes. A headless map startup cannot assess lighting, controls or play quality. Review the separate native frames and run **Play** or **Run Unreal map** as well.

When editing the help pages, regenerate the companion HTML with `python.exe Packaging\render_help.py`. The helper requires `Markdown==3.3.6` in your development environment. Prebuilt HTML ships in the ZIP.

## Build the portable ZIP

Use a full source checkout. `Packaging/source-files.txt` is the sorted allowlist for the distribution. Add new distributable files there explicitly. The builder checks all runtime downloads against SHA-256 values pinned in [build_windows.py](../Packaging/build_windows.py). The upstream export templates download is large. Allow several GiB for downloads and staging.

```powershell
python.exe -B Packaging\build_windows.py --cache "$env:LOCALAPPDATA\MayakBuildCache" --out dist --fetch
Get-FileHash dist\Mayak-Workshops-1.2.0-windows-x64.zip -Algorithm SHA256
Get-Content dist\SHA256SUMS.txt
```

For offline builds, place `godot-windows.zip`, `python-embed.zip` and `export-templates.tpz` in the cache with the exact expected hashes. Omit `--fetch`. You may replace the TPZ with `--template PATH` pointing to the matching extracted release template. Select a fresh output directory for every build.

The builder exports the Godot front end in a clean directory, copies pinned runtimes and source files, writes `CONTENTS.sha256`, validates the ZIP and generates an external checksum. Use [the release verification script](../Verification/check_archive.py) with the ZIP and the published checksum file before launching a downloaded copy.

```powershell
python.exe -B Verification\check_archive.py dist\Mayak-Workshops-1.2.0-windows-x64.zip dist\SHA256SUMS.txt
```

Extract to an empty folder and launch `Mayak.exe`. Test on a path with spaces and outside your source tree. Verify the two example games there. Check privacy before publishing a new release. [Contributing](../CONTRIBUTING.md)
