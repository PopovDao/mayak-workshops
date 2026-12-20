using System;
using System.IO;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Mayak.EditorTools {
    public static class MayakPlayer {
        const string Menu = "Mayak/4  Export active scene for Windows";
        [MenuItem(Menu)]
        public static void ExportActive() {
            var scene = SceneManager.GetActiveScene();
            if (!scene.IsValid() || scene.isDirty || string.IsNullOrEmpty(scene.path))
                throw new InvalidOperationException("Save the active scene before exporting it");
            string folder = EditorUtility.OpenFolderPanel("Choose a folder for the new build", "", "");
            if (string.IsNullOrEmpty(folder)) return;
            string target = Path.Combine(folder,"Mayak_"+Guid.NewGuid().ToString("N").Substring(0,10),"Mayak.exe");
            Export(scene.path,target);
            EditorUtility.RevealInFinder(target);
        }

        static string Arg(string name) {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args,name);
            if (i<0 || i+1>=args.Length) throw new ArgumentException("Missing " + name);
            return args[i+1];
        }

        public static void ExportBatch() {
            if (!Application.isBatchMode) throw new InvalidOperationException("Use the Export active scene menu");
            string path = Arg("-mayakScene");
            if (!Regex.IsMatch(path,@"\AAssets/Mayak/Generated/Workshop(?: \d+)?\.unity\z") ||
                !File.Exists(path)) throw new InvalidOperationException("Select a generated Mayak scene");
            var exe = Path.GetFullPath(Arg("-mayakPlayer"));
            if (!string.Equals(Path.GetFileName(exe),"Mayak.exe",StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException("Expected Mayak.exe");
            Export(path,exe);
        }

        static void Export(string path,string exe) {
            string folder = Path.GetDirectoryName(exe);
            if (Directory.Exists(folder) || File.Exists(folder))
                throw new InvalidOperationException("Choose a fresh export directory");
            if (!BuildPipeline.IsBuildTargetSupported(BuildTargetGroup.Standalone,BuildTarget.StandaloneWindows64))
                throw new InvalidOperationException("Install Windows Build Support for this Unity Editor");
            Directory.CreateDirectory(folder);
            var options = new BuildPlayerOptions {
                scenes = new[] { path },
                target = BuildTarget.StandaloneWindows64,
                locationPathName = exe,
                options = BuildOptions.None,
            };
            var report = BuildPipeline.BuildPlayer(options);
            if (report.summary.result != BuildResult.Succeeded || !File.Exists(exe))
                throw new InvalidOperationException("Windows player build failed. Check the Editor log.");
            Debug.Log("MAYAK_PLAYER_READY " + path);
        }
    }
}
