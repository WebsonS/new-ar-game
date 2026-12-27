using MonarkX.Logic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The player's first-person camera on every platform: eyes 1.65 m above the floor, yaw/pitch owned here.
    /// Touch: the right-side drag zone calls Look. Laptop: right mouse drag looks, WASD feeds the move vector
    /// (PlayerLocomotion walks and collides). FOV adapts to the aspect so a landscape phone sees about 95° across.
    /// </summary>
    public class PlayerRig : MonoBehaviour
    {
        public const float EyeHeight = 1.65f;
        private const string SensitivityKey = "monarkx_look_sensitivity";

        [Tooltip("Degrees per pixel on a 1080p phone; saved between sessions.")]
        public float lookSensitivity = LookMath.DefaultSensitivity;
        [Tooltip("Mouse degrees per pixel (laptop).")]
        public float mouseSensitivity = 0.15f;

        private Camera _cam;
        private float _yaw;
        private float _pitch = 5f;
        private float _aspect;

        public float Yaw => _yaw;

        public static PlayerRig Create(Camera cam)
        {
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = Color.black;
            var rig = cam.gameObject.AddComponent<PlayerRig>();
            rig._cam = cam;
            rig.lookSensitivity = PlayerPrefs.GetFloat(SensitivityKey, LookMath.DefaultSensitivity);
            rig._yaw = cam.transform.eulerAngles.y;
            cam.transform.SetPositionAndRotation(new Vector3(cam.transform.position.x, EyeHeight, cam.transform.position.z),
                Quaternion.Euler(rig._pitch, rig._yaw, 0f));
            return rig;
        }

        public void SetSensitivity(float degreesPerPixel)
        {
            lookSensitivity = Mathf.Clamp(degreesPerPixel, 0.03f, 0.6f);
            PlayerPrefs.SetFloat(SensitivityKey, lookSensitivity);
        }

        /// <summary>A finger dragged by (dx, dy) screen pixels on the look zone.</summary>
        public void Look(Vector2 deltaPx) =>
            LookMath.Apply(ref _yaw, ref _pitch, deltaPx.x, deltaPx.y, LookMath.DegreesPerPixel(lookSensitivity, Screen.dpi));

        /// <summary>WASD as a stick vector (x right, y forward), zero without a keyboard.</summary>
        public static Vector2 KeyboardMove
        {
            get
            {
                var kb = Keyboard.current;
                if (kb == null) return Vector2.zero;
                var v = Vector2.zero;
                if (kb.wKey.isPressed) v.y += 1f;
                if (kb.sKey.isPressed) v.y -= 1f;
                if (kb.aKey.isPressed) v.x -= 1f;
                if (kb.dKey.isPressed) v.x += 1f;
                return v.normalized;
            }
        }

        private void Update()
        {
            var mouse = Mouse.current;
            if (mouse != null && mouse.rightButton.isPressed)
            {
                var d = mouse.delta.ReadValue();
                LookMath.Apply(ref _yaw, ref _pitch, d.x, d.y, mouseSensitivity);
            }
            transform.rotation = Quaternion.Euler(_pitch, _yaw, 0f);

            if (_cam && !Mathf.Approximately(_cam.aspect, _aspect))
            {
                _aspect = _cam.aspect;
                // ~95° horizontal in landscape (genre standard), never under 60° vertical
                _cam.fieldOfView = Mathf.Max(60f, Camera.HorizontalToVerticalFieldOfView(95f, _aspect));
            }
        }
    }
}
