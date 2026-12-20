using UnityEngine;

namespace Mayak {
    public sealed class MayakNode : MonoBehaviour {
        public string id,kind,originalColor;
        public float[] startSize;
        public bool solid;
        public string inputHash;
    }
}
