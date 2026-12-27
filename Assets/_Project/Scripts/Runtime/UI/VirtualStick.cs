using MonarkX.Logic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Floating thumb stick: touching anywhere in its zone (ScreenLayout.StickZone, the lower-left 45 % of the screen)
    /// puts the base under the thumb; dragging up to Radius gives a 0..1 move vector with a dead zone. Releasing sends it
    /// back to its rest spot. The zone sits above the look layer, so a thumb here never turns the camera.
    /// </summary>
    public class VirtualStick : MonoBehaviour, IPointerDownHandler, IDragHandler, IPointerUpHandler
    {
        public const float Radius = 110f;   // canvas units (1920 × 1080 reference)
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
            var zone = zoneImg.rectTransform; // placed by HudView from ScreenLayout.StickZone
            var s = zone.gameObject.AddComponent<VirtualStick>();
            s._zone = zone;
            s._group = zone.gameObject.AddComponent<CanvasGroup>();

            s._base = UIFactory.CreateImage(zone, "Base", new Color(0.45f, 0.85f, 1f, 0.16f)).rectTransform;
            s._base.anchorMin = s._base.anchorMax = new Vector2(0f, 0f);
            s._base.sizeDelta = Vector2.one * Radius * 2f;
            s._base.GetComponent<Image>().sprite = UIFactory.Circle();
            var o = s._base.gameObject.AddComponent<Outline>();
            o.effectColor = new Color(0.45f, 0.85f, 1f, 0.6f);
            o.effectDistance = new Vector2(3, -3);
            s._knob = UIFactory.CreateImage(s._base, "Knob", new Color(0.45f, 0.85f, 1f, 0.55f)).rectTransform;
            s._knob.anchorMin = s._knob.anchorMax = new Vector2(0.5f, 0.5f);
            s._knob.sizeDelta = Vector2.one * 90f;
            s._knob.GetComponent<Image>().sprite = UIFactory.Circle();
            var label = UIFactory.Label(s._base, "Hint", "MOVE", 24, TextAnchor.MiddleCenter, new Color(1f, 1f, 1f, 0.5f));
            UIFactory.Place(label.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 1f), new Vector2(0f, -8f), new Vector2(200f, 34f));
            s._restPos = ScreenLayout.StickBase(Vector2.zero).center; // the zone starts at the canvas corner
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
