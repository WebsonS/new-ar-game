using MonarkX.Core;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// Souls-style target bar (the boss, or the hall monster fighting you) under the top HUD blocks: name, thin red bar, and a pale "chip" that holds the
    /// previous HP for a moment and then drains down to it, so each hit's size is readable.
    /// </summary>
    public class BossHealthBar : MonoBehaviour
    {
        private const float ChipDelay = 0.6f;
        private const float ChipSpeed = 0.45f; // fraction of the bar per second

        private CanvasGroup _group;
        private Text _name;
        private Image _fill, _chip;
        private float _pct = 1f, _chipPct = 1f, _chipWait;

        public static BossHealthBar Build(Transform parent)
        {
            var root = UIFactory.Rect("BossBar", parent);
            UIFactory.Place(root, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -350f), new Vector2(860f, 70f));
            var bar = root.gameObject.AddComponent<BossHealthBar>();
            bar._group = root.gameObject.AddComponent<CanvasGroup>();
            bar._group.blocksRaycasts = false;

            bar._name = UIFactory.Label(root, "Name", "", 32, TextAnchor.LowerLeft, new Color(0.95f, 0.92f, 0.85f));
            var nameRt = bar._name.rectTransform; // full width of the bar (HudView sizes the root from ScreenLayout.BossBar)
            nameRt.anchorMin = new Vector2(0f, 1f);
            nameRt.anchorMax = new Vector2(1f, 1f);
            nameRt.pivot = new Vector2(0f, 1f);
            nameRt.anchoredPosition = Vector2.zero;
            nameRt.sizeDelta = new Vector2(0f, 44f);
            bar._name.gameObject.AddComponent<Shadow>().effectDistance = new Vector2(2, -2);

            var frame = UIFactory.CreateImage(root, "Frame", new Color(0f, 0f, 0f, 0.7f));
            var frameRt = frame.rectTransform;
            frameRt.anchorMin = Vector2.zero;
            frameRt.anchorMax = new Vector2(1f, 0f);
            frameRt.pivot = Vector2.zero;
            frameRt.anchoredPosition = new Vector2(0f, 6f);
            frameRt.sizeDelta = new Vector2(0f, 18f);
            var outline = frame.gameObject.AddComponent<Outline>();
            outline.effectColor = new Color(0.8f, 0.7f, 0.5f, 0.5f);
            outline.effectDistance = new Vector2(1, -1);
            bar._chip = UIFactory.CreateImage(frame.transform, "Chip", new Color(1f, 0.85f, 0.55f, 0.9f));
            UIFactory.Stretch(bar._chip.rectTransform, 2f);
            bar._fill = UIFactory.CreateImage(frame.transform, "Fill", new Color(0.7f, 0.08f, 0.08f));
            UIFactory.Stretch(bar._fill.rectTransform, 2f);

            bar._group.alpha = 0f;
            return bar;
        }

        private void OnEnable() => EventBus.Subscribe<BossVitalsEvent>(OnVitals);
        private void OnDisable() => EventBus.Unsubscribe<BossVitalsEvent>(OnVitals);

        private void OnVitals(BossVitalsEvent e)
        {
            _group.alpha = e.Visible ? 1f : 0f;
            _name.text = e.Name;
            float pct = e.MaxHp > 0 ? Mathf.Clamp01(e.Hp / (float)e.MaxHp) : 0f;
            if (pct < _pct) _chipWait = ChipDelay;
            if (pct > _chipPct || !e.Visible) _chipPct = pct; // new boss or heal: no chip
            _pct = pct;
            Set(_fill, _pct);
            Set(_chip, _chipPct);
        }

        private void Update()
        {
            if (_chipPct <= _pct) return;
            _chipWait -= Time.unscaledDeltaTime;
            if (_chipWait > 0f) return;
            _chipPct = Mathf.Max(_pct, _chipPct - ChipSpeed * Time.unscaledDeltaTime);
            Set(_chip, _chipPct);
        }

        private static void Set(Image img, float pct)
        {
            var rt = img.rectTransform;
            rt.anchorMax = new Vector2(pct, 1f);
        }
    }
}
