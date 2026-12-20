// Test-only script. The CLI injects this file into a fresh, disposable project.
using System;
using System.Linq;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Mayak.EditorTools {
    public static class NativeUnity {
        static void Need(bool ok, string why) {
            if (!ok) throw new InvalidOperationException(why);
        }

        static MayakNode Find(Scene scene, string id) {
            return scene.GetRootGameObjects().SelectMany(
                x => x.GetComponentsInChildren<MayakNode>(true)).Single(x => x.id == id);
        }

        static void Check(Transform t, Vector3 expected, float angle) {
            Need(Vector3.Distance(t.position, expected) < 0.001f, "Position changed");
            Need(Mathf.Abs(Mathf.DeltaAngle(t.eulerAngles.y, angle)) < 0.1f, "Yaw changed");
        }

        public static void Run() {
            var root = Path.GetFullPath(Path.Combine(Application.dataPath, ".."));
            var guard = Path.Combine(root, "fixture.txt");
            Need(Application.isBatchMode && File.Exists(guard)
                && File.ReadAllText(guard).Trim() == "Mayak native verification v1"
                && new DirectoryInfo(root).Name.StartsWith("Probe_"), "Disposable test project required");
            var initial = SceneManager.GetActiveScene();
            var marker = new GameObject("UnsavedGuard");
            EditorSceneManager.MarkSceneDirty(initial);
            bool refusedDirty = false;
            try { MayakWindow.Build(); }
            catch (InvalidOperationException problem) { refusedDirty = problem.Message.Contains("Save all modified"); }
            Need(refusedDirty && marker != null && initial.isLoaded, "Unsaved content was lost");
            // This scene belongs exclusively to the scratch project guarded above.
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            MayakWindow.Build();
            var active = SceneManager.GetActiveScene();
            string scenePath = active.path;
            Need(scenePath.StartsWith("Assets/Mayak/Generated/Workshop"), "Missing generated scene");
            var scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            var node = Find(scene, "ProofBlock").transform;
            Check(node, new Vector3(3, 0.5f, 4), 30);
            MayakWindow.SnapshotActive();
            File.Copy(Path.Combine(root, "MayakLive.json"),Path.Combine(root,"Baseline.json"));
            var manual = node.position + Vector3.up * .35f;
            node.position = manual;
            bool rejected=false;
            try {
                MayakWindow.ReviewWith(_ => { throw new Exception("Conflict reached confirmation"); });
            } catch(InvalidOperationException problem) {
                rejected=problem.Message.Contains("ProofBlock") && problem.Message.Contains("Position");
            }
            Need(rejected, "Stale proposal was not rejected");
            Check(node, manual, 30);
            node.position = new Vector3(3, .5f, 4);
            MayakWindow.ReviewWith(s => { Need(s.Contains("ProofBlock"), "No object ID in preview"); return 1; });
            Check(node, new Vector3(3, .5f, 4), 30);
            MayakWindow.ReviewWith(_ => 0);
            var after=new Vector3(4.25f, .75f, 5);
            Check(node, after, -42);
            Undo.PerformUndo();
            Check(node, new Vector3(3, .5f, 4), 30);
            Undo.PerformRedo();
            Check(node, after, -42);
            Need(EditorSceneManager.SaveScene(scene), "Save failed");
            scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            Check(Find(scene, "ProofBlock").transform, after, -42);
            MayakWindow.SnapshotActive();
            File.WriteAllText(Path.Combine(root,"ProbeResult.json"),
                "{\"engine\":\"unity\",\"reopened\":true,\"conflict\":true,\"unsaved_guard\":true,\"undo\":true,\"redo\":true,\"version\":\""
                + Application.unityVersion + "\",\"scene\":\""+scenePath+"\"}",new UTF8Encoding(false));
            Debug.Log("MAYAK_NATIVE_OK " + Application.unityVersion);
        }
    }
}
