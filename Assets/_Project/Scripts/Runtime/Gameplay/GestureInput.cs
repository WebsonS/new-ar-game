using System;
using System.Collections.Generic;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Single-finger gestures from touch (or left mouse in the Editor): tap, hold (start/end), swipe.
    /// Presses that begin over UI (buttons, the move stick) are ignored; other fingers keep working meanwhile.
    /// A skill swipe must be deliberate (SwipeGate): a fast flick on the right half, never while the stick is held.
    /// The mouse never swipes: dragging it looks around (EditorFallbackRig), and Q is the skill key.
    /// </summary>
    public class GestureInput : MonoBehaviour
    {
        public float holdSeconds = 0.25f;

        public event Action<Vector2> Tapped;
        public event Action<Vector2> Swiped; // delta in pixels
        public event Action HoldStarted;
        public event Action HoldEnded;

        /// <summary>True while a thumb is on the move stick (set by the bootstrap).</summary>
        public Func<bool> StickHeld;

        private const float MouseTapMaxMove = 8f; // pixels: more is a look-around drag

        private static readonly List<RaycastResult> UiHits = new List<RaycastResult>();

        private bool _down;
        private bool _ignore;
        private bool _holding;
        private Vector2 _start;
        private Vector2 _last;
        private float _startTime;
        private int _touchId; // 0 = not following a finger
        private bool _fromTouch, _stickAtStart;

        private float Dpi => Screen.dpi > 0 ? Screen.dpi : 160f;
        private float TapMaxMove => Dpi * 0.12f;
        private float TapMax => _fromTouch ? TapMaxMove * 2f : MouseTapMaxMove;

        private void OnDisable()
        {
            if (_holding) HoldEnded?.Invoke();
            _holding = false;
            _down = false;
            _touchId = 0;
        }

        private void Update()
        {
            // Follow one finger that did not start on UI (the move stick is UI), so a thumb on the stick and a
            // finger tapping elsewhere work at the same time.
            bool pressed = false;
            Vector2 pos = default;
            var ts = Touchscreen.current;
            if (ts != null && (_touchId != 0 || AnyTouchPressed(ts)))
            {
                if (_touchId == 0)
                {
                    foreach (var t in ts.touches)
                    {
                        if (!t.press.wasPressedThisFrame || IsOverUI(t.position.ReadValue())) continue;
                        _touchId = t.touchId.ReadValue();
                        break;
                    }
                }
                foreach (var t in ts.touches)
                {
                    if (_touchId == 0 || t.touchId.ReadValue() != _touchId || !t.press.isPressed) continue;
                    pressed = true;
                    pos = t.position.ReadValue();
                }
                if (!pressed) _touchId = 0;
            }
            else if (Mouse.current != null && Mouse.current.leftButton.isPressed)
            {
                pressed = true;
                pos = Mouse.current.position.ReadValue();
            }
            bool touch = _touchId != 0;

            float now = Time.unscaledTime;
            if (pressed && !_down)
            {
                _down = true;
                _start = _last = pos;
                _startTime = now;
                _holding = false;
                _fromTouch = touch;
                _stickAtStart = StickHeld != null && StickHeld();
                _ignore = IsOverUI(pos);
            }
            else if (pressed)
            {
                _last = pos;
                if (!_ignore && !_holding && now - _startTime >= holdSeconds && (pos - _start).magnitude < TapMax)
                {
                    _holding = true;
                    HoldStarted?.Invoke();
                }
            }
            else if (_down)
            {
                _down = false;
                if (_ignore) return;
                if (_holding)
                {
                    _holding = false;
                    HoldEnded?.Invoke();
                    return;
                }
                var delta = _last - _start;
                bool stick = _stickAtStart || (StickHeld != null && StickHeld());
                if (SwipeGate.IsSkillSwipe(_fromTouch, stick, _start.x, Screen.width, delta.magnitude, Dpi, now - _startTime))
                    Swiped?.Invoke(delta);
                else if (delta.magnitude <= TapMax) Tapped?.Invoke(_last);
            }
        }

        private static bool AnyTouchPressed(Touchscreen ts)
        {
            foreach (var t in ts.touches)
                if (t.press.isPressed) return true;
            return false;
        }

        private static bool IsOverUI(Vector2 screenPos)
        {
            var es = EventSystem.current;
            if (es == null) return false;
            var data = new PointerEventData(es) { position = screenPos };
            UiHits.Clear();
            es.RaycastAll(data, UiHits);
            return UiHits.Count > 0;
        }
    }
}
