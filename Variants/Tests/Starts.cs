// Injected only into a newly generated scratch project.
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Mayak.EditorTools
{
    public static class StartProof
    {
        [Serializable] public class Input { public Vector3[] starts; }
        [Serializable] public class Receipt
        {
            public string engine;
            public int tested, supported;
            public float radius, height, farthest;
            public bool rejectedVoid, rejectedWall;
        }
        static bool Probe(Vector3 foot, Receipt r, out float distance)
        {
            distance=0;
            var u=Vector3.up;
            if (Physics.CheckCapsule(foot+u*r.radius,foot+u*(r.height-r.radius),r.radius,~0,QueryTriggerInteraction.Ignore)) return false;
            RaycastHit hit;
            if (!Physics.Raycast(foot+u*.01f,Vector3.down,out hit,.17f,~0,QueryTriggerInteraction.Ignore)) return false;
            distance=hit.distance-.01f;
            return hit.normal.y>.7f;
        }

        public static void Run()
        {
            var root=Path.GetFullPath(Path.Combine(Application.dataPath,".."));
            if (!Application.isBatchMode || !new DirectoryInfo(root).Name.StartsWith("Probe_") ||
                File.ReadAllText(Path.Combine(root,"MayakGrid.marker")).Trim()!="Mayak start positions v1")
                throw new InvalidOperationException("Scratch project required");
            var points=JsonUtility.FromJson<Input>(File.ReadAllText(Path.Combine(root,"StartSamples.json")));
            MayakWindow.Build();
            var scene=EditorSceneManager.OpenScene(File.ReadAllText(Path.Combine(root,"MayakScene.txt")).Trim());
            var actor=scene.GetRootGameObjects().SelectMany(o=>o.GetComponentsInChildren<CharacterController>(true)).Single();
            var data=new Receipt{engine=Application.unityVersion,radius=actor.radius,height=actor.height};
            actor.enabled=false;
            Physics.SyncTransforms();
            foreach(var p in points.starts)
            {
                data.tested++;
                if(Probe(p,data,out float floor))
                {
                    data.supported++;
                    data.farthest=Mathf.Max(floor,data.farthest);
                }
                else Debug.LogWarning("Start failed at "+p);
            }
            data.rejectedVoid=!Probe(new Vector3(125,0.02f,125),data,out _);
            data.rejectedWall=!Probe(new Vector3(-9,0.02f,3),data,out _);
            File.WriteAllText(Path.Combine(root,"CharacterReceipt.json"),JsonUtility.ToJson(data,true));
            if (data.tested!=data.supported || data.tested==0 || !data.rejectedVoid || !data.rejectedWall)
                throw new Exception("Position check failed");
        }
    }
}
