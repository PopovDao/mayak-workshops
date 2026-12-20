using System;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Mayak.EditorTools {
    // Batch-only. The input is a saved generated scene, never an unsaved editor session.
    public static class MayakFrame {
        public static void Render() {
            if(!Application.isBatchMode) throw new InvalidOperationException("Use studio.cmd native-frame");
            var args=Environment.GetCommandLineArgs();
            int i=Array.IndexOf(args,"-mayakFrame");
            if(i<0 || i+1>=args.Length) throw new ArgumentException("Missing frame output");
            var output=Path.GetFullPath(args[i+1]);
            if(File.Exists(output) || Path.GetFileName(output)!="Frame.png")
                throw new IOException("Expected a fresh Frame.png path");
            string path=File.ReadAllText(Path.Combine(Application.dataPath,"..","MayakScene.txt")).Trim();
            if(!Regex.IsMatch(path,@"\AAssets/Mayak/Generated/Workshop(?: \d+)?\.unity\z") || !File.Exists(path))
                throw new IOException("Missing generated scene");
            var scene=EditorSceneManager.OpenScene(path,OpenSceneMode.Single);
            var cam=scene.GetRootGameObjects().SelectMany(go=>go.GetComponentsInChildren<Camera>())
                .Single(c=>c.CompareTag("MainCamera"));
            var previous=cam.targetTexture;
            var active=RenderTexture.active;
            var rt=RenderTexture.GetTemporary(1440,864,24,RenderTextureFormat.ARGB32);
            var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
            try {
                cam.targetTexture=rt;
                cam.Render();
                RenderTexture.active=rt;
                image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
                image.Apply();
                File.WriteAllBytes(output,image.EncodeToPNG());
                Debug.Log("MAYAK_NATIVE_FRAME "+path);
            } finally {
                cam.targetTexture=previous;
                RenderTexture.active=active;
                RenderTexture.ReleaseTemporary(rt);
                UnityEngine.Object.DestroyImmediate(image);
            }
        }
    }
}
