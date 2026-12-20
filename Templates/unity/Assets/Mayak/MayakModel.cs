using System;
using System.Collections.Generic;

namespace Mayak {
    [Serializable] public sealed class Travel {
        public float speed, jump, gravity, dash;
    }
    [Serializable] public sealed class Part {
        public string id,kind,color,asset;
        public float[] position, size;
        public float yaw;
        public bool solid;
    }
    [Serializable] public sealed class Doc {
        public int version;
        public string dimension,title,theme;
        public bool scenery;
        public Travel movement;
        public Part[] items;
    }
    [Serializable] public sealed class Snapshot {
        public string units = "mayak_m";
        public string source_file_hash;
        public Part[] items;
        public string[] unsupported;
    }
    [Serializable] public sealed class Edit {
        public string id;
        public Part before,after;
        public bool move,turn,resize;
    }
    [Serializable] public sealed class Proposal {
        public string id, source_file_hash;
        public Edit[] edits;
    }
    public static class Review {
        static void Need(bool test,string text) {
            if(!test) throw new InvalidOperationException(text);
        }
        static bool Match(float[] a,float[] b) {
            return a!=null && b!=null && a.Length==3 && b.Length==3 &&
                Math.Abs(a[0]-b[0])<.0003f && Math.Abs(a[1]-b[1])<.0003f && Math.Abs(a[2]-b[2])<.0003f;
        }
        static bool Yaw(float a,float b) {
            return Math.Abs(Math.IEEERemainder(a-b,360.0))<.001;
        }
        public static void Check(Proposal p,string source,Doc basis,Dictionary<string,Part> live) {
            Mapping.Check(basis);
            Need(p!=null && p.edits!=null && p.edits.Length>0 && p.edits.Length<=256 && p.source_file_hash==source,"Invalid proposal or stale source");
            var ids=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var changes=new Dictionary<string,Part>();
            var originals=new Dictionary<string,Part>();
            foreach(var item in basis.items) originals.Add(item.id,item);
            foreach(var e in p.edits) {
                Need(e!=null && ids.Add(e.id) && e.before!=null && e.after!=null && originals.ContainsKey(e.id) && live.ContainsKey(e.id),"Missing or duplicate node");
                var n=live[e.id];
                var reference=originals[e.id];
                Need((e.move||e.turn||e.resize) && e.before.id==e.id && e.after.id==e.id && reference.kind==e.after.kind && n.kind==reference.kind,"Bad edit: "+e.id);
                if(e.move) Need(Match(n.position,e.before.position) && Match(reference.position,e.before.position),"Position changed: "+e.id);
                if(e.turn) Need(Yaw(n.yaw,e.before.yaw) && Yaw(reference.yaw,e.before.yaw),"Angle changed: "+e.id);
                if(e.resize) Need(n.kind!="spawn" && Match(n.size,e.before.size) && Match(reference.size,e.before.size),"Dimensions changed: "+e.id);
                changes[e.id]=e.after;
            }
            var revised=(Part[])basis.items.Clone();
            for (int j=0;j<revised.Length;j++) if(changes.ContainsKey(revised[j].id)) revised[j]=changes[revised[j].id];
            Mapping.Check(new Doc{version=1,dimension="3d",items=revised,movement=basis.movement});
        }
    }
    // Kept free of UnityEngine so conversion can also be tested with the .NET SDK.
    public static class Mapping {
        static bool In(float v, float min, float max) => v >= min && v <= max;
        static void Need(bool test, string reason) {
            if (!test) throw new InvalidOperationException(reason);
        }
        public static void Check(Doc doc) {
            Need(doc != null && doc.version==1 && doc.dimension=="3d" && doc.items!=null &&
                doc.items.Length>0 && doc.items.Length<=500 && doc.movement!=null,"Expected a Mayak 3D scene, v1");
            var ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int starts = 0;
            foreach (var item in doc.items) {
                Need(item!=null && item.id!=null && System.Text.RegularExpressions.Regex.IsMatch(item.id,@"^[A-Za-z][A-Za-z0-9_]{0,47}$") && ids.Add(item.id),"Invalid or duplicate item identifier");
                Need(item.position!=null && item.position.Length==3 && item.size!=null && item.size.Length==3,"Vector missing");
                Need(item.kind=="box" || item.kind=="pillar" || item.kind=="lamp" || item.kind=="mark" || item.kind=="spawn","Unsupported part "+item.id);
                Need(item.color!=null && System.Text.RegularExpressions.Regex.IsMatch(item.color,"^[A-Fa-f0-9]{6}$"),"Expected a hex color");
                for (int i=0;i!=3;i++) Need(In(item.position[i],-2000,2000) && In(item.size[i],.015f,1500),"Range error "+item.id);
                Need(In(item.yaw,-360,360),"Yaw out of range");
                if (item.kind=="spawn") starts++;
            }
            var motion=doc.movement;
            Need(In(motion.speed,.1f,90) && In(motion.jump,.1f,90) && In(motion.dash,.1f,90) && In(motion.gravity,.1f,90),"Motion out of range");
            Need(starts==1,"Exactly one start required");
        }
        public static float[] Scale(Part i) {
            // The default Unity cylinder is two units tall. Other primitives are one.
            return new [] {i.size[0],i.size[1] / (i.kind=="pillar"?2f:1f),i.size[2]};
        }
        public static float[] Dimensions(string kind,float x,float y,float z) {
            return new []{x,y*(kind=="pillar"?2f:1f),z};
        }
    }
}
