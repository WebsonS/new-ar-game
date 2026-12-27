using MonarkX.Core;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The player's first-person camera on every platform: eyes 1.65 m above the floor, yaw/pitch owned here.
    /// Touch: the right-side drag zone calls Look. Laptop: right mouse drag looks, WASD feeds the move vector
    /// (PlayerLocomotion walks and collides). FOV adapts to the aspect so a landscape phone sees about 95° across.
    /// Never oblivious to an attacker: when one starts (or lands) an attack more than 30° off the view, the view swings to it
    /// over 0.25 s, unless the player is dragging the look control right then; an attacker off screen gets a red edge arrow.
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
        private float _lastLook = -10f;
        private float _turnT = FaceRules.TurnSeconds, _turnFromYaw, _turnYaw, _turnFromPitch, _turnToPitch;
        private Vector3 _threat;
        private float _threatUntil, _arrowFrom;
        private const float ThreatSeconds = 2f;
        private const float HalfView = 45f; // ~95° across in landscape: beyond this the attacker is off screen

        public float Yaw => _yaw;

        /// <summary>Every frame: (show, signed yaw to the latest attacker, + = right). The HUD draws a red edge arrow.</summary>
        public System.Action<bool, float> Threat;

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
            AddLantern(cam.transform);
            return rig;
        }

        /// <summary>A soft spot from just above the eyes, so whatever stands in front of the player (a boss at punching
        /// distance filled the view as a dark mass) shows its shape. Skips the arms' layer; no shadows (mobile).</summary>
        private static void AddLantern(Transform cam)
        {
            var go = new GameObject("Lantern");
            go.transform.SetParent(cam, false);
            go.transform.localPosition = new Vector3(0f, 0.35f, -0.3f);
            var l = go.AddComponent<Light>();
            l.type = LightType.Spot;
            l.spotAngle = 75f;
            l.range = 9f;
            l.intensity = 2.2f;
            l.color = new Color(1f, 0.93f, 0.82f);
            l.shadows = LightShadows.None;
            l.renderMode = LightRenderMode.ForcePixel;
            l.cullingMask = ~(1 << FirstPersonHands.Layer);
        }

        public void SetSensitivity(float degreesPerPixel)
        {
            lookSensitivity = Mathf.Clamp(degreesPerPixel, 0.03f, 0.6f);
            PlayerPrefs.SetFloat(SensitivityKey, lookSensitivity);
        }

        /// <summary>A finger dragged by (dx, dy) screen pixels on the look zone.</summary>
        public void Look(Vector2 deltaPx)
        {
            _lastLook = Time.unscaledTime;
            _turnT = FaceRules.TurnSeconds; // the thumb wins over an automatic swing
            LookMath.Apply(ref _yaw, ref _pitch, deltaPx.x, deltaPx.y, LookMath.DegreesPerPixel(lookSensitivity, Screen.dpi));
        }

        private bool Dragging => Time.unscaledTime - _lastLook < FaceRules.DragGrace ||
                                 (Mouse.current != null && Mouse.current.rightButton.isPressed);

        private void OnEnable() => EventBus.Subscribe<AttackStartedEvent>(OnAttacked);
        private void OnDisable() => EventBus.Unsubscribe<AttackStartedEvent>(OnAttacked);

        private void OnAttacked(AttackStartedEvent e)
        {
            _threat = e.Position;
            _threatUntil = Time.time + ThreatSeconds;
            var eye = transform.position;
            float dx = e.Position.x - eye.x, dz = e.Position.z - eye.z;
            float delta = FaceRules.YawDelta(_yaw, dx, dz);
            bool dragging = Dragging;
            _arrowFrom = dragging ? FaceRules.TurnFrom : HalfView; // held back by the thumb: the arrow shows it instead
            if (!FaceRules.ShouldTurn(delta, dragging)) return;
            _turnFromYaw = _yaw;
            _turnYaw = delta;
            _turnFromPitch = _pitch;
            _turnToPitch = Mathf.Lerp(_pitch, FaceRules.PitchTo(eye.y, e.ChestY, Mathf.Sqrt(dx * dx + dz * dz)), FaceRules.PitchShare);
            _turnT = 0f;
        }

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
                if (d.sqrMagnitude > 0f) _turnT = FaceRules.TurnSeconds;
            }
            if (_turnT < FaceRules.TurnSeconds)
            {
                _turnT += Time.deltaTime;
                float k = FaceRules.Progress(_turnT);
                _yaw = (_turnFromYaw + _turnYaw * k) % 360f;
                _pitch = Mathf.Lerp(_turnFromPitch, _turnToPitch, k);
            }
            transform.rotation = Quaternion.Euler(_pitch, _yaw, 0f);

            if (Threat != null)
            {
                var p = transform.position;
                float toThreat = FaceRules.YawDelta(_yaw, _threat.x - p.x, _threat.z - p.z);
                Threat(Time.time < _threatUntil && Mathf.Abs(toThreat) > _arrowFrom, toThreat);
            }

            if (_cam && !Mathf.Approximately(_cam.aspect, _aspect))
            {
                _aspect = _cam.aspect;
                // ~95° horizontal in landscape (genre standard), 60–80° vertical (a tall window must not fish-eye)
                _cam.fieldOfView = Mathf.Clamp(Camera.HorizontalToVerticalFieldOfView(95f, _aspect), 60f, 80f);
            }
        }
    }
}
