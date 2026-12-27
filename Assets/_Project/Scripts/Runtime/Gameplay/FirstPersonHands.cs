using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The art thread's rigged first-person arms (Art/Hands/Hands.fbx), parented to the camera with no offset. Every move is
    /// in the clips: code only picks a state. Weapons go on bone WeaponR, the potion bottle on PotionL (both zero offset).
    /// </summary>
    public class FirstPersonHands : MonoBehaviour
    {
        // clip lengths and the drink's potion window from Art/Hands/README_timings.json
        private const float PunchLength = 0.433f, SwingLength = 0.533f, DrinkLength = 1.3f;
        private const float PotionShow = 0.167f, PotionHide = 1.1f;

        /// <summary>Built-in TransparentFX layer: enemy body lights skip it (see Combatant).</summary>
        public const int Layer = 1;

        public static void SetLayer(GameObject root)
        {
            foreach (var t in root.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = Layer;
        }

        public Transform WeaponR { get; private set; }
        private Animator _anim;
        private GameObject _potion;
        private string _loop;
        private float _oneShotUntil, _drinkStart = -10f;
        private bool _armed, _blocking, _swingAlt;

        public static FirstPersonHands Create(GameObject prefab, GameObject potionPrefab, Camera cam)
        {
            var inst = Instantiate(prefab, cam.transform, false);
            inst.name = "Hands";
            inst.transform.localPosition = Vector3.zero;
            inst.transform.localRotation = Quaternion.identity;
            var h = inst.AddComponent<FirstPersonHands>();
            h._anim = inst.GetComponentInChildren<Animator>();
            foreach (var t in inst.GetComponentsInChildren<Transform>(true))
            {
                if (t.name == "WeaponR") h.WeaponR = t;
                else if (t.name == "PotionL" && potionPrefab)
                {
                    h._potion = Instantiate(potionPrefab, t, false);
                    h._potion.SetActive(false);
                }
            }
            foreach (var r in inst.GetComponentsInChildren<Renderer>(true))
            {
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                if (r is SkinnedMeshRenderer sk) sk.updateWhenOffscreen = true; // the arms sit at the camera: never cull them
            }
            SetLayer(inst);
            AddViewModelCamera(cam);
            return h;
        }

        /// <summary>The arms were posed for a 60° vertical view. The main camera's FOV changes with the screen shape
        /// (wider in portrait), which splayed the arms, so they get their own overlay camera with a fixed FOV.
        /// It also clears depth, so arms and weapon never sink into walls or monsters.</summary>
        public const float ViewModelFov = 60f;

        private static void AddViewModelCamera(Camera main)
        {
            var go = new GameObject("HandsCamera");
            go.transform.SetParent(main.transform, false);
            var cam = go.AddComponent<Camera>();
            cam.cullingMask = 1 << Layer;
            cam.fieldOfView = ViewModelFov;
            cam.nearClipPlane = 0.02f;
            cam.farClipPlane = 5f;
            var data = cam.GetUniversalAdditionalCameraData();
            data.renderType = CameraRenderType.Overlay;
            data.renderShadows = false;
            main.cullingMask &= ~(1 << Layer);
            main.GetUniversalAdditionalCameraData().cameraStack.Add(cam);
        }

        public void SetArmed(bool armed) => _armed = armed;
        public void SetBlocking(bool blocking) => _blocking = blocking;

        /// <summary>A punch (or a weapon swing when armed), sped up so it finishes inside the punch cooldown.</summary>
        public void Strike(bool left, float cooldown)
        {
            string clip = _armed ? ((_swingAlt = !_swingAlt) ? "Swing1" : "Swing2") : left ? "PunchL" : "PunchR";
            float length = _armed ? SwingLength : PunchLength;
            OneShot(clip, length, Mathf.Max(1f, length / Mathf.Max(0.1f, cooldown)), 0.05f);
        }

        public void Drink()
        {
            OneShot(_armed ? "HoldDrink" : "Drink", DrinkLength, 1f, 0.12f);
            _drinkStart = Time.time;
        }

        private void OneShot(string clip, float length, float speed, float fade)
        {
            if (!_anim) return;
            _anim.speed = speed;
            _anim.CrossFadeInFixedTime(clip, fade, 0, 0f);
            _oneShotUntil = Time.time + length / speed;
            _loop = null;
        }

        private void Update()
        {
            if (_potion)
            {
                float t = Time.time - _drinkStart;
                _potion.SetActive(t >= PotionShow && t <= PotionHide);
            }
            if (!_anim || Time.time < _oneShotUntil) return;
            string loop = _armed ? (_blocking ? "HoldBlock" : "HoldIdle") : _blocking ? "Block" : "Idle";
            if (loop == _loop) return;
            _loop = loop;
            _anim.speed = 1f;
            _anim.CrossFadeInFixedTime(loop, 0.12f, 0, 0f);
        }
    }
}
