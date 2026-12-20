using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Mayak {
    [RequireComponent(typeof(CharacterController))]
    public sealed class MayakWalk : MonoBehaviour {
        public Camera follow;
        public Travel motion = new Travel { speed=5.5f,jump=8.4f,gravity=22f,dash=11f };
        public Transform avatar, startMarker;
        public Transform[] checkpoints;
        CharacterController body;
        Vector3 origin, dashDirection, heading=Vector3.forward;
        float vy, grace, buffer, cooldown, burst, elapsed;
        int found;
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
        bool smoke;
        int smokeFrame;
#endif

        Transform hips, scarf, legL, legR, armL, armR;
        float phase, stride;

        void Bind() {
            if(!avatar) return;
            hips=avatar.Find("Hips");
            if(!hips) return;
            scarf=hips.Find("Scarf");
            legL=hips.Find("LeftLeg");
            legR=hips.Find("RightLeg");
            armL=hips.Find("LeftArm");
            armR=hips.Find("RightArm");
        }

        void Pose(float dt) {
            if(!hips || !scarf || !legL || !legR || !armL || !armR) return;
            var speed=new Vector2(body.velocity.x,body.velocity.z).magnitude;
            phase+=Mathf.Min(8f,speed)*2.63f*dt;
            stride=Mathf.Lerp(stride,Mathf.Clamp01(speed*.19f),dt*11f);
            float swing=Mathf.Sin(phase)*stride;
            bool ground=body.isGrounded;
            legL.localRotation=Quaternion.Euler(ground ? -48f*swing : -43f,0,0);
            legR.localRotation=Quaternion.Euler(ground ? 48f*swing : 29f,0,0);
            armL.localRotation=Quaternion.Euler(ground ? 42f*swing : 35f,0,-7f);
            armR.localRotation=Quaternion.Euler(ground ? -42f*swing : -69f,0,7f);
            hips.localPosition=Vector3.up*(.68f+.052f*stride*Mathf.Abs(Mathf.Cos(phase))+.012f*Mathf.Sin(Time.time*3.5f));
            hips.localRotation=Quaternion.Euler(burst>0 ? 27f : 6f*stride,9f*swing,0);
            scarf.localRotation=Quaternion.Euler(7f+48f*stride-7f*Mathf.Sin(Time.time*5f),0,0);
        }

        void Awake() {
            Bind();
            body=GetComponent<CharacterController>();
            if(startMarker) {
                body.enabled=false;
                transform.position=startMarker.position;
                heading=startMarker.forward;
                body.enabled=true;
            }
            origin=transform.position;
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
            smoke = Application.isBatchMode && System.Array.IndexOf(
                System.Environment.GetCommandLineArgs(),"-mayakSmoke")>=0;
#endif
        }
        void Read(out Vector3 move,out bool jump,out bool quick,out bool reset) {
            move=Vector3.zero;
            jump=false;
            quick=false;
            reset=false;
#if ENABLE_INPUT_SYSTEM
            var k=Keyboard.current;
            if(k==null) return;
            if(k.aKey.isPressed||k.leftArrowKey.isPressed) move.x-=1;
            if(k.dKey.isPressed||k.rightArrowKey.isPressed) move.x+=1;
            if(k.wKey.isPressed||k.upArrowKey.isPressed) move.z+=1;
            if(k.sKey.isPressed||k.downArrowKey.isPressed) move.z-=1;
            jump=k.spaceKey.wasPressedThisFrame;
            quick=k.leftShiftKey.wasPressedThisFrame||k.rightShiftKey.wasPressedThisFrame;
            reset=k.rKey.wasPressedThisFrame;
#elif ENABLE_LEGACY_INPUT_MANAGER
            if(Input.GetKey(KeyCode.A)||Input.GetKey(KeyCode.LeftArrow)) move.x-=1;
            if(Input.GetKey(KeyCode.D)||Input.GetKey(KeyCode.RightArrow)) move.x+=1;
            if(Input.GetKey(KeyCode.W)||Input.GetKey(KeyCode.UpArrow)) move.z+=1;
            if(Input.GetKey(KeyCode.S)||Input.GetKey(KeyCode.DownArrow)) move.z-=1;
            jump=Input.GetKeyDown(KeyCode.Space);
            quick=Input.GetKeyDown(KeyCode.LeftShift)||Input.GetKeyDown(KeyCode.RightShift);
            reset=Input.GetKeyDown(KeyCode.R);
#endif
            move=move.normalized;
        }
        void Update() {
            Read(out var move,out var jump,out var quick,out var reset);
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
            if (smoke) {
                smokeFrame++;
                move=Vector3.forward;
                jump=quick=reset=false;
                if(smokeFrame==60) {
                    bool valid=follow && body && startMarker && !float.IsNaN(transform.position.y);
                    if(valid) Debug.Log("MAYAK_PLAYER_SMOKE frames=60 checkpoints=" + checkpoints.Length);
                    Application.Quit(valid ? 0 : 1);
                    return;
                }
            } else if (!Application.isBatchMode) {
#if ENABLE_INPUT_SYSTEM
                if(Keyboard.current!=null && Keyboard.current.escapeKey.wasPressedThisFrame) Application.Quit();
#elif ENABLE_LEGACY_INPUT_MANAGER
                if(Input.GetKeyDown(KeyCode.Escape)) Application.Quit();
#endif
            }
#endif
            if(reset || transform.position.y<origin.y-12) {
                body.enabled=false;
                transform.position=origin;
                body.enabled=true;
                foreach(var m in checkpoints) if(m) m.gameObject.SetActive(true);
                found=0;
                vy=elapsed=burst=cooldown=buffer=grace=0;
                return;
            }
            float dt=Mathf.Min(Time.deltaTime,.05f);
            grace=body.isGrounded?.1f:grace-dt;
            buffer=jump?.13f:buffer-dt;
            cooldown-=dt;
            burst-=dt;
            if(move.sqrMagnitude>.01f) heading=move;
            if(avatar) avatar.rotation=Quaternion.LookRotation(heading);
            if(quick && cooldown<=0) {dashDirection=heading;burst=.148f;cooldown=.74f;}
            if(body.isGrounded && vy<0) vy=-2;
            if(buffer>0 && grace>0 && burst<=0) {vy=motion.jump;grace=buffer=0;}
            vy-=motion.gravity*dt;
            Vector3 velocity=move*motion.speed+Vector3.up*vy;
            if(burst>0) {velocity=dashDirection*motion.dash;vy=0;}
            body.Move(velocity*dt);
            Pose(dt);
            if((elapsed>0 || move.sqrMagnitude>.01f) && found<checkpoints.Length) elapsed+=dt;
            foreach(var m in checkpoints) {
                if(m && m.gameObject.activeSelf && (m.position-transform.position-Vector3.up*.8f).sqrMagnitude<1.2f) {
                    m.gameObject.SetActive(false);
                    found++;
                }
            }
        }
        void LateUpdate() {
            if(!follow) return;
            Vector3 at=transform.position+Vector3.up*1.25f;
            Vector3 delta=new Vector3(0,2.2f,-5.9f);
            float dist=delta.magnitude;
            if(Physics.SphereCast(at,.2f,delta.normalized,out RaycastHit hit,dist,~(1<<2),QueryTriggerInteraction.Ignore))
                dist=Mathf.Max(.54f,hit.distance-.12f);
            follow.transform.position=at+delta.normalized*dist;
            follow.transform.LookAt(at+Vector3.forward*.9f);
        }
        void OnGUI() {
            GUI.Box(new Rect(16,16,410,36),$"WASD    Space    Shift    R        {found}/{checkpoints.Length}     {elapsed:0.0} s");
        }
    }
}
