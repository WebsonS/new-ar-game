using MonarkX.UI;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.Gameplay
{
    /// <summary>Where the player's "body" is. Monsters chase it and punches start from it.
    /// In first person it is the phone; in the other debug POVs it is the avatar.</summary>
    public static class PlayerTarget
    {
        /// <summary>World offset from the AR camera to the player's body (zero in first person).</summary>
        public static Vector3 Offset;
        public static Vector3 Position(Camera cam) => cam.transform.position + Offset;
    }

    public enum PovMode { FirstPerson, OverShoulderAR, ThirdPersonChase, TopDown }

    /// <summary>
    /// Debug button (top right) that cycles the camera point of view so different POVs can be compared on device.
    /// FirstPerson: the phone is the player's eyes (default).
    /// OverShoulderAR: a placeholder hero stands 1.1 m ahead of the phone and mirrors its movement; the room stays visible.
    /// ThirdPersonChase / TopDown: a virtual camera behind / above the hero renders full screen (no camera feed,
    /// so only use these for feel tests in a cleared area). Physical dodging still works in all modes.
    /// </summary>
    public class DebugPovSwitcher : MonoBehaviour
    {
        private const float ShoulderDistance = 1.1f;
        private Camera _arCam, _povCam;
        private PlayerCombat _player;
        private Transform _avatar;
        private Button _button;
        private PovMode _mode;

        public static DebugPovSwitcher Create(Transform canvasRoot, Camera arCam, PlayerCombat player, Material bodyMat)
        {
            var go = new GameObject("DebugPovSwitcher");
            var s = go.AddComponent<DebugPovSwitcher>();
            s._arCam = arCam;
            s._player = player;
            s._avatar = BuildAvatar(bodyMat);
            s._button = UIFactory.CreateButton(canvasRoot, "PovButton", "", s.Cycle, 26);
            UIFactory.Place((RectTransform)s._button.transform, new Vector2(1, 1), new Vector2(1, 1),
                new Vector2(-24, -214), new Vector2(300, 70)); // just below the quest panel (ends at -194)
            var camGo = new GameObject("DebugPovCamera");
            s._povCam = camGo.AddComponent<Camera>();
            s._povCam.clearFlags = CameraClearFlags.SolidColor;
            s._povCam.backgroundColor = new Color(0.03f, 0.03f, 0.05f);
            s._povCam.nearClipPlane = 0.05f;
            s._povCam.farClipPlane = 40f;
            s._povCam.depth = arCam.depth + 1;
            s.Apply(PovMode.FirstPerson);
            return s;
        }

        private void Cycle() => Apply((PovMode)(((int)_mode + 1) % 4));

        private void Apply(PovMode mode)
        {
            _mode = mode;
            bool fp = mode == PovMode.FirstPerson;
            _avatar.gameObject.SetActive(!fp);
            _povCam.enabled = mode == PovMode.ThirdPersonChase || mode == PovMode.TopDown;
            if (_player) _player.FistsHiddenByPov = !fp;
            if (fp) PlayerTarget.Offset = Vector3.zero;
            UIFactory.SetButtonLabel(_button, "POV: " + Label(mode));
            Debug.Log($"[MonarkX] Debug POV → {mode}");
        }

        private static string Label(PovMode m) => m switch
        {
            PovMode.FirstPerson => "First Person",
            PovMode.OverShoulderAR => "Shoulder (AR)",
            PovMode.ThirdPersonChase => "Chase Cam",
            _ => "Top Down"
        };

        private void LateUpdate()
        {
            if (_mode == PovMode.FirstPerson || !_arCam) return;
            var camT = _arCam.transform;
            var fwd = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
            if (fwd.sqrMagnitude < 0.001f) fwd = Vector3.ProjectOnPlane(camT.up, Vector3.up);
            fwd.Normalize();

            // Body: in shoulder mode it walks ahead of the phone; in virtual-camera modes it is where the phone is.
            var offset = _mode == PovMode.OverShoulderAR ? fwd * ShoulderDistance : Vector3.zero;
            PlayerTarget.Offset = offset;
            var feet = camT.position + offset;
            feet.y -= 1.45f; // phone held at roughly chest/eye height
            _avatar.SetPositionAndRotation(feet, Quaternion.LookRotation(fwd, Vector3.up));

            if (_mode == PovMode.ThirdPersonChase)
            {
                var eye = feet + Vector3.up * 2.1f - fwd * 2.6f;
                _povCam.transform.SetPositionAndRotation(eye,
                    Quaternion.LookRotation(feet + Vector3.up * 1.3f + fwd * 2f - eye, Vector3.up));
            }
            else if (_mode == PovMode.TopDown)
            {
                _povCam.transform.SetPositionAndRotation(feet + Vector3.up * 6.5f - fwd * 1.5f,
                    Quaternion.LookRotation(fwd * 1.5f + Vector3.down * 6.5f, fwd));
            }
        }

        private void OnDestroy() => PlayerTarget.Offset = Vector3.zero;

        /// <summary>Placeholder hero: legs, long coat, head. Real model replaces this later.</summary>
        private static Transform BuildAvatar(Material mat)
        {
            var root = new GameObject("DebugHeroAvatar").transform;
            void Part(PrimitiveType t, Vector3 pos, Vector3 scale)
            {
                var p = GameObject.CreatePrimitive(t);
                Destroy(p.GetComponent<Collider>());
                p.transform.SetParent(root, false);
                p.transform.localPosition = pos;
                p.transform.localScale = scale;
                if (mat) p.GetComponent<Renderer>().sharedMaterial = mat;
            }
            Part(PrimitiveType.Capsule, new Vector3(-0.1f, 0.45f, 0), new Vector3(0.14f, 0.45f, 0.14f));
            Part(PrimitiveType.Capsule, new Vector3(0.1f, 0.45f, 0), new Vector3(0.14f, 0.45f, 0.14f));
            Part(PrimitiveType.Cylinder, new Vector3(0, 0.95f, 0), new Vector3(0.48f, 0.55f, 0.3f)); // coat
            Part(PrimitiveType.Sphere, new Vector3(0, 1.65f, 0), new Vector3(0.22f, 0.26f, 0.24f));  // head
            root.gameObject.SetActive(false);
            return root;
        }
    }
}
