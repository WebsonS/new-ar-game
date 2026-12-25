using System.Collections;
using MonarkX.Audio;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Black screen → breathing → eyelids blink open with blur → camera feed visible.
    /// Eyelids are two black bars; "blur" = URP DoF volume (IntroBlur) + dark haze overlay fallback.
    /// </summary>
    public class IntroSequence : MonoBehaviour
    {
        private CanvasGroup _root;
        private RectTransform _topLid;
        private RectTransform _bottomLid;
        private Image _black;
        private Image _haze;
        private Text _dreamText;
        private AudioHub _audio;
        private Camera _camera;

        public static IntroSequence Build(Transform canvasRoot, AudioHub audio, Camera cam)
        {
            var root = UIFactory.Rect("Intro", canvasRoot);
            UIFactory.Stretch(root);
            var seq = root.gameObject.AddComponent<IntroSequence>();
            seq._audio = audio;
            seq._camera = cam;
            seq._root = root.gameObject.AddComponent<CanvasGroup>();
            seq._root.blocksRaycasts = true;

            seq._haze = UIFactory.CreateImage(root, "Haze", new Color(0.02f, 0.03f, 0.06f, 0.7f));
            UIFactory.Stretch(seq._haze.rectTransform);

            seq._topLid = UIFactory.CreateImage(root, "TopLid", Color.black).rectTransform;
            seq._bottomLid = UIFactory.CreateImage(root, "BottomLid", Color.black).rectTransform;
            seq.SetLids(0f);

            seq._black = UIFactory.CreateImage(root, "Black", Color.black, true);
            UIFactory.Stretch(seq._black.rectTransform);

            seq._dreamText = UIFactory.Label(root, "Dream", "", 44, TextAnchor.MiddleCenter, new Color(0.7f, 0.8f, 0.9f, 0f));
            UIFactory.Stretch(seq._dreamText.rectTransform, 120);
            seq._dreamText.fontStyle = FontStyle.Italic;
            return seq;
        }

        /// <summary>0 = closed, 1 = fully open.</summary>
        private void SetLids(float open)
        {
            open = Mathf.Clamp01(open);
            float half = 0.5f * (1f - open);
            _topLid.anchorMin = new Vector2(-0.05f, 1f - half);
            _topLid.anchorMax = new Vector2(1.05f, 1.02f);
            _topLid.offsetMin = Vector2.zero;
            _topLid.offsetMax = Vector2.zero;
            _bottomLid.anchorMin = new Vector2(-0.05f, -0.02f);
            _bottomLid.anchorMax = new Vector2(1.05f, half);
            _bottomLid.offsetMin = Vector2.zero;
            _bottomLid.offsetMax = Vector2.zero;
        }

        public IEnumerator Play(bool keepPostProcessing)
        {
            gameObject.SetActive(true);
            var blur = IntroBlur.Create(_camera);
            blur.SetAmount(1f);
            if (_audio) _audio.StartBreathing();

            // 1. Dream (black screen + breathing)
            yield return Wait(1.2f);
            yield return DreamLine("A tower of black glass…", 2.2f);
            yield return DreamLine("Something counts backwards from ten.", 2.2f);

            yield return WakeCore(blur, keepPostProcessing);
        }

        /// <summary>Second awakening (after the reality break): no dream lines, quicker blinks.</summary>
        public IEnumerator Reawaken(bool keepPostProcessing)
        {
            gameObject.SetActive(true);
            var blur = IntroBlur.Create(_camera);
            blur.SetAmount(1f);
            if (_audio) _audio.StartBreathing();
            yield return Wait(1.5f);
            yield return WakeCore(blur, keepPostProcessing);
        }

        /// <summary>Eyes roll shut and the screen goes black (fainting). Leaves the intro overlay black.</summary>
        public IEnumerator Faint()
        {
            gameObject.SetActive(true);
            _black.color = Color.clear;
            SetHaze(0f);
            SetLids(1f);
            yield return Lids(1f, 0.3f, 0.5f);
            yield return Lids(0.3f, 0.45f, 0.3f);
            yield return Lids(0.45f, 0f, 0.8f, k => SetHaze(0.7f * k));
            _black.color = Color.black;
            _black.raycastTarget = true;
        }

        private IEnumerator WakeCore(IntroBlur blur, bool keepPostProcessing)
        {
            // 2. Black fades; eyelids still closed
            _black.color = Color.clear;
            _black.raycastTarget = false;

            // 3. Blinks: half-open, close, more open, close, open.
            yield return Lids(0f, 0.18f, 0.5f);
            yield return Lids(0.18f, 0f, 0.25f);
            yield return Wait(0.5f);
            yield return Lids(0f, 0.45f, 0.6f, b => blur.SetAmount(1f - b * 0.3f));
            yield return Lids(0.45f, 0.05f, 0.25f);
            yield return Wait(0.3f);
            yield return Lids(0.05f, 1f, 1.4f, b => { blur.SetAmount(0.8f - 0.4f * b); SetHaze(0.7f - 0.4f * b); });

            // 4. Focus returns, breathing calms.
            float t = 0f;
            while (t < 2f)
            {
                t += Time.unscaledDeltaTime;
                float k = t / 2f;
                blur.SetAmount(Mathf.Lerp(0.4f, 0f, k));
                SetHaze(Mathf.Lerp(0.3f, 0f, k));
                if (_audio) _audio.SetBreathingVolume(1f - k);
                yield return null;
            }
            if (_audio) _audio.SetBreathingVolume(0f);
            blur.Release(keepPostProcessing);
            gameObject.SetActive(false);
        }

        private void SetHaze(float a) => _haze.color = new Color(_haze.color.r, _haze.color.g, _haze.color.b, a);

        private IEnumerator DreamLine(string text, float duration)
        {
            _dreamText.text = text;
            float t = 0f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                float a = Mathf.Sin(Mathf.Clamp01(t / duration) * Mathf.PI) * 0.8f;
                _dreamText.color = new Color(0.7f, 0.8f, 0.9f, a);
                yield return null;
            }
            _dreamText.color = Color.clear;
        }

        private IEnumerator Lids(float from, float to, float duration, System.Action<float> onProgress = null)
        {
            float t = 0f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                float k = Mathf.SmoothStep(0f, 1f, t / duration);
                SetLids(Mathf.Lerp(from, to, k));
                onProgress?.Invoke(k);
                yield return null;
            }
            SetLids(to);
        }

        private static IEnumerator Wait(float seconds)
        {
            yield return new WaitForSecondsRealtime(seconds);
        }
    }
}
