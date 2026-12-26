using System;
using System.Collections;
using System.Collections.Generic;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// The "System" messages: queued, typewriter text, optional button, unscaled time. Always shown in one band
    /// (ScreenLayout.Message: above the control hints and the stick, below the crosshair) so they never cover the HP,
    /// stamina, level, quest or boss bars or any button. The panel grows to fit its text (shrinking the font if needed)
    /// and lets touches through to the game unless it shows a button.
    /// </summary>
    public class SystemWindow : MonoBehaviour
    {
        private class Request
        {
            public string Text;
            public string ButtonLabel;
            public float Hold;
            public bool Done;
        }

        public float charsPerSecond = 45f;

        private readonly Queue<Request> _queue = new Queue<Request>();
        private CanvasGroup _group;
        private Text _body;
        private Button _actionButton;
        private AudioHub _audio;
        private bool _skipTyping;
        private bool _advance;
        private bool _typing;
        private bool _buttonPressed;

        public bool IsBusy => _queue.Count > 0 || _typing;

        private const int BodyFont = 32;
        private const float HeaderHeight = 38f;
        private RectTransform _canvas;
        private Vector2 _laidOutFor;
        private string _fitted = "";

        public static SystemWindow Build(Transform canvasRoot, AudioHub audio)
        {
            var panel = UIFactory.Panel(canvasRoot, "SystemWindow", UIFactory.PanelDark, false);
            var w = panel.gameObject.AddComponent<SystemWindow>();
            w._canvas = (RectTransform)canvasRoot;
            w._audio = audio;
            w._group = panel.gameObject.AddComponent<CanvasGroup>();
            w._group.alpha = 0f;
            w._group.blocksRaycasts = false;

            var header = UIFactory.Label(panel.transform, "Header", "SYSTEM", 22, TextAnchor.UpperLeft, UIFactory.SystemBlue);
            UIFactory.Place(header.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(20, -8), new Vector2(300, 28));

            w._body = UIFactory.Label(panel.transform, "Body", "", BodyFont, TextAnchor.UpperLeft, Color.white);
            var brt = w._body.rectTransform;
            brt.anchorMin = Vector2.zero;
            brt.anchorMax = Vector2.one;
            brt.offsetMin = new Vector2(20, 12);
            brt.offsetMax = new Vector2(-20, -HeaderHeight);

            w._actionButton = UIFactory.CreateButton(panel.transform, "Action", "OK", () => w._buttonPressed = true, 32);
            UIFactory.Place((RectTransform)w._actionButton.transform, new Vector2(1, 0), new Vector2(1, 0),
                new Vector2(-16, 12), new Vector2(240, 64));
            w._actionButton.gameObject.SetActive(false);
            w.Fit("");

            w.StartCoroutine(w.Pump());
            return w;
        }

        private void OnEnable() => EventBus.Subscribe<SystemMessageEvent>(OnMessage);
        private void OnDisable() => EventBus.Unsubscribe<SystemMessageEvent>(OnMessage);

        private void OnMessage(SystemMessageEvent e) => Enqueue(e.Text, e.HoldSeconds);

        public void Enqueue(string text, float holdSeconds = 0f)
        {
            if (string.IsNullOrEmpty(text)) return;
            _queue.Enqueue(new Request { Text = text, Hold = holdSeconds });
        }

        /// <summary>Queues a message and waits until it has been shown (and its button pressed, if any).</summary>
        public IEnumerator ShowAndWait(string text, string buttonLabel = null, float holdSeconds = 0f)
        {
            var r = new Request { Text = text, ButtonLabel = buttonLabel, Hold = holdSeconds };
            _queue.Enqueue(r);
            while (!r.Done) yield return null;
        }

        public void ClearQueue()
        {
            foreach (var r in _queue) r.Done = true;
            _queue.Clear();
        }

        private void Update()
        {
            if (_canvas && (_canvas.rect.size - _laidOutFor).sqrMagnitude > 1f) Fit(_fitted);
        }

        /// <summary>Places the panel in the message band and sizes it to the text: smaller font before it ever outgrows the band.</summary>
        private void Fit(string text)
        {
            _fitted = text;
            var c = _canvas ? _canvas.rect.size : new Vector2(1080f, 1920f);
            _laidOutFor = c;
            var band = ScreenLayout.Message(c);
            var rt = (RectTransform)transform;
            bool button = _actionButton && _actionButton.gameObject.activeSelf;
            float extra = HeaderHeight + 12f + (button ? 76f : 0f);
            _body.rectTransform.offsetMin = new Vector2(20f, button ? 88f : 12f);
            float height = band.height;
            for (int size = BodyFont; size >= 22; size -= 4)
            {
                _body.fontSize = size;
                ScreenLayout.Apply(rt, new Rect(band.x, band.y, band.width, band.height)); // full width first, so the text wraps correctly
                _body.text = text;
                height = Mathf.Min(band.height, _body.preferredHeight + extra);
                if (_body.preferredHeight + extra <= band.height) break;
            }
            ScreenLayout.Apply(rt, new Rect(band.x, band.y, band.width, Mathf.Max(70f, height)));
        }

        private IEnumerator Pump()
        {
            while (true)
            {
                if (_queue.Count == 0)
                {
                    yield return Fade(0f, 0.25f);
                    while (_queue.Count == 0) yield return null;
                }

                var r = _queue.Dequeue();
                if (r.Done) continue;
                bool hasButton = !string.IsNullOrEmpty(r.ButtonLabel);
                _actionButton.gameObject.SetActive(hasButton);
                if (hasButton) UIFactory.SetButtonLabel(_actionButton, r.ButtonLabel);
                Fit(r.Text);
                _body.text = "";
                _group.blocksRaycasts = hasButton; // otherwise the band never eats a punch, a block or the stick
                yield return Fade(1f, 0.15f);
                if (_audio) _audio.Play(Sfx.SystemChime, 0.6f);

                // Typewriter (skips over rich-text tags so they never show half-written).
                _typing = true;
                _skipTyping = false;
                _advance = false;
                string full = r.Text;
                float delay = 1f / Mathf.Max(1f, charsPerSecond);
                int i = 0;
                while (i < full.Length && !_skipTyping)
                {
                    if (full[i] == '<')
                    {
                        int close = full.IndexOf('>', i);
                        i = close >= 0 ? close + 1 : i + 1;
                    }
                    else i++;
                    _body.text = CloseOpenTags(full.Substring(0, i));
                    yield return new WaitForSecondsRealtime(delay);
                }
                _body.text = full;
                _typing = false;

                if (hasButton)
                {
                    _buttonPressed = false;
                    while (!_buttonPressed) yield return null;
                    _actionButton.gameObject.SetActive(false);
                }
                else
                {
                    float hold = r.Hold > 0f ? r.Hold : Mathf.Clamp(1.4f + full.Length * 0.03f, 1.8f, 6f);
                    if (_queue.Count > 0) hold *= 0.75f;
                    float end = Time.unscaledTime + hold;
                    _advance = false;
                    while (Time.unscaledTime < end && !_advance) yield return null;
                }

                r.Done = true;
                _group.blocksRaycasts = false;
            }
        }

        private IEnumerator Fade(float target, float duration)
        {
            float start = _group.alpha;
            float t = 0f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                _group.alpha = Mathf.Lerp(start, target, t / duration);
                yield return null;
            }
            _group.alpha = target;
        }
    
        /// <summary>Legacy UI Text prints rich-text tags literally when they are unbalanced, so while typing
        /// we append the closing tags for every tag that is still open in the visible prefix.</summary>
        private static string CloseOpenTags(string prefix)
        {
            var open = new System.Collections.Generic.List<string>();
            int i = 0;
            while ((i = prefix.IndexOf('<', i)) >= 0)
            {
                int close = prefix.IndexOf('>', i);
                if (close < 0) break;
                string tag = prefix.Substring(i + 1, close - i - 1);
                if (tag.StartsWith("/"))
                {
                    if (open.Count > 0) open.RemoveAt(open.Count - 1);
                }
                else
                {
                    int cut = tag.IndexOfAny(new[] { '=', ' ' });
                    open.Add(cut >= 0 ? tag.Substring(0, cut) : tag);
                }
                i = close + 1;
            }
            if (open.Count == 0) return prefix;
            var sb = new System.Text.StringBuilder(prefix);
            for (int k = open.Count - 1; k >= 0; k--) sb.Append("</").Append(open[k]).Append('>');
            return sb.ToString();
        }
    }
}
