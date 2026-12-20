using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Collections.Generic;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Mayak.EditorTools {
    public static class MayakWindow {
        const string Source="Assets/Mayak/scene.json";
        const string Folder="Assets/Mayak/Generated";
        static string Full(string relative) => Path.GetFullPath(Path.Combine(Application.dataPath,"..",relative));
        static Vector3 Vector(float[] p) => new Vector3(p[0],p[1],p[2]);
        static string Hash() {
            using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(File.ReadAllBytes(Full(Source)))).Replace("-","").ToLowerInvariant();
        }
        static Material Palette(Shader shader,string name,bool glow,Dictionary<string,Material> materials) {
            var token = (glow?"Glow_":"Stone_")+name;
            if(materials.TryGetValue(token,out var old)) return old;
            if(!ColorUtility.TryParseHtmlString("#"+name,out var color)) throw new FormatException(name);
            var mat = new Material(shader) { name=token, color=color };
            if(glow && mat.HasProperty("_EmissionColor")) {
                mat.EnableKeyword("_EMISSION");
                mat.SetColor("_EmissionColor",color*1.6f);
            }
            AssetDatabase.CreateAsset(mat,AssetDatabase.GenerateUniqueAssetPath(Folder+"/"+token+".mat"));
            materials[token]=mat;
            return mat;
        }
        static GameObject Make(PrimitiveType kind,string name,Material mat,bool solid) {
            GameObject ob=GameObject.CreatePrimitive(kind);
            ob.name=name;
            ob.GetComponent<Renderer>().sharedMaterial=mat;
            if (!solid) UnityEngine.Object.DestroyImmediate(ob.GetComponent<Collider>());
            if (solid && kind==PrimitiveType.Cylinder) {
                UnityEngine.Object.DestroyImmediate(ob.GetComponent<Collider>());
                var mesh=ob.AddComponent<MeshCollider>();
                mesh.sharedMesh=ob.GetComponent<MeshFilter>().sharedMesh;
            }
            return ob;
        }

        // The guide is made of editable Unity objects. Only the root has collision.
        static Transform Pivot(Transform parent,string title,float x,float y,float z) {
            var root=new GameObject(title).transform;
            root.SetParent(parent,false);
            root.localPosition=new Vector3(x,y,z);
            return root;
        }

        static Transform CreateGuide(Transform owner,Part start,Shader shader,Dictionary<string,Material> palette) {
            var root=Pivot(owner,"Guide",0,0,0);
            root.localScale=Vector3.one*(start.size[1]/1.74f);
            var hips=Pivot(root,"Hips",0,.68f,0);
            var colors=new[]{"1c2d40","332939","feb258",start.color,"d54221","8effe6","775249"};
            Transform Piece(Transform parent,string title,int tone,float x,float y,float z,
                            float w,float h,float d,PrimitiveType shape=PrimitiveType.Cube) {
                var part=Make(shape,title,Palette(shader,colors[tone],tone==5,palette),false).transform;
                part.SetParent(parent,false);
                part.localPosition=new Vector3(x,y,z);
                part.localScale=new Vector3(w,shape==PrimitiveType.Cylinder ? h*.5f : h,d);
                return part;
            }
            const PrimitiveType ball=PrimitiveType.Sphere, tube=PrimitiveType.Cylinder;
            foreach (int side in new[]{-1,1}) {
                var sign=side<0 ? "Left" : "Right";
                var leg=Pivot(hips,sign+"Leg",side*.125f,0,0);
                Piece(leg,"Leg",0,0,-.24f,0,.195f,.54f,.21f,tube);
                Piece(leg,"Boot",6,0,-.445f,0,.23f,.18f,.24f,tube);
                Piece(leg,"Sole",1,0,-.59f,.043f,.234f,.17f,.34f);
                Piece(leg,"Buckle",2,0,-.445f,0,.238f,.05f,.25f,tube);
                var arm=Pivot(hips,sign+"Arm",side*.30f,.4f,0);
                arm.localRotation=Quaternion.Euler(0,0,7*side);
                Piece(arm,"Shoulder",2,0,0,0,.22f,.24f,.28f,ball);
                Piece(arm,"Arm",0,0,-.23f,0,.154f,.42f,.176f,tube);
                Piece(arm,"Cuff",3,0,-.28f,0,.189f,.15f,.2f,tube);
                Piece(arm,"Glove",6,0,-.437f,.024f,.2f,.24f,.243f,ball);
                Piece(hips,"Receiver",6,side*.30f,.79f,0,.135f,.26f,.26f,ball);
                Piece(hips,"Cap",3,side*.35f,.79f,0,.07f,.15f,.15f,ball);
            }
            Piece(hips,"Coat",3,0,.24f,0,.57f,.61f,.40f,ball);
            Piece(hips,"Belt",6,0,.041f,0,.52f,.132f,.414f,tube);
            Piece(hips,"Buckle",2,0,.041f,.21f,.183f,.104f,.06f);
            Piece(hips,"Pack",0,0,.315f,-.183f,.42f,.45f,.19f);
            Piece(hips,"Badge",2,0,.309f,-.29f,.208f,.206f,.066f).localRotation=Quaternion.Euler(0,0,45);
            Piece(hips,"Beacon",5,0,.304f,-.331f,.108f,.108f,.028f).localRotation=Quaternion.Euler(0,0,45);
            Piece(hips,"Collar",4,0,.511f,0,.61f,.142f,.52f,tube);
            var scarf=Pivot(hips,"Scarf",-.184f,.54f,-.184f);
            Piece(scarf,"Cloth",4,-.075f,-.28f,-.16f,.17f,.645f,.052f).localRotation=Quaternion.Euler(29,0,-10);
            Piece(hips,"Helmet",2,0,.79f,0,.644f,.61f,.61f,ball);
            Piece(hips,"Visor",0,0,.77f,.043f,.657f,.31f,.60f,tube);
            Piece(hips,"Lens",5,0,.79f,.307f,.32f,.063f,.095f,ball);
            Piece(hips,"Beacon",5,0,.772f,-.289f,.21f,.062f,.05f);
            return root;
        }

        [MenuItem("Mayak/1  Build new scene")]
        public static void Build() {
            if(EditorApplication.isPlayingOrWillChangePlaymode) throw new InvalidOperationException("Leave Play mode first");
            // A new project starts on an untitled scene. Unity refuses additive creation there.
            // Never discard an unsaved edit, and avoid two player cameras on repeated builds.
            bool closingSavedScene=false;
            for(int index=0;index<SceneManager.sceneCount;index++) {
                var current=SceneManager.GetSceneAt(index);
                if(current.isDirty)
                    throw new InvalidOperationException("Save all modified scenes before building a new one");
                if(!string.IsNullOrEmpty(current.path)) closingSavedScene=true;
            }
            if(!Application.isBatchMode && closingSavedScene &&
               !EditorUtility.DisplayDialog("Mayak", "Close the saved scenes and open a new workshop scene?",
                                             "Create scene", "Cancel")) return;
            var doc=JsonUtility.FromJson<Doc>(File.ReadAllText(Full(Source)));
            Mapping.Check(doc);
            var sha=Hash();
            Shader shader = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline == null ?
                Shader.Find("Standard"):Shader.Find("Universal Render Pipeline/Lit");
            if(shader==null) throw new InvalidOperationException("Built-in or Universal Render Pipeline is required");
            if(!AssetDatabase.IsValidFolder(Folder)) AssetDatabase.CreateFolder("Assets/Mayak","Generated");
            var path=AssetDatabase.GenerateUniqueAssetPath(Folder+"/Workshop.unity");
            Scene previous=SceneManager.GetActiveScene();
            Scene scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            SceneManager.SetActiveScene(scene);
            try {
                var palette=new Dictionary<string,Material>();
                var layout=new GameObject("Layout");
                var checkpoints=new List<Transform>();
                Part start=null;
                Transform startMarker=null;
                foreach(var part in doc.items) {
                    bool spawn=part.kind=="spawn";
                    bool glow=part.kind=="lamp" || part.kind=="mark";
                    PrimitiveType type=part.kind=="pillar"?PrimitiveType.Cylinder:(glow?PrimitiveType.Sphere:PrimitiveType.Cube);
                    var ob=spawn ? new GameObject(part.id) : Make(type,part.id,Palette(shader,part.color,glow,palette),part.solid);
                    ob.transform.SetParent(layout.transform,false);
                    ob.transform.localPosition=Vector(part.position);
                    ob.transform.localRotation=Quaternion.Euler(0,part.yaw,0);
                    ob.transform.localScale=Vector(Mapping.Scale(part));
                    var node=ob.AddComponent<MayakNode>();
                    node.id=part.id;
                    node.kind=part.kind;
                    node.solid=part.solid;
                    node.originalColor=part.color;
                    node.inputHash=sha;
                    node.startSize=part.size;
                    if(spawn) {start=part; startMarker=ob.transform;}
                    if(part.kind=="mark") checkpoints.Add(ob.transform);
                    if(part.kind=="lamp") {
                        var lamp=ob.AddComponent<Light>();
                        lamp.type=LightType.Point;
                        lamp.color=ob.GetComponent<Renderer>().sharedMaterial.color;
                        lamp.range=4;
                        lamp.intensity=1.7f;
                    }
                }
                var sunlight=new GameObject("Sun").AddComponent<Light>();
                sunlight.type=LightType.Directional;
                sunlight.transform.rotation=Quaternion.Euler(39,-34,0);
                sunlight.intensity=doc.theme=="night"?.37f:1.2f;
                sunlight.color=doc.theme=="night"?new Color(.5f,.65f,.99f):new Color(1,.84f,.66f);
                sunlight.shadows=LightShadows.Soft;
                var player=new GameObject("Walker");
                player.layer=2;
                player.transform.position=Vector(start.position);
                var body=player.AddComponent<CharacterController>();
                body.stepOffset=.02f;
                body.radius=Mathf.Min(start.size[1]*.4f,start.size[0]*.44f);
                body.height=start.size[1];
                body.center=Vector3.up*body.height*.5f;
                body.stepOffset=Mathf.Min(.28f,body.height*.24f);
                var skin=CreateGuide(player.transform,start,shader,palette);
                var cam=new GameObject("Main Camera").AddComponent<Camera>();
                cam.tag="MainCamera";
                cam.gameObject.AddComponent<AudioListener>();
                cam.transform.position=player.transform.position+new Vector3(0,3.45f,-5.9f);
                cam.transform.LookAt(player.transform.position+new Vector3(0,1.25f,.9f));
                cam.nearClipPlane=.05f;
                cam.fieldOfView=68f;
                var walk=player.AddComponent<MayakWalk>();
                walk.follow=cam;
                walk.avatar=skin;
                walk.startMarker=startMarker;
                walk.motion=doc.movement;
                walk.checkpoints=checkpoints.ToArray();
                if(!EditorSceneManager.SaveScene(scene,path)) throw new IOException("Scene save failed");
                if(!Application.isBatchMode) {
                    Selection.activeGameObject=layout;
                    if(SceneView.lastActiveSceneView!=null) SceneView.lastActiveSceneView.FrameSelected();
                }
                File.WriteAllText(Full("MayakScene.txt"), path, new UTF8Encoding(false));
                Debug.Log("MAYAK_SCENE "+path+" objects="+doc.items.Length);
            } catch {
                if(previous.IsValid() && previous.isLoaded) SceneManager.SetActiveScene(previous);
                throw;
            }
        }

        [MenuItem("Mayak/3  Review proposal")]
        public static void ReviewOffer() {
            ReviewWith(summary => EditorUtility.DisplayDialogComplex(
                "Mayak • Review", summary, "Apply", "Later", "Decline"));
        }

        // The normal command always shows the dialog. A disposable editor test supplies its own decision.
        internal static void ReviewWith(Func<string,int> decide) {
            if(EditorApplication.isPlayingOrWillChangePlaymode) throw new InvalidOperationException("Exit Play mode");
            string path=Full("MayakProposal.json");
            if(!File.Exists(path)) {EditorUtility.DisplayDialog("Mayak","No pending changes.","OK");return;}
            string packet=File.ReadAllText(path);
            var proposal=JsonUtility.FromJson<Proposal>(packet);
            var doc=JsonUtility.FromJson<Doc>(File.ReadAllText(Full(Source)));
            var scene=SceneManager.GetActiveScene();
            var nodes=scene.GetRootGameObjects().SelectMany(r=>r.GetComponentsInChildren<MayakNode>(true)).ToDictionary(n=>n.id);
            string sha=Hash();
            var live=new Dictionary<string,Part>();
            foreach(var pair in nodes) {
                var n=pair.Value;
                var t=n.transform;
                var s=t.lossyScale;
                if(n.inputHash!=sha || Vector3.Dot(t.up,Vector3.up)<.99999f || s.x<=0 || s.y<=0 || s.z<=0 || (t.parent && t.parent.lossyScale!=Vector3.one))
                    throw new InvalidOperationException("Check scene and parent transforms");
                live[pair.Key]=new Part{id=pair.Key,kind=n.kind,position=new[]{t.position.x,t.position.y,t.position.z},
                    yaw=t.eulerAngles.y,size=Mapping.Dimensions(n.kind,s.x,s.y,s.z)};
            }
            Review.Check(proposal,sha,doc,live);
            var text=new StringBuilder();
            foreach(var e in proposal.edits) {
                text.AppendLine(e.id);
                if(e.move) text.AppendLine("  Position   "+Vector(e.before.position).ToString("F3")+" -> "+Vector(e.after.position).ToString("F3"));
                if(e.resize) text.AppendLine("  Size   "+Vector(e.before.size).ToString("F3")+" -> "+Vector(e.after.size).ToString("F3"));
                if(e.turn) text.AppendLine("  Yaw   "+e.before.yaw+" -> "+e.after.yaw);
            }
            var summary=text.ToString();
            if(summary.Length>850) {
                Debug.Log("Mayak changes\n"+summary);
                summary="Inspect all "+proposal.edits.Length+" changes in MayakProposal.json or the console before approving.";
            }
            int choice=decide(summary);
            if(choice < 0 || choice > 2) throw new InvalidOperationException("Unknown review action");
            if(choice==1) return;
            if(packet!=File.ReadAllText(path) || sha!=Hash() || SceneManager.GetActiveScene()!=scene) throw new InvalidOperationException("File changed during review");
            string suffix=DateTime.UtcNow.ToString("yyyyMMddHHmmssffff");
            if(choice==2) {File.Move(path,path+".declined."+suffix);return;}
            const string label="Mayak • Apply layout";
            Undo.IncrementCurrentGroup();
            int group=Undo.GetCurrentGroup();
            Undo.SetCurrentGroupName(label);
            try {
                Undo.RecordObjects(proposal.edits.Select(e=>(UnityEngine.Object)nodes[e.id].transform).ToArray(),label);
                foreach(var e in proposal.edits) {
                    Transform t=nodes[e.id].transform;
                    if(e.move)t.position=Vector(e.after.position);
                    if(e.turn)t.rotation=Quaternion.Euler(0,e.after.yaw,0);
                    if(e.resize)t.localScale=Vector(Mapping.Scale(e.after));
                }
                Undo.FlushUndoRecordObjects();
                Undo.CollapseUndoOperations(group);
                EditorSceneManager.MarkSceneDirty(scene);
                File.Move(path,path+".accepted."+suffix);
            } catch {
                Undo.RevertAllDownToGroup(group);
                throw;
            }
            Debug.Log("Mayak changes applied. Ctrl+Z reverts the group. Save the scene and take a new snapshot if required.");
        }

        [MenuItem("Mayak/2  Snapshot active scene")]
        public static void SnapshotActive() {
            var scene=SceneManager.GetActiveScene();
            var nodes=scene.GetRootGameObjects().SelectMany(r=>r.GetComponentsInChildren<MayakNode>(true)).ToArray();
            if(nodes.Length==0) throw new InvalidOperationException("Activate a generated scene");
            var snap=new Snapshot{source_file_hash=Hash()};
            var blocked=new List<string>();
            var data=new List<Part>();
            foreach(var n in nodes) {
                var t=n.transform;
                var s=t.lossyScale;
                var p=t.position;
                if(n.inputHash!=snap.source_file_hash) throw new InvalidOperationException("The source JSON has changed");
                if(Vector3.Dot(t.up,Vector3.up)<.99999f || s.x<=0 || s.y<=0 || s.z<=0) blocked.Add(n.id);
                data.Add(new Part{id=n.id,kind=n.kind,color=n.originalColor,solid=n.solid,asset="",
                    size=Mapping.Dimensions(n.kind,s.x,s.y,s.z),
                    position=new[]{p.x,p.y,p.z},yaw=Mathf.DeltaAngle(0,t.eulerAngles.y)});
            }
            snap.items=data.ToArray();
            snap.unsupported=blocked.ToArray();
            string path=Full("MayakLive.json");
            File.WriteAllText(path+".part",JsonUtility.ToJson(snap,true),new UTF8Encoding(false));
            if(File.Exists(path)) File.Replace(path+".part",path,null); else File.Move(path+".part",path);
            Debug.Log("MAYAK_SNAPSHOT "+path+" objects="+nodes.Length);
        }
    }
}
