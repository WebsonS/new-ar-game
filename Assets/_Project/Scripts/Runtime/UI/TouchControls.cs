using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// A round on-screen action button (ATTACK, BLOCK, DODGE). Reports press and release per finger, so it works while
    /// another thumb holds the stick or drags to look. Pressed: it shrinks a little and brightens. A dark wedge drains
    /// clockwise while its action is cooling down.
    /// </summary>
    public class ActionButton : MonoBehaviour, IPointerDownHandler, IPointerUpHandler
    {
        private Image _face, _cooldown;
        private Color _color;
        private int _pointer = int.MinValue;
        private Func<float> _cooldown01;

        public bool IsHeld => _pointer != int.MinValue;
        /// <summary>Tutorial: throb to draw the eye.</summary>
        public bool Pulsing { get; set; }
        public event Action Pressed;
        public event Action Released;

        /// <summary>Cooldown left as 0..1 (0 = ready); drawn as the dark wedge.</summary>
        public Func<float> Cooldown { set => _cooldown01 = value; }

        public static ActionButton Build(Transform parent, string name, string label, Color color, int fontSize)
        {
            var face = UIFactory.CreateImage(parent, name, new Color(color.r, color.g, color.b, 0.35f), true);
            face.sprite = UIFactory.Circle();
            var o = face.gameObject.AddComponent<Outline>();
            o.effectColor = new Color(color.r, color.g, color.b, 0.9f);
            o.effectDistance = new Vector2(3, -3);
            var b = face.gameObject.AddComponent<ActionButton>();
            b._face = face;
            b._color = color;

            b._cooldown = UIFactory.CreateImage(face.transform, "Cooldown", new Color(0f, 0f, 0f, 0.55f));
            b._cooldown.sprite = UIFactory.Circle();
            b._cooldown.type = Image.Type.Filled;
            b._cooldown.fillMethod = Image.FillMethod.Radial360;
            b._cooldown.fillOrigin = (int)Image.Origin360.Top;
            b._cooldown.fillClockwise = false;
            b._cooldown.fillAmount = 0f;
            UIFactory.Stretch(b._cooldown.rectTransform);

            var t = UIFactory.Label(face.transform, "Label", label, fontSize, TextAnchor.MiddleCenter, Color.white);
            t.fontStyle = FontStyle.Bold;
            t.gameObject.AddComponent<Shadow>().effectDistance = new Vector2(2, -2);
            UIFactory.Stretch(t.rectTransform);
            return b;
        }

        public void OnPointerDown(PointerEventData e)
        {
            if (IsHeld) return;
            _pointer = e.pointerId;
            Pressed?.Invoke();
        }

        public void OnPointerUp(PointerEventData e)
        {
            if (e.pointerId == _pointer) Release();
        }

        private void OnDisable() => Release();

        private void Release()
        {
            if (!IsHeld) return;
            _pointer = int.MinValue;
            Released?.Invoke();
        }

        private void Update()
        {
            float pulse = Pulsing ? 1f + 0.12f * Mathf.Abs(Mathf.Sin(Time.unscaledTime * 4f)) : 1f;
            transform.localScale = Vector3.one * ((IsHeld ? 0.9f : 1f) * pulse);
            _face.color = new Color(_color.r, _color.g, _color.b, IsHeld ? 0.75f : 0.35f);
            _cooldown.fillAmount = _cooldown01 != null ? Mathf.Clamp01(_cooldown01()) : 0f;
        }
    }

    /// <summary>
    /// Invisible full-screen layer under every HUD control: a finger that lands here (not on the stick zone or a button,
    /// which sit above it) turns the camera as it drags. Several fingers each drag on their own; the first one looks.
    /// A left mouse click that does not drag counts as a click (laptop punch).
    /// </summary>
    public class LookZone : MonoBehaviour, IPointerDownHandler, IDragHandler, IPointerUpHandler
    {
        private int _pointer = int.MinValue;
        private Vector2 _downAt;
        private bool _dragged;

        /// <summary>Screen-pixel finger travel this frame.</summary>
        public event Action<Vector2> Dragged;
        /// <summary>A mouse click that did not travel (laptop punch). Touch taps never click.</summary>
        public event Action Clicked;

        public static LookZone Build(Transform parent)
        {
            var img = UIFactory.CreateImage(parent, "LookZone", new Color(0f, 0f, 0f, 0f), true);
            UIFactory.Stretch(img.rectTransform);
            img.transform.SetAsFirstSibling(); // under everything else in the HUD
            return img.gameObject.AddComponent<LookZone>();
        }

        public void OnPointerDown(PointerEventData e)
        {
            if (_pointer != int.MinValue || e.button != PointerEventData.InputButton.Left) return; // the rig reads the right mouse button
            _pointer = e.pointerId;
            _downAt = e.position;
            _dragged = false;
        }

        public void OnDrag(PointerEventData e)
        {
            if (e.pointerId != _pointer || e.button != PointerEventData.InputButton.Left) return;
            if (!_dragged && (e.position - _downAt).magnitude > 8f) _dragged = true;
            Dragged?.Invoke(e.delta);
        }

        public void OnPointerUp(PointerEventData e)
        {
            if (e.pointerId != _pointer || e.button != PointerEventData.InputButton.Left) return;
            _pointer = int.MinValue;
            if (!_dragged && !IsTouch(e)) Clicked?.Invoke(); // touch: a tap on the world does nothing, ATTACK is a button
        }

        private static bool IsTouch(PointerEventData e) => e is ExtendedPointerEventData x && x.pointerType == UIPointerType.Touch;

        private void OnDisable() => _pointer = int.MinValue;
    }
}
