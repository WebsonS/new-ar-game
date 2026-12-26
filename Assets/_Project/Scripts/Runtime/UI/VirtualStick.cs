using MonarkX.Logic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Floating thumb stick in the bottom-left of the screen. Touching anywhere in its zone puts the base under the
    /// thumb; dragging up to Radius px gives a 0..1 move vector with a dead zone. The zone is a UI raycast target, so
    /// touches on it never become punches or blocks (GestureInput ignores presses that start over UI).
    /// </summary>
    public class VirtualStick : MonoBehaviour, IPointerDownHandler, IDragHandler, IPointerUpHandler
    {
        public const float Radius = 130f;   // canvas units (1080 × 1920 reference)
        public const float DeadZone = 0.18f;

        private RectTransform _zone, _base, _knob;
        private Vector2 _restPos;
        private int _pointer = int.MinValue;
        private CanvasGroup _group;

        public Vector2 Value { get; private set; }
        /// <summary>A thumb is on the stick right now.</summary>
        public bool IsHeld => _pointer != int.MinValue;

        public static VirtualStick Build(Transform parent)
        {
            var zoneImg = UIFactory.CreateImage(parent, "MoveStickZone", new Color(0f, 0f, 0f, 0f), true);
            var zone = zoneImg.rectTransform;
            zone.anchorMin = new Vector2(0f, 0f);
            zone.anchorMax = new Vector2(0.48f, 0.36f);
            zone.offsetMin = new Vector2(0f, 30f);
            zone.offsetMax = Vector2.zero;
            var s = zone.gameObject.AddComponent<VirtualStick>();
            s._zone = zone;
            s._group = zone.gameObject.AddComponent<CanvasGroup>();

            s._base = UIFactory.CreateImage(zone, "Base", new Color(0.45f, 0.85f, 1f, 0.16f)).rectTransform;
            s._base.anchorMin = s._base.anchorMax = new Vector2(0f, 0f);
            s._base.sizeDelta = Vector2.one * Radius * 2f;
            var o = s._base.gameObject.AddComponent<Outline>();
            o.effectColor = new Color(0.45f, 0.85f, 1f, 0.6f);
            o.effectDistance = new Vector2(3, -3);
            s._knob = UIFactory.CreateImage(s._base, "Knob", new Color(0.45f, 0.85f, 1f, 0.55f)).rectTransform;
            s._knob.anchorMin = s._knob.anchorMax = new Vector2(0.5f, 0.5f);
            s._knob.sizeDelta = Vector2.one * 110f;
            var label = UIFactory.Label(s._base, "Hint", "MOVE", 24, TextAnchor.MiddleCenter, new Color(1f, 1f, 1f, 0.5f));
            UIFactory.Place(label.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 1f), new Vector2(0f, -8f), new Vector2(200f, 34f));
            s._restPos = new Vector2(Radius + 70f, Radius + 60f);
            s.ResetStick();
            return s;
        }

        public void SetVisible(bool visible)
        {
            _group.alpha = visible ? 1f : 0f;
            _group.blocksRaycasts = visible;
            if (!visible) ResetStick();
        }

        public void OnPointerDown(PointerEventData e)
        {
            if (_pointer != int.MinValue) return;
            _pointer = e.pointerId;
            if (ToLocal(e, out var p)) _base.anchoredPosition = p;
            OnDrag(e);
        }

        public void OnDrag(PointerEventData e)
        {
            if (e.pointerId != _pointer || !ToLocal(e, out var p)) return;
            var d = Vector2.ClampMagnitude(p - _base.anchoredPosition, Radius);
            _knob.anchoredPosition = d;
            StickMath.Map(d.x, d.y, Radius, DeadZone, out var x, out var y);
            Value = new Vector2(x, y);
        }

        public void OnPointerUp(PointerEventData e)
        {
            if (e.pointerId == _pointer) ResetStick();
        }

        private void OnDisable() => ResetStick();

        private void ResetStick()
        {
            _pointer = int.MinValue;
            Value = Vector2.zero;
            if (_knob) _knob.anchoredPosition = Vector2.zero;
            if (_base) _base.anchoredPosition = _restPos;
        }

        /// <summary>Pointer → position relative to the zone's bottom-left corner (the base's anchor).</summary>
        private bool ToLocal(PointerEventData e, out Vector2 p)
        {
            p = default;
            if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(_zone, e.position, e.pressEventCamera, out var local)) return false;
            p = local - _zone.rect.min;
            return true;
        }
    }
}
