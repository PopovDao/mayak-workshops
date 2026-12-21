# Character tools

Start with **Mayak.exe → Characters** or run `open-characters.cmd` from a portable release. Open the [illustrated guide](../Characters/Guide.html) for the two costume captures and the controls. No editor, account or network connection is needed to inspect the included character.

## Try the sample

The Warden comes with 52 joints, nine materials and 12 clips. The base mesh has no animation. Ember is a second finish of the animated character. **New look** creates a fresh result. You can also choose Frost.

```powershell
.\characters.cmd catalog
.\characters.cmd inspect Characters\Library\Warden-Motion.glb
.\characters.cmd look frost
.\characters.cmd export Characters\Library\Warden.glb --target godot --clips Walk Cast
.\characters.cmd package Characters\Library\Warden-Motion.glb --engine unreal
.\verify-workshops.cmd
```

Run examples from the extracted folder. Results are local under `Characters/Results`. Keep your own source files. The camera button writes to `Characters/Captures`. For catalog access, put a trusted, self-contained GLB in `Characters/Inbox` and refresh. The desktop also supports drag and drop.

The reader accepts binary glTF 2.0 with embedded data. The file limit is 512 MiB and the JSON chunk limit is 24 MiB. Use a smaller mesh for quick iteration. Convert external images or compressed geometry to a conventional embedded, uncompressed GLB in your editor if inspection fails. A file check has limited scope. Inspect deformation, scale, shader appearance and foot contact yourself.

## Engine imports

The three [ready-to-import examples](../Characters/Example/IMPORT.txt) are independent of your editor setup. Copy one primary file per engine into a clean test project. Keep the supplied examples intact.

| Target | Primary asset under `Characters/Example` | Tested result |
| --- | --- | --- |
| Godot 4.7.2 Standard | `Godot/Character-godot.glb` | 52 joints, nine materials and 12 sampled clips. Open an inherited scene and check AnimationPlayer. |
| Unity 6000.3.31f1 | `Unity/Mayak_Unity.fbx` | Humanoid Avatar valid, 52 joints mapped and 12 takes. Select Humanoid and Create From This Model, then Apply. |
| Unreal Engine 5.9.0 | `Unreal/Character-ue5.glb` | Interchange imported 12 animations on the same skeleton. The Walk test measured movement in the left foot and right hand. |

Creating another Unity FBX needs Blender. Choose `--engine godot` or `--engine unreal` for GLB delivery without Blender. With Blender configured, `--engine all` produces all three packages. The package contains a JSON report and import notes.

Renaming joints preserves the rest pose and geometry. It cannot correct different body proportions. Adding the included clips requires a compatible 52-joint skeleton. For different rigs, retarget in your target editor. Layout imports and character packages are separate workflows. A character export does not replace the player controller.

## Optional setup

`configure-characters.cmd` records paths in `characters.local.json`. It does not download software or launch the tools. Use absolute local paths to installations you trust and substitute your paths for the examples. For your **first** setup omit `--update`. For later changes add `--update` to back up the previous settings under `Cache/Settings`. Reopen Characters after a change. Do not share either settings location.

### Blender and MPFB

For FBX alone, allow Blender discovery, set `MAYAK_BLENDER` or pass just `--blender`. To also regenerate the editable character, use Blender 5.2 with [MPFB 2.0.18](https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip) and the [CC0 edition of Suits 02](https://files.makehumancommunity.org/asset_packs/suits02/suits02_cc0.zip). Keep the ZIPs intact. [Setup](../Characters/configure.py) checks their exact SHA-256 values. Choose a new profile folder outside Mayak. This isolates the extension and clothes from your normal Blender profile.

```powershell
.\configure-characters.cmd --blender "C:\Tools\Blender\blender.exe" --profile "C:\Kits\Mayak-MPFB" --mpfb-zip "C:\Kits\add-on-mpfb-v2.0.18.zip" --suits-zip "C:\Kits\suits02_cc0.zip"
.\characters.cmd create --palette frost
.\characters.cmd package Characters\Library\Warden-Motion.glb --engine all
```

### Khronos validation

Install [glTF Validator](https://github.com/KhronosGroup/glTF-Validator) for Node.js separately. Select its package directory containing `package.json` and `index.js`. This example extends the preceding configuration.

```powershell
.\configure-characters.cmd --update --node "C:\Program Files\nodejs\node.exe" --validator "C:\Kits\node_modules\gltf-validator"
.\characters.cmd validate Characters\Library\Warden-Motion.glb
```

### Humanoit Companion

The [Humanoit editor](https://humanoit.dev) and [Companion](https://github.com/azakhary/humanoit/blob/main/docs/companion.md) are separate software. You can export a GLB manually into Inbox. To connect Companion, first install and verify it following the upstream instructions. Use `--node` and `--companion` with the path to your installed `Companion\<release>` folder. The final directory name must be its actual 16-character lowercase hexadecimal release ID. Setup records the two installed script hashes. This checks for later changes, so verify the source before setup and repeat setup after a trusted upgrade.

Run `humanoit.cmd` only when you intend to start Companion and open the web editor. Inspect the pairing request in the browser. The separate `humanoit-mcp.cmd` bridge needs its own client configuration and authorization. It is outside Mayak's 21 tools. Close the connection when finished. No paired browser, third-party character packs or account credentials are supplied.

## Checks and limits

Use `.\verify-workshops.cmd --json` to inspect installed file hashes and compare the sample results with Python. A source checkout without a manifest runs functional checks only. The full [engine probes](https://github.com/PopovDao/mayak-workshops/tree/v1.3.0/Characters/Tests/Engines) need disposable projects and separate editors. Review [asset credits](../Characters/Notices/Materials.md) before distribution. See the [performance results](Benchmarks.md) and [MCP setup](Interface.md#optional-mcp-setup).
