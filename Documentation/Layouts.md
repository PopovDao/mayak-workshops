# Start points and layout variants

## Try a start point

Open **Projects → Godot 3D → Sun Gate**, press **F6** and select **Start points**. The grid tests the draft in the current view. Pan or zoom and choose **Recheck view** to test another area. Hover over a point to see the position and support details.

![The Sun Gate plan with candidate positions](Start-points.png)

| Symbol | Meaning | Next step |
| --- | --- | --- |
| Filled dot | Supported and clear under the template's player bounds | Click to place the start in the draft. Ctrl+Z undoes it. |
| Cross | The template bounds intersect an obstacle | Check nearby objects and the player's size. |
| Ring | No support detected at that height | Look for a floor, change the view or inspect the elevation. |

Choose **Back to layout**, save a version and try it with F5. Check the first jump, the camera and the route. A clear point only answers a local geometry question. It cannot establish that the goal is reachable. Native collision shapes, moving objects and custom gameplay need their own playtest. The 2D view uses a side projection. A 3D view tests the X/Z plane at the current start height.

## Compare revisions

Run from the root in PowerShell. The sample files contain 16 independent gate variations and 48 player positions. Every candidate starts from the same saved Atrium layout. The commands return reports without saving an edit.

```powershell
.\studio.cmd seed
$batch = .\variants.cmd Atrium Variants\Gates.json --summary | ConvertFrom-Json
$batch.variants | Select-Object -First 2
.\variants.cmd Atrium Variants\Spawn.json --expected $batch.base_hash --summary
```

A batch is a JSON array. Each element is an array of [layout operations](Interface.md#working-with-projects). Supply at most 256 candidates and 8,192 operations total. Omit `--summary` for detailed differences. Review `ok`, warnings and revision hashes. Use the selected operation list with `studio.cmd plan` and `studio.cmd fork` to create a separate playable project. Pass the reviewed hash with `--expected`. A stale revision stops the operation.

## With an assistant

Use `spawn_candidates` to read a saved project and `change_plan_many` to compare alternatives. A custom view is `[minX, maxX, minY, maxY]` for 2D or `[minX, maxX, minZ, maxZ]` for 3D, in meters. Request detailed results for up to 16 alternatives at once. Unsaved edits in the desktop are visible to its grid only.

> Read Atrium and show me three supported starts near the entrance. Compare the same gate from each position. Explain your pick and leave the project unchanged.

The [benchmark report](Benchmarks.md) covers request time and in-memory work separately. The [local MCP guide](Interface.md#optional-mcp-setup) explains setup and permissions.
