using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>Full-screen overlay effect: the Gate whiteout.</summary>
    public class ScreenFx : MonoBehaviour
    {
        private Image _flash;

        public static ScreenFx Build(Transform canvasRoot)
        {
            var root = UIFactory.Rect("ScreenFx", canvasRoot);
            UIFactory.Stretch(root);
            var fx = root.gameObject.AddComponent<ScreenFx>();
            fx._flash = UIFactory.CreateImage(root, "Flash", Color.clear);
            UIFactory.Stretch(fx._flash.rectTransform);
            return fx;
        }

        /// <summary>
        /// Gate whiteout: a single slow fade to bright white and back (one flash, no strobing).
        /// The callback runs at full white, which hides swapping one space for another.
        /// </summary>
        public IEnumerator Whiteout(System.Action atPeak)
        {
            yield return Fade(0f, 1f, 0.45f);
            atPeak?.Invoke();
            yield return new WaitForSecondsRealtime(0.35f);
            yield return Fade(1f, 0f, 1.1f);
            _flash.color = Color.clear;
        }

        private IEnumerator Fade(float from, float to, float seconds)
        {
            var c = new Color(0.85f, 0.95f, 1f);
            float t = 0f;
            while (t < seconds)
            {
                t += Time.unscaledDeltaTime;
                c.a = Mathf.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t / seconds));
                _flash.color = c;
                yield return null;
            }
            c.a = to;
            _flash.color = c;
        }
    }
}
