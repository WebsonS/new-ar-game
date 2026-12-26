using MonarkX.Core;
using MonarkX.UI;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Keeps the player inside the arena (and so inside their cleared space): past 1.3 m from the centre the screen
    /// darkens progressively and the System says "Return to the arena"; at 1.7 m it is nearly black.
    /// The director pauses the boss while OutOfBounds. Measured from the phone, not the debug avatar.
    /// </summary>
    public class ArenaBoundary : MonoBehaviour
    {
        public const float SoftRadius = 1.3f;
        public const float HardRadius = 1.7f;

        private Camera _cam;
        private Image _dark;
        private Text _label;
        private Vector3 _center;
        private bool _active;
        private bool _wasOut;
        private float _nextMessage;

        public bool OutOfBounds { get; private set; }
        /// <summary>Past HardRadius: screen almost black, the fight pauses until the player steps back.</summary>
        public bool PastHardLine { get; private set; }

        public static ArenaBoundary Create(Camera cam)
        {
            var canvas = UIFactory.CreateCanvas("BoundaryCanvas", 28); // above the HUD, below the System window
            var b = canvas.gameObject.AddComponent<ArenaBoundary>();
            b._cam = cam;
            b._dark = UIFactory.CreateImage(canvas.transform, "Dark", new Color(0f, 0f, 0f, 0f));
            UIFactory.Stretch(b._dark.rectTransform);
            b._label = UIFactory.Label(canvas.transform, "Return", "RETURN TO THE ARENA\n<size=34>Step back toward the glowing centre</size>",
                52, TextAnchor.MiddleCenter, new Color(1f, 0.8f, 0.4f, 0f));
            UIFactory.Stretch(b._label.rectTransform, 80);
            return b;
        }

        public void SetArena(Vector3 center)
        {
            _center = center;
            _active = true;
        }

        public void Clear()
        {
            _active = false;
            OutOfBounds = false;
            PastHardLine = false;
            Apply(0f);
        }

        private void Update()
        {
            if (!_active || !_cam) return;
            var d = _cam.transform.position - _center;
            d.y = 0f;
            float dist = d.magnitude;
            OutOfBounds = dist > SoftRadius;
            PastHardLine = dist > HardRadius - 0.05f;
            Apply(Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(SoftRadius, HardRadius, dist)));

            if (OutOfBounds && !_wasOut && Time.unscaledTime >= _nextMessage)
            {
                _nextMessage = Time.unscaledTime + 5f;
                EventBus.Publish(new SystemMessageEvent("Return to the arena.", 2.5f));
            }
            _wasOut = OutOfBounds;
        }

        private void Apply(float k)
        {
            _dark.color = new Color(0f, 0f, 0f, 0.93f * k);
            _label.color = new Color(1f, 0.8f, 0.4f, Mathf.Clamp01(k * 2f));
        }
    }
}
