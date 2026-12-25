using System.Collections;
using System.Collections.Generic;
using MonarkX.Audio;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Opening "the real world breaks" overlay: quiet hints, flicker + hum, glowing cracks spreading across
    /// the view, then the current frame (camera feed included) shatters into falling glass shards.
    /// </summary>
    public class RealityBreak : MonoBehaviour
    {
        private RectTransform _root, _cracks;
        private Image _flash, _black;
        private Text _hint;
        private AudioHub _audio;
        private readonly List<RectTransform> _crackLines = new List<RectTransform>();
        private readonly List<GameObject> _tiles = new List<GameObject>();
        private Texture2D _capture;

        public static RealityBreak Build(Transform canvasRoot, AudioHub audio)
        {
            var root = UIFactory.Rect("RealityBreak", canvasRoot);
            UIFactory.Stretch(root);
            var rb = root.gameObject.AddComponent<RealityBreak>();
            rb._root = root;
            rb._audio = audio;
            rb._black = UIFactory.CreateImage(root, "Black", Color.clear);
            UIFactory.Stretch(rb._black.rectTransform);
            rb._cracks = UIFactory.Rect("Cracks", root);
            UIFactory.Stretch(rb._cracks);
            rb._flash = UIFactory.CreateImage(root, "Flash", Color.clear);
            UIFactory.Stretch(rb._flash.rectTransform);
            rb._hint = UIFactory.Label(root, "Hint", "", 34, TextAnchor.LowerCenter, new Color(1f, 1f, 1f, 0f));
            UIFactory.Place(rb._hint.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0, 160), new Vector2(900, 160));
            return rb;
        }

        /// <summary>Plain, quiet text (not the System window) shown before the System has spoken.</summary>
        public void Hint(string text)
        {
            _hint.text = text;
            _hint.color = new Color(1f, 1f, 1f, string.IsNullOrEmpty(text) ? 0f : 0.75f);
        }

        /// <summary>~4 s: flickers, low hum, cracks growing and the view shaking.</summary>
        public IEnumerator Anomaly()
        {
            Hint("");
            yield return Flicker(new Color(1f, 1f, 1f, 0.12f), 0.12f);
            yield return new WaitForSecondsRealtime(0.8f);
            if (_audio) _audio.Play(Sfx.Telegraph, 0.4f);
            yield return Flicker(new Color(0.6f, 0f, 0f, 0.18f), 0.12f);
            yield return new WaitForSecondsRealtime(0.5f);

            var size = _root.rect.size;
            for (int i = 0; i < 14; i++)
            {
                var line = UIFactory.CreateImage(_cracks, "Crack" + i, new Color(1f, 0.35f, 0.2f, 0.95f)).rectTransform;
                line.anchorMin = line.anchorMax = new Vector2(0.5f, 0.5f);
                line.pivot = new Vector2(0f, 0.5f);
                // start near the centre, radiate outward
                line.anchoredPosition = Random.insideUnitCircle * size.x * 0.12f;
                line.localRotation = Quaternion.Euler(0, 0, Random.Range(0f, 360f));
                line.sizeDelta = new Vector2(0f, Random.Range(2f, 5f));
                _crackLines.Add(line);
            }
            float t = 0f, dur = 2.6f;
            while (t < dur)
            {
                t += Time.unscaledDeltaTime;
                float k = t / dur;
                for (int i = 0; i < _crackLines.Count; i++)
                {
                    var l = _crackLines[i];
                    l.sizeDelta = new Vector2(Mathf.Lerp(0f, size.magnitude * (0.25f + 0.04f * (i % 5)), k * k), l.sizeDelta.y);
                }
                _cracks.anchoredPosition = Random.insideUnitCircle * 14f * k; // tremor grows
                // soft red pulse at 1.5 Hz (comfort rule: no flashing above 3 Hz)
                _flash.color = new Color(1f, 0.2f, 0.1f, 0.08f * Mathf.Max(0f, Mathf.Sin(t * Mathf.PI * 3f)));
                yield return null;
            }
            _flash.color = Color.clear;
            if (_audio) _audio.Play(Sfx.Telegraph, 0.9f);
        }

        /// <summary>Captures the current frame and blows it apart into tiles that fall into darkness.</summary>
        public IEnumerator Shatter()
        {
            yield return new WaitForEndOfFrame();
            _capture = ScreenCapture.CaptureScreenshotAsTexture();
            _cracks.gameObject.SetActive(false);
            _black.color = Color.black;
            if (_audio) _audio.Play(Sfx.PortalTear, 1f);

            const int cols = 6, rows = 10;
            var size = _root.rect.size;
            var cell = new Vector2(size.x / cols, size.y / rows);
            var vel = new Vector2[cols * rows];
            var spin = new float[cols * rows];
            for (int y = 0; y < rows; y++)
            for (int x = 0; x < cols; x++)
            {
                var img = new GameObject("Shard", typeof(RectTransform), typeof(RawImage)).GetComponent<RawImage>();
                img.transform.SetParent(_root, false);
                img.texture = _capture;
                img.uvRect = new Rect((float)x / cols, (float)y / rows, 1f / cols, 1f / rows);
                img.raycastTarget = false;
                var rt = img.rectTransform;
                rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f);
                rt.sizeDelta = cell * 1.02f;
                rt.anchoredPosition = new Vector2((x + 0.5f) * cell.x - size.x / 2f, (y + 0.5f) * cell.y - size.y / 2f);
                int i = y * cols + x;
                vel[i] = rt.anchoredPosition.normalized * Random.Range(150f, 600f) + Random.insideUnitCircle * 120f;
                spin[i] = Random.Range(-260f, 260f);
                _tiles.Add(img.gameObject);
            }
            _hint.transform.SetAsLastSibling();

            float t = 0f, dur = 1.6f;
            while (t < dur)
            {
                float dt = Time.unscaledDeltaTime;
                t += dt;
                for (int i = 0; i < _tiles.Count; i++)
                {
                    var rt = (RectTransform)_tiles[i].transform;
                    vel[i] += Vector2.down * 1400f * dt;
                    rt.anchoredPosition += vel[i] * dt;
                    rt.Rotate(0f, 0f, spin[i] * dt);
                    rt.localScale = Vector3.one * Mathf.Lerp(1f, 0.6f, t / dur);
                    _tiles[i].GetComponent<RawImage>().color = new Color(1f, 1f, 1f, 1f - t / dur);
                }
                yield return null;
            }
        }

        /// <summary>
        /// Portal crossing whiteout: a single slow fade to bright white and back (one flash, no strobing).
        /// The callback runs at full white, which hides swapping the real room for the arena.
        /// </summary>
        public IEnumerator Whiteout(System.Action atPeak)
        {
            _flash.transform.SetAsLastSibling();
            yield return FadeFlash(new Color(0.85f, 0.95f, 1f), 0f, 1f, 0.45f);
            atPeak?.Invoke();
            yield return new WaitForSecondsRealtime(0.35f);
            yield return FadeFlash(new Color(0.85f, 0.95f, 1f), 1f, 0f, 1.1f);
            _flash.color = Color.clear;
        }

        private IEnumerator FadeFlash(Color c, float from, float to, float seconds)
        {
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

        /// <summary>Removes everything (call once the faint has covered the screen).</summary>
        public void Clear()
        {
            foreach (var go in _tiles) Destroy(go);
            _tiles.Clear();
            foreach (var l in _crackLines) Destroy(l.gameObject);
            _crackLines.Clear();
            if (_capture) Destroy(_capture);
            _black.color = Color.clear;
            _cracks.gameObject.SetActive(true);
            _cracks.anchoredPosition = Vector2.zero;
            Hint("");
        }

        private IEnumerator Flicker(Color c, float seconds)
        {
            for (int i = 0; i < 3; i++)
            {
                _flash.color = c;
                yield return new WaitForSecondsRealtime(seconds);
                _flash.color = Color.clear;
                yield return new WaitForSecondsRealtime(seconds * 2.2f); // stays under 3 Hz (no strobing)
            }
        }
    }
}
