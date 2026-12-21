// Run only inside a new test project with com.unity.modules.animation installed.
using System;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.Playables;
using UnityEngine.Animations;
using UnityEditor;

namespace Mayak.CharacterQuality {
    public static class Probe {
        [Serializable]
        public class Record {
            public string unity, take, error;
            public int triangles, materials, joints, mapped, takeCount;
            public string[] tracks;
            public float bakedHeight;
            public bool human, valid;
            public float height, duration, maximumFootTravel, maximumSkinChange, maximumHandTravel;
        }
        static void Check(bool ok,string message) {
            if (!ok) throw new Exception(message);
        }
        static void Sample(GameObject actor,Animator animator,SkinnedMeshRenderer skin,AnimationClip clip,Record r) {
            Transform ankle=animator.GetBoneTransform(HumanBodyBones.LeftFoot);
            Transform hand=animator.GetBoneTransform(HumanBodyBones.RightHand);
            Check(ankle!=null && hand!=null,"Missing hand or ankle mapping");
            var graph=PlayableGraph.Create("Locomotion");
            var mesh=new Mesh();
            try {
                graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
                var output=AnimationPlayableOutput.Create(graph,"motion",animator);
                var playable=AnimationClipPlayable.Create(graph,clip);
                output.SetSourcePlayable(playable);
                animator.applyRootMotion=false;
                animator.cullingMode=AnimatorCullingMode.AlwaysAnimate;
                graph.Play();
                graph.Evaluate(0);
                Vector3 a=ankle.position;
                Vector3 h=hand.position;
                skin.BakeMesh(mesh);
                var rest=mesh.vertices;
                var world=Array.ConvertAll(rest, v=>skin.transform.TransformPoint(v));
                r.bakedHeight=world.Max(v=>v.y)-world.Min(v=>v.y);
                Check(rest.Length>100,"Empty skin");
                for(int i=1;i<=12;i++){
                    graph.Evaluate(clip.length/12f);
                    r.maximumFootTravel=Math.Max(r.maximumFootTravel,Vector3.Distance(a,ankle.position));
                    r.maximumHandTravel=Math.Max(r.maximumHandTravel,Vector3.Distance(h,hand.position));
                    skin.BakeMesh(mesh);
                    var posed=mesh.vertices;
                    for(int j=0;j<rest.Length;j+=71)
                        r.maximumSkinChange=Math.Max(r.maximumSkinChange,Vector3.Distance(world[j],skin.transform.TransformPoint(posed[j])));
                }
            } finally {graph.Destroy();UnityEngine.Object.DestroyImmediate(mesh);}
        }
        public static void Run(){
            string file=Path.GetFullPath("CharacterReceipt.json");
            string src="Assets/Mayak_Unity.fbx";
            var r=new Record{unity=Application.unityVersion};
            GameObject actor=null;
            try {
                var importer=(ModelImporter)AssetImporter.GetAtPath(src);
                Check(importer!=null,"FBX importer is missing");
                importer.animationType=ModelImporterAnimationType.Human;
                importer.avatarSetup=ModelImporterAvatarSetup.CreateFromThisModel;
                importer.importAnimation=true;
                importer.importCameras=false;
                importer.importLights=false;
                importer.isReadable=true;
                importer.optimizeGameObjects=false;
                importer.animationCompression=ModelImporterAnimationCompression.Off;
                importer.SaveAndReimport();
                var all=AssetDatabase.LoadAllAssetsAtPath(src);
                var model=AssetDatabase.LoadAssetAtPath<GameObject>(src);
                Check(model!=null,"Missing FBX root");
                actor=(GameObject)PrefabUtility.InstantiatePrefab(model);
                var avatar=all.OfType<Avatar>().FirstOrDefault();
                var animator=actor.GetComponentInChildren<Animator>();
                var skin=actor.GetComponentInChildren<SkinnedMeshRenderer>();
                var motions=all.OfType<AnimationClip>().Where(x=>!x.name.StartsWith("__preview__")).ToArray();
                r.tracks=motions.Select(c=>c.name).ToArray();
                r.takeCount=motions.Length;
                var take=motions.FirstOrDefault(c=>c.name.Contains("Mayak_Walk"))??motions.FirstOrDefault();
                Check(skin!=null,"Missing skinned mesh");
                r.joints=skin.bones.Length;
                r.materials=skin.sharedMaterials.Length;
                r.triangles=skin.sharedMesh.triangles.Length/3;
                r.height=skin.bounds.size.y;
                Check(avatar!=null && animator!=null,"Missing Avatar or Animator");
                r.human=avatar.isHuman;r.valid=avatar.isValid;
                r.mapped=avatar.humanDescription.human.Length;
                Check(r.human&&r.valid,"Invalid Humanoid avatar");
                animator.avatar=avatar;animator.Rebind();
                Check(take!=null,"Missing take");
                r.duration=take.length;r.take=take.name;
                Sample(actor,animator,skin,take,r);
                Check(r.height>1.3f&&r.height<2.35f&&r.bakedHeight>1.35f&&r.bakedHeight<2.35f,"Unexpected scale");
                Check(r.takeCount==12 && r.tracks.Any(x=>x.Contains("Mayak_Cast")), "Missing clips");
                Check(r.duration>1.2f&&r.duration<1.5f,"Unexpected animation length");
                Check(r.maximumFootTravel>.05f&&r.maximumSkinChange>.03f,"Motion was not evaluated");
                Check(r.joints>44 && r.materials==9 && r.triangles>60000,"Unexpected geometry");
            }
            catch(Exception e){r.error=e.Message;Debug.LogException(e);}
            finally{
                if(actor!=null) UnityEngine.Object.DestroyImmediate(actor);
                File.WriteAllText(file,JsonUtility.ToJson(r,true));
            }
            EditorApplication.Exit(string.IsNullOrEmpty(r.error)?0:2);
        }
    }
}
