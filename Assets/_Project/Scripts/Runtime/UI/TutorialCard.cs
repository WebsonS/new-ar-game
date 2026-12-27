using System;
using System.Collections;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// The tutorial's big card (ScreenLayout.TutorialCard): an animated icon drawn from UI shapes (a finger that taps,
    /// a stick that moves, a finger that drags…), at most six big words, a gold arrow from the card toward the real
    /// control, progress dots, and a big green check when a step is done. A small SKIP appears if a step takes too long.
    /// </summary>
    public class TutorialCard : MonoBehaviour
    {
        private RectTransform _canvas, _icon, _arrow;
        private Vector2? _target;
        private CanvasGroup _group;
        private Text _words, _dots;
        private Image _ring, _knob, _box, _bar1, _bar2, _checkDisc, _checkA, _checkB;
        private Button _skip;
        private TutorialStep _step = TutorialStep.Done;
        private Vector2 _laidOutFor;
        private float _shownAt;

        public event Action SkipPressed;

        public static TutorialCard Build(Transform canvasRoot)
        {
            var panel = UIFactory.Panel(canvasRoot, "TutorialCard", new Color(0.02f, 0.05f, 0.1f, 0.85f), false);
            var card = panel.gameObject.AddComponent<TutorialCard>();
            card._canvas = (RectTransform)canvasRoot;
            card._group = panel.gameObject.AddComponent<CanvasGroup>();
            card._group.alpha = 0f;
            card._group.blocksRaycasts = false;

            card._icon = UIFactory.Rect("Icon", panel.transform);
            card._icon.anchorMin = new Vector2(0f, 0f);
            card._icon.anchorMax = new Vector2(0f, 1f);
            card._icon.pivot = new Vector2(0f, 0.5f);
            card._ring = Shape(card._icon, "Ring", new Color(0.45f, 0.85f, 1f, 0.35f), true);
            card._ring.type = Image.Type.Filled;
            card._ring.fillMethod = Image.FillMethod.Radial360;
            card._box = Shape(card._icon, "Box", new Color(1f, 1f, 1f, 0.9f), false);
            card._bar1 = Shape(card._icon, "Bar1", UIFactory.SystemBlue, false);
            card._bar2 = Shape(card._icon, "Bar2", UIFactory.SystemBlue, false);
            card._knob = Shape(card._icon, "Knob", Color.white, true);
            card._checkDisc = Shape(card._icon, "CheckDisc", new Color(0.2f, 0.8f, 0.35f), true);
            card._checkA = Shape(card._checkDisc.rectTransform, "CheckA", Color.white, false);
            card._checkB = Shape(card._checkDisc.rectTransform, "CheckB", Color.white, false);

            card._words = UIFactory.Label(panel.transform, "Words", "", 56, TextAnchor.MiddleLeft, Color.white);
            card._words.fontStyle = FontStyle.Bold;
            card._words.resizeTextForBestFit = true;
            card._words.resizeTextMinSize = 30;
            card._words.resizeTextMaxSize = 60;
            card._words.verticalOverflow = VerticalWrapMode.Truncate;
            card._words.gameObject.AddComponent<Shadow>().effectDistance = new Vector2(3, -3);
            card._dots = UIFactory.Label(panel.transform, "Dots", "", 40, TextAnchor.LowerLeft, new Color(1f, 0.85f, 0.4f));

            card._arrow = UIFactory.Rect("Arrow", panel.transform); // local +Y points at the control
            card._arrow.anchorMin = card._arrow.anchorMax = Vector2.zero;
            var shaft = UIFactory.CreateImage(card._arrow, "Shaft", UIIcons.Gold);
            UIFactory.Place(shaft.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0f), Vector2.zero, new Vector2(16f, 70f));
            var head = UIFactory.CreateImage(card._arrow, "Head", UIIcons.Gold);
            UIFactory.Place(head.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 72f), new Vector2(38f, 38f));
            head.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            card._arrow.gameObject.SetActive(false);

            card._skip = UIFactory.CreateButton(panel.transform, "Skip", "SKIP", () => card.SkipPressed?.Invoke(), 24);
            UIFactory.Place((RectTransform)card._skip.transform, new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-10f, -10f), new Vector2(110f, 50f));
            card._skip.gameObject.SetActive(false);
            card.Layout();
            return card;
        }

        private static Image Shape(Transform parent, string name, Color color, bool round)
        {
            var img = UIFactory.CreateImage(parent, name, color);
            if (round) img.sprite = UIFactory.Circle();
            var rt = img.rectTransform;
            rt.anchorMin = rt.anchorMax = rt.pivot = new Vector2(0.5f, 0.5f);
            return img;
        }

        private void Layout()
        {
            var c = _canvas ? _canvas.rect.size : new Vector2(1920f, 1080f);
            _laidOutFor = c;
            var r = ScreenLayout.TutorialCard(c);
            ScreenLayout.Apply((RectTransform)transform, r);
            float icon = r.height - 32f;
            _icon.anchoredPosition = new Vector2(16f, 0f);
            _icon.sizeDelta = new Vector2(icon, -32f); // stretched vertically, 16 px inset top and bottom
            var w = _words.rectTransform;
            w.anchorMin = Vector2.zero;
            w.anchorMax = Vector2.one;
            w.offsetMin = new Vector2(icon + 40f, r.height * 0.28f);
            w.offsetMax = new Vector2(-130f, -10f);
            var d = _dots.rectTransform;
            d.anchorMin = Vector2.zero;
            d.anchorMax = new Vector2(1f, 0f);
            d.pivot = new Vector2(0f, 0f);
            d.offsetMin = new Vector2(icon + 40f, 10f);
            d.offsetMax = new Vector2(-20f, r.height * 0.3f);
        }

        /// <summary>Shows a step: its words, its animated icon, and an arrow toward <paramref name="target"/> (canvas units).</summary>
        public void Show(TutorialStep step, string words, Vector2? target = null)
        {
            _step = step;
            _target = target;
            _arrow.gameObject.SetActive(target.HasValue);
            _words.text = words;
            _dots.text = "";
            _shownAt = Time.unscaledTime;
            _skip.gameObject.SetActive(false);
            _checkDisc.gameObject.SetActive(false);
            _group.alpha = 1f;
            _group.blocksRaycasts = false;
        }

        /// <summary>Progress within a step (e.g. 2 of 3 punches) as big dots.</summary>
        public void SetProgress(int done, int needed)
        {
            if (needed <= 1) { _dots.text = ""; return; }
            var sb = new System.Text.StringBuilder();
            for (int i = 0; i < needed; i++) sb.Append(i < done ? "● " : "○ ");
            _dots.text = sb.ToString();
        }

        /// <summary>The big green check, held for a moment.</summary>
        public IEnumerator Check()
        {
            _checkDisc.gameObject.SetActive(true);
            _skip.gameObject.SetActive(false);
            float t = 0f;
            while (t < 0.9f)
            {
                t += Time.unscaledDeltaTime;
                _checkDisc.rectTransform.localScale = Vector3.one * Mathf.Min(1f, 0.4f + t * 3f);
                yield return null;
            }
        }

        public void Hide()
        {
            _step = TutorialStep.Done;
            _arrow.gameObject.SetActive(false);
            _group.alpha = 0f;
            _group.blocksRaycasts = false;
        }

        private void Update()
        {
            if (_canvas && (_canvas.rect.size - _laidOutFor).sqrMagnitude > 1f) Layout();
            if (_step == TutorialStep.Done) return;
            if (!_skip.gameObject.activeSelf && !_checkDisc.gameObject.activeSelf && Time.unscaledTime - _shownAt > 25f)
            {
                _skip.gameObject.SetActive(true); // a step that just won't happen must never trap the player
                _group.blocksRaycasts = true;
            }
            Animate(Time.unscaledTime);
            PointArrow(Time.unscaledTime);
        }

        /// <summary>The arrow leaves the card's bottom edge toward the control and bobs along that line.</summary>
        private void PointArrow(float t)
        {
            if (!_target.HasValue) return;
            var r = ((RectTransform)transform).rect;
            var card = (Vector2)((RectTransform)transform).anchoredPosition; // bottom-left corner (ScreenLayout.Apply pivot)
            var from = card + new Vector2(r.width * 0.5f, 0f);
            var dir = _target.Value - from;
            if (dir.sqrMagnitude < 1f) return;
            dir.Normalize();
            _arrow.anchoredPosition = new Vector2(r.width * 0.5f, 0f) + dir * (20f + 14f * Mathf.Abs(Mathf.Sin(t * 4f)));
            _arrow.localRotation = Quaternion.Euler(0f, 0f, Mathf.Atan2(dir.y, dir.x) * Mathf.Rad2Deg - 90f);
        }

        /// <summary>Each step's icon, drawn from a ring, a knob, a box and two bars.</summary>
        private void Animate(float t)
        {
            float s = _icon.rect.height; // icon square side
            void Put(Graphic g, bool on, float x = 0f, float y = 0f, float w = 0f, float h = 0f, float rot = 0f)
            {
                g.gameObject.SetActive(on);
                if (!on) return;
                var rt = g.rectTransform;
                rt.anchoredPosition = new Vector2(x * s, y * s);
                rt.sizeDelta = new Vector2(w * s, h * s);
                rt.localRotation = Quaternion.Euler(0f, 0f, rot);
            }
            _ring.fillAmount = 1f;
            _ring.color = new Color(0.45f, 0.85f, 1f, 0.35f);
            _knob.color = Color.white;
            _box.color = new Color(1f, 1f, 1f, 0.9f);
            switch (_step)
            {
                case TutorialStep.Move: // a stick whose knob walks in a slow circle
                {
                    float a = t * 2f;
                    Put(_ring, true, 0f, 0f, 0.9f, 0.9f);
                    Put(_knob, true, Mathf.Cos(a) * 0.22f, Mathf.Sin(a) * 0.22f, 0.38f, 0.38f);
                    Put(_box, false); Put(_bar1, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Look: // a fingertip dragging left and right along a track
                {
                    float x = Mathf.Sin(t * 1.6f) * 0.3f;
                    Put(_bar1, true, 0f, -0.05f, 0.8f, 0.05f);
                    Put(_knob, true, x, -0.05f, 0.3f, 0.3f);
                    Put(_ring, true, x, -0.05f, 0.42f, 0.42f);
                    Put(_box, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Punch: // a finger tapping: it presses in and a ring pops out
                {
                    float k = Mathf.Repeat(t * 1.5f, 1f);
                    Put(_ring, true, 0f, 0f, 0.4f + 0.5f * k, 0.4f + 0.5f * k);
                    _ring.color = new Color(1f, 0.5f, 0.3f, 0.6f * (1f - k));
                    float press = k < 0.15f ? 0.8f : 1f;
                    Put(_knob, true, 0f, 0f, 0.36f * press, 0.36f * press);
                    Put(_box, false); Put(_bar1, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Block: // a finger held down while a ring fills around it
                {
                    Put(_ring, true, 0f, 0f, 0.85f, 0.85f);
                    _ring.fillAmount = Mathf.Repeat(t * 0.6f, 1f);
                    _ring.color = new Color(0.45f, 0.85f, 1f, 0.8f);
                    Put(_knob, true, 0f, 0f, 0.36f, 0.36f);
                    Put(_box, false); Put(_bar1, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Dodge: // a red danger spot; the player-dot hops out of it to the side
                {
                    float k = Mathf.SmoothStep(0f, 1f, Mathf.PingPong(t * 0.8f, 1f));
                    Put(_ring, true, -0.12f, -0.1f, 0.6f, 0.6f);
                    _ring.color = new Color(1f, 0.2f, 0.12f, 0.75f);
                    Put(_knob, true, -0.12f + 0.38f * k, -0.1f, 0.24f, 0.24f);
                    Put(_bar1, true, 0.25f, 0.3f, 0.3f, 0.06f);
                    Put(_box, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Potion: // a red bottle (the gold arrow points at the POTION button)
                {
                    Put(_knob, true, 0f, -0.08f, 0.46f, 0.46f);
                    _knob.color = new Color(0.95f, 0.25f, 0.3f);
                    Put(_box, true, 0f, 0.2f, 0.14f, 0.2f);
                    _box.color = new Color(0.85f, 0.85f, 0.9f);
                    Put(_ring, false); Put(_bar1, false); Put(_bar2, false);
                    break;
                }
                case TutorialStep.Goal: // a big arrow pointing ahead, pulsing
                {
                    float p = 1f + 0.1f * Mathf.Sin(t * 4f);
                    Put(_bar1, true, 0f, -0.12f * p, 0.12f, 0.5f);
                    Put(_bar2, true, 0f, 0.2f * p, 0.32f, 0.32f, 45f);
                    Put(_ring, false); Put(_knob, false); Put(_box, false);
                    break;
                }
            }
            // the check: a green disc with a tick made of two bars
            var disc = _checkDisc.rectTransform;
            disc.anchoredPosition = Vector2.zero;
            disc.sizeDelta = new Vector2(0.9f * s, 0.9f * s);
            var a1 = _checkA.rectTransform;
            a1.anchoredPosition = new Vector2(-0.12f * s, -0.06f * s);
            a1.sizeDelta = new Vector2(0.09f * s, 0.3f * s);
            a1.localRotation = Quaternion.Euler(0f, 0f, 40f);
            var b1 = _checkB.rectTransform;
            b1.anchoredPosition = new Vector2(0.08f * s, 0.04f * s);
            b1.sizeDelta = new Vector2(0.09f * s, 0.55f * s);
            b1.localRotation = Quaternion.Euler(0f, 0f, -35f);
            _checkDisc.transform.SetAsLastSibling();
        }
    }
}
