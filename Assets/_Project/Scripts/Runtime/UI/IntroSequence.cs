using System;
using System.Collections;
using MonarkX.Audio;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Cinematic waking up (about 8 s): black → heartbeat and breathing → red light through closed eyelids →
    /// heavy half-blinks through a soft almond-shaped eye opening with eyelash fringe → heavy blur that swims in and
    /// out (double vision) → focus. The eye shape is a runtime texture; its height animates the lids.
    /// Blur = URP Gaussian DoF (IntroBlur) plus a dark haze fallback. No flashing (every pulse is under 1.5 Hz).
    /// </summary>
    public class IntroSequence : MonoBehaviour
    {
        private static readonly Color LidDark = new Color(0.012f, 0.004f, 0.004f);
        private static readonly Color LidLit = new Color(0.34f, 0.055f, 0.035f); // daylight through skin

        private RectTransform _root;
        private RawImage _mask;
        private Image _top, _bottom, _haze, _black;
        private Text _dreamText;
        private Texture2D _maskTex;
        private AudioHub _audio;
        private Camera _camera;
        private IntroBlur _blur;
        private float _warmth;
        private float _lidAlpha = 1f;

        public static IntroSequence Build(Transform canvasRoot, AudioHub audio, Camera cam)
        {
            var root = UIFactory.Rect("Intro", canvasRoot);
            UIFactory.Stretch(root);
            var seq = root.gameObject.AddComponent<IntroSequence>();
            seq._root = root;
            seq._audio = audio;
            seq._camera = cam;
            root.gameObject.AddComponent<CanvasGroup>().blocksRaycasts = true;

            seq._haze = UIFactory.CreateImage(root, "Haze", new Color(0.03f, 0.02f, 0.03f, 0f));
            UIFactory.Stretch(seq._haze.rectTransform);

            seq._maskTex = BuildEyeMask(512, 256);
            seq._mask = new GameObject("EyeOpening", typeof(RectTransform), typeof(RawImage)).GetComponent<RawImage>();
            seq._mask.transform.SetParent(root, false);
            seq._mask.texture = seq._maskTex;
            seq._mask.raycastTarget = false;
            seq._top = UIFactory.CreateImage(root, "UpperLid", LidDark);
            seq._bottom = UIFactory.CreateImage(root, "LowerLid", LidDark);
            seq.SetOpen(0f);

            seq._black = UIFactory.CreateImage(root, "Black", Color.black, true);
            UIFactory.Stretch(seq._black.rectTransform);

            seq._dreamText = UIFactory.Label(root, "Dream", "", 44, TextAnchor.MiddleCenter, new Color(0.9f, 0.75f, 0.7f, 0f));
            UIFactory.Stretch(seq._dreamText.rectTransform, 120);
            seq._dreamText.fontStyle = FontStyle.Italic;
            return seq;
        }

        /// <summary>
        /// White texture whose alpha is the eyelids: an almond opening (upper lid arched higher than the lower),
        /// a soft feathered rim, and a dark lash fringe hanging from the upper lid (shorter on the lower lid).
        /// </summary>
        private static Texture2D BuildEyeMask(int w, int h)
        {
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false)
                { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear, name = "EyeMask" };
            var px = new Color32[w * h];
            for (int j = 0; j < h; j++)
            for (int i = 0; i < w; i++)
            {
                float x = (i + 0.5f) / w * 2f - 1f;
                float y = (j + 0.5f) / h * 2f - 1f;
                float prof = Mathf.Pow(Mathf.Max(0f, 1f - x * x), 0.7f);
                bool upper = y >= 0f;
                float edge = (upper ? 0.9f : 0.72f) * prof;
                float d = Mathf.Abs(y) - edge; // > 0 = inside the lid
                const float feather = 0.12f;
                float a = Mathf.SmoothStep(0f, 1f, (d + feather) / (feather * 1.6f));

                if (d < 0f)
                {
                    float depth = -d;
                    float xs = x + depth * 0.6f * x; // lashes slant outward toward the eye corners
                    float comb = Mathf.Pow(Mathf.Abs(Mathf.Sin(xs * 70f + Mathf.Sin(xs * 13f) * 2f)), 6f);
                    float len = (upper ? 0.17f : 0.06f) * (0.6f + 0.4f * Mathf.PerlinNoise(xs * 8f, upper ? 0.3f : 5.1f)) * prof;
                    float lash = comb * Mathf.Clamp01(1f - depth / Mathf.Max(0.001f, len));
                    a = Mathf.Max(a, lash * (upper ? 0.9f : 0.55f));
                }
                px[j * w + i] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(a) * 255f));
            }
            tex.SetPixels32(px);
            tex.Apply();
            return tex;
        }

        /// <summary>0 = shut, 1 = the almond fills the screen height, ~1.6 = only a faint vignette left.</summary>
        private void SetOpen(float open)
        {
            float rootH = _root.rect.height > 1f ? _root.rect.height : 1920f;
            float hgt = Mathf.Max(0f, open) * rootH * 1.3f;
            var m = _mask.rectTransform;
            m.anchorMin = new Vector2(-0.3f, 0.5f);
            m.anchorMax = new Vector2(1.3f, 0.5f);
            m.pivot = new Vector2(0.5f, 0.5f);
            m.anchoredPosition = Vector2.zero;
            m.sizeDelta = new Vector2(0f, hgt);
            var t = _top.rectTransform;
            t.anchorMin = new Vector2(-0.05f, 0.5f);
            t.anchorMax = new Vector2(1.05f, 1.05f);
            t.offsetMin = new Vector2(0f, hgt * 0.5f - 1f); // 1 px overlap so no seam shows
            t.offsetMax = Vector2.zero;
            var b = _bottom.rectTransform;
            b.anchorMin = new Vector2(-0.05f, -0.05f);
            b.anchorMax = new Vector2(1.05f, 0.5f);
            b.offsetMin = Vector2.zero;
            b.offsetMax = new Vector2(0f, -hgt * 0.5f + 1f);
        }

        private void Update()
        {
            // Light through the lids glows red and swells with each heartbeat (about 1.2 Hz, well under 3 Hz).
            float phase = _audio ? _audio.HeartbeatPhase : -1f;
            float beat = 0f;
            if (phase >= 0f)
                beat = Mathf.Exp(-phase * 10f) + (phase > 0.33f ? 0.6f * Mathf.Exp(-(phase - 0.33f) * 10f) : 0f);
            var c = Color.Lerp(LidDark, LidLit, Mathf.Clamp01(_warmth * (0.75f + 0.35f * beat)));
            c.a = _lidAlpha;
            _mask.color = c;
            _top.color = c;
            _bottom.color = c;
        }

        // ---------------- sequences ----------------

        /// <summary>First wake-up in the real room, about 8 s.</summary>
        public IEnumerator Play(bool keepPostProcessing)
        {
            Begin(true);
            _blur.SetAmount(1f);
            if (_audio)
            {
                _audio.StartBreathing();
                _audio.StartHeartbeat(0.9f);
            }

            StartCoroutine(DreamLine("A tower of black glass…", 2.6f));
            yield return Anim(1.6f, k => { _black.color = new Color(0f, 0f, 0f, 1f - k); _warmth = 0.8f * k; });
            _black.color = Color.clear;
            yield return Wait(0.9f);

            // First crack of light, then the lids fall back, heavy.
            yield return Anim(0.7f, k => { SetOpen(0.2f * Ease(k)); _warmth = 0.8f - 0.3f * k; });
            yield return Anim(0.35f, k => { SetOpen(0.2f * (1f - k)); _warmth = 0.5f + 0.2f * k; });
            yield return Wait(0.4f);

            // Wider, then a second droop.
            yield return Anim(1.0f, k => { SetOpen(0.55f * Ease(k)); _warmth = 0.7f * (1f - k); SetBlur(1f - 0.1f * k); });
            yield return Anim(0.3f, k => SetOpen(Mathf.Lerp(0.55f, 0.22f, k)));

            // Eyes open fully; the room swims in and out of focus (double vision), then settles.
            yield return Anim(1.0f, k =>
            {
                SetOpen(Mathf.Lerp(0.22f, 1.6f, Ease(k)));
                _lidAlpha = 1f - Mathf.Clamp01((k - 0.6f) / 0.4f);
                SetBlur(0.9f * Wobble());
            });
            yield return Anim(2.0f, k =>
            {
                SetBlur(Mathf.Lerp(0.85f, 0f, k) * Wobble());
                if (_audio)
                {
                    _audio.SetHeartbeat(0.9f * (1f - k));
                    _audio.SetBreathingVolume(1f - k);
                }
            });
            End(keepPostProcessing);
        }

        /// <summary>Eyes roll shut: heavy lids, a couple of fights to stay awake, heart racing then slowing. Ends black.</summary>
        public IEnumerator Faint()
        {
            Begin(false);
            _lidAlpha = 0f;
            _warmth = 0f;
            SetOpen(1.6f);
            if (_audio)
            {
                _audio.StartBreathing();
                _audio.StartHeartbeat(0.8f, 1.15f);
            }
            yield return Anim(0.6f, k => { SetOpen(Mathf.Lerp(1.6f, 0.45f, Ease(k))); _lidAlpha = Mathf.Clamp01(k * 3f); SetBlur(0.6f * k); });
            yield return Anim(0.45f, k => SetOpen(Mathf.Lerp(0.45f, 0.6f, k)));
            yield return Anim(0.5f, k => { SetOpen(Mathf.Lerp(0.6f, 0.18f, k)); SetBlur(0.6f + 0.3f * k); });
            yield return Anim(0.35f, k => SetOpen(Mathf.Lerp(0.18f, 0.3f, k)));
            yield return Anim(0.8f, k =>
            {
                SetOpen(Mathf.Lerp(0.3f, 0f, Ease(k)));
                if (_audio) _audio.SetHeartbeat(0.8f, Mathf.Lerp(1.15f, 0.8f, k));
            });
            yield return Anim(0.6f, k =>
            {
                _black.color = new Color(0f, 0f, 0f, k);
                if (_audio)
                {
                    _audio.SetHeartbeat(Mathf.Lerp(0.8f, 0.3f, k), 0.8f);
                    _audio.SetBreathingVolume(1f - k);
                }
            });
            _black.color = Color.black;
            _black.raycastTarget = true;
        }

        /// <summary>Second, shorter awakening after the faint (about 5 s).</summary>
        public IEnumerator Reawaken(bool keepPostProcessing)
        {
            Begin(true);
            SetBlur(1f);
            if (_audio)
            {
                _audio.StartBreathing();
                _audio.StartHeartbeat(0.8f, 0.9f);
            }
            yield return Wait(1.0f);
            yield return Anim(0.8f, k => { _black.color = new Color(0f, 0f, 0f, 1f - k); _warmth = 0.8f * k; });
            _black.color = Color.clear;
            yield return Anim(0.5f, k => SetOpen(0.3f * Ease(k)));
            yield return Anim(0.3f, k => SetOpen(Mathf.Lerp(0.3f, 0.08f, k)));
            yield return Wait(0.25f);
            yield return Anim(0.9f, k => { SetOpen(Mathf.Lerp(0.08f, 0.7f, Ease(k))); _warmth = 0.8f * (1f - k); });
            yield return Anim(0.25f, k => SetOpen(Mathf.Lerp(0.7f, 0.45f, k)));
            yield return Anim(0.8f, k =>
            {
                SetOpen(Mathf.Lerp(0.45f, 1.6f, Ease(k)));
                _lidAlpha = 1f - Mathf.Clamp01((k - 0.6f) / 0.4f);
                SetBlur(0.9f * Wobble());
            });
            yield return Anim(1.6f, k =>
            {
                SetBlur(Mathf.Lerp(0.8f, 0f, k) * Wobble());
                if (_audio)
                {
                    _audio.SetHeartbeat(0.8f * (1f - k), 0.9f);
                    _audio.SetBreathingVolume(1f - k);
                }
            });
            End(keepPostProcessing);
        }

        // ---------------- helpers ----------------

        private void Begin(bool startClosed)
        {
            gameObject.SetActive(true);
            if (!_blur) _blur = IntroBlur.Create(_camera);
            if (startClosed)
            {
                _black.color = Color.black;
                _lidAlpha = 1f;
                _warmth = 0f;
                SetOpen(0f);
            }
            else _black.color = Color.clear;
            _black.raycastTarget = true;
        }

        private void End(bool keepPostProcessing)
        {
            if (_audio)
            {
                _audio.SetHeartbeat(0f);
                _audio.SetBreathingVolume(0f);
            }
            if (_blur) _blur.Release(keepPostProcessing);
            _blur = null;
            SetHaze(0f);
            _black.raycastTarget = false;
            gameObject.SetActive(false);
        }

        private void SetBlur(float amount)
        {
            if (_blur) _blur.SetAmount(amount);
            SetHaze(0.55f * Mathf.Clamp01(amount)); // reads as blur where DoF is unavailable
        }

        /// <summary>Focus swimming in and out at 0.9 Hz, like eyes that cannot converge yet.</summary>
        private static float Wobble() => 0.72f + 0.28f * Mathf.Sin(Time.unscaledTime * Mathf.PI * 2f * 0.9f);

        private static float Ease(float k) => Mathf.SmoothStep(0f, 1f, k);

        private void SetHaze(float a) => _haze.color = new Color(_haze.color.r, _haze.color.g, _haze.color.b, a);

        private IEnumerator DreamLine(string text, float duration)
        {
            _dreamText.text = text;
            float t = 0f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                float a = Mathf.Sin(Mathf.Clamp01(t / duration) * Mathf.PI) * 0.75f;
                _dreamText.color = new Color(0.9f, 0.75f, 0.7f, a);
                yield return null;
            }
            _dreamText.color = Color.clear;
        }

        private static IEnumerator Anim(float duration, Action<float> step)
        {
            float t = 0f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                step(Mathf.Clamp01(t / duration));
                yield return null;
            }
            step(1f);
        }

        private static IEnumerator Wait(float seconds)
        {
            yield return new WaitForSecondsRealtime(seconds);
        }

        private void OnDestroy()
        {
            if (_maskTex) Destroy(_maskTex);
        }
    }
}
