# Open this workshop in Unity

Use Unity 6.3 LTS with an active license. The project targets the built-in render pipeline. Open the folder that contains Assets, Packages and ProjectSettings. Wait for package resolution and C# compilation. This project does not need an AI connection.

1. Save any work you have open. Choose **Mayak → 1 Build new scene**. This creates a uniquely named scene under `Assets/Mayak/Generated`. A modified open scene blocks this action. If the workshop has already created a scene, double-click its .unity file to work on it.
2. Press **Play**. Move with WASD or the arrow keys, jump with Space, dash with Shift and reset with R. Collect the lights. Press Play again to leave Play mode. Esc closes a standalone Windows player.
3. Move an object under **Layout**. Keep its MayakNode ID, original parent and upright orientation. Save the scene. Choose **Mayak → 2 Snapshot active scene**. This writes `MayakLive.json` beside this file. In Mayak Workshops make a new version from the snapshot.
4. To try a proposed transform, use **Mayak → 3 Review proposal**. Read the object IDs and values. Apply groups the change into one undo step. Later leaves it pending. Decline archives it. If a target changed by hand, resolve the difference before generating another proposal.
5. To export the active saved scene, choose **Mayak → 4 Export active scene for Windows** and select a parent directory. Use an Editor installation with Windows Build Support. Keep the entire output folder together.

For headless commands, **close this project in Unity first**. From the workshop root, replace `AtriumUnity` below with this project's ID.

```powershell
.\studio.cmd build AtriumUnity
.\studio.cmd native-frame AtriumUnity
.\studio.cmd export AtriumUnity
.\studio.cmd live AtriumUnity
.\studio.cmd fork AtriumUnity ReturnTrip --live --target godot3d
```

The last two commands require a snapshot. The frame and export commands use the last generated scene tracked by `MayakScene.txt`. Save your changes to that scene or use the editor menu to export another one. The CLI exporter builds a scene if it has never been generated. It checks a 60-frame run of the template controller. A custom controller may need a different test.

**Scope.** The guide, its movement, rendering and materials are implemented in Unity. The portable layout contains dimensions, locations, yaw and a few gameplay parameters. Other components, assets and scripts stay in this project. The Godot preview is separate.
