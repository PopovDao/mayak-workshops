# Review a layout in Twinmotion

Use this path to compare light, scale, silhouettes and sightlines. The game project remains the source for movement, damage, collisions, animation and gameplay. The Windows archive does not bundle Blender, Twinmotion or their content libraries.

![The gate under late afternoon light in Twinmotion](Twinmotion.png)

## Choose a path

- **Manual** works without MCP. Build a GLB in Mayak and import it yourself.
- **Live** adds a verified Mayak GLB to a starter scene and returns a viewport image. This path was exercised with Twinmotion 2027.1 and its experimental local MCP server.
- **Datasmith** moves a separate visual study into an Unreal project. This is an editor workflow outside Mayak's shared scene data.

## Prepare a layout

1. Open a 3D example, such as **Godot 3D → Sun Gate**. This exporter expects the built-in primitives without external models. In Mayak choose **Blender & GLB**.
2. Mayak runs Blender in background mode. The new folder under `Builds` contains an editable `Layout.blend`, a static `Layout.glb`, mesh checks and a report. The player marker stays in Blender. In the standard example this leaves 72 meshes.
3. Select **Twinmotion** if it is installed. Set `MAYAK_TWINMOTION` to the trusted editor executable if discovery misses it. [Local settings](Interface.md#local-settings)

### Manual import

Use **Copy GLB path** or **Copy path and open Twinmotion**. In Twinmotion choose **Import → Geometry**, paste the GLB path, keep the hierarchy, use the source file units and the automatic up axis. Hide the starter ground and base if they cover the layout. Select the imported root and frame it with F.

### Live import

Open a new starter scene yourself. In Twinmotion check **Edit → Preferences → Settings → MCP Server**. Follow [Epic's connection guide](https://dev.epicgames.com/documentation/twinmotion/twinmotion-mcp?lang=en-US). Mayak never starts or enables the service. The live controls speak JSON over the loopback address `127.0.0.1` on port 8100. If you already use another port, set the environment variable `MAYAK_TM_PORT` before launching Mayak. The optional Python MCP server for AI clients is independent.

Click **Import into starter**. This explicit action adds geometry, hides the default base and ground when present, moves the camera and writes a frame in Mayak's Reports folder. Save the project inside Twinmotion if you want to keep it. Mayak does not create a new editor document, save over a project or remove objects. Starter detection looks for default object names and zero imports. Localized names or edited scenes may require manual import.

Change the time of day or move the camera in Twinmotion. Choose **Capture existing** for a read-only viewport capture while the same layout is open. It requires a single matching import and the original hierarchy. Renaming or removing objects can invalidate this check. A frame verifies the view only.

## Repeat from PowerShell

Run from the Mayak folder. `tm-status` contacts only the local editor. The import command changes the current starter scene. Run it once. To capture again, repeat only the last command.

```powershell
.\studio.cmd seed
$layout = .\studio.cmd twinmotion Atrium | ConvertFrom-Json
$layout.glb
.\studio.cmd tm-status
.\studio.cmd tm-import $layout.glb --starter
.\studio.cmd tm-frame $layout.glb
```

If a connection times out during an import, inspect the scene before retrying. If the file changed after verification, export a new GLB. The SHA-256 check identifies a changed file and is not an authenticity guarantee. Use trusted files and a trusted local editor.

## Transfer into Unreal with Datasmith

1. Save a copy in Twinmotion. In Unreal, prepare a separate content-only project and enable **Datasmith Importer**. Use a compatible editor version. Back up existing work.
2. In Twinmotion export to Datasmith in **Standard** mode. Choose the project folder containing the project's `Content` directory. Keep the `.udatasmith` file, its companion assets and the generated content together.
3. In Unreal import that file using Datasmith into a new level and a fresh content folder. Save, reopen and check the gate's dimensions, mesh names, orientation, materials, shadows and collision. Rebuild gameplay lights, cameras and navigation where needed.

In the Windows verification with Twinmotion 2027.1 and Unreal 5.9, all 72 workshop meshes reopened by name alongside one landscape mesh. The test export also brought in about 1.6 GiB of supporting content. The result depends on export settings, starting environment and chosen assets. This route can be expensive for a small prototype. For a fast playable test, build a native map directly from the workshop.

Review [Twinmotion import options](https://dev.epicgames.com/documentation/en-us/twinmotion/import-process-in-twinmotion), the [Datasmith workflow](https://dev.epicgames.com/documentation/twinmotion/twinmotion-to-unreal-engine-workflow) and [translation limits](https://dev.epicgames.com/documentation/en-us/twinmotion/overview-of-the-twinmotion-to-unreal-engine-workflow) before planning a production transfer. Check the distribution rights for every external asset used in a game.
