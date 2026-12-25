using System;
using System.Collections;
using MonarkX.Core;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>System HUD: level/title, HP/stamina/XP, target bar, quest, timer, Gate compass, move stick, crosshair, potion/status/bag buttons, feedback flashes.</summary>
    public class HudView : MonoBehaviour
    {
        private CanvasGroup _group;
        private Text _levelTitle;
        private Image _hpFill, _stFill, _xpFill;
        private Text _hpText, _stText, _xpText;
        private Text _questTitle, _questObjective, _timer;
        private Text _centerFlash, _blockText, _skillHint, _crosshair;
        private Image _vignette;
        private Button _potionButton, _statusButton, _bagButton;
        private Coroutine _flashRoutine, _vignetteRoutine;
        private RectTransform _compass, _compassArrow;
        private Text _compassText;

        /// <summary>Bottom-left thumb stick that walks the player through the hall.</summary>
        public VirtualStick Stick { get; private set; }

        public event Action PotionPressed;
        public event Action StatusPressed;
        public event Action BagPressed;

        public static HudView Build(Transform canvasRoot)
        {
            var safe = UIFactory.Rect("HUD", canvasRoot);
            UIFactory.Stretch(safe);
            safe.gameObject.AddComponent<SafeAreaFitter>();
            var hud = safe.gameObject.AddComponent<HudView>();
            hud._group = safe.gameObject.AddComponent<CanvasGroup>();

            // Damage vignette (behind everything in the HUD)
            hud._vignette = UIFactory.CreateImage(safe, "DamageVignette", new Color(0.8f, 0f, 0f, 0f));
            UIFactory.Stretch(hud._vignette.rectTransform, -200);

            // Top-left: status block
            var status = UIFactory.Panel(safe, "StatusBlock", new Color(0.02f, 0.05f, 0.1f, 0.6f), false);
            UIFactory.Place(status.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(24, -24), new Vector2(470, 220));
            hud._levelTitle = UIFactory.Label(status.transform, "LevelTitle", "Lv. 1  The Nameless", 34, TextAnchor.UpperLeft, Color.white);
            UIFactory.Place(hud._levelTitle.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -12), new Vector2(440, 46));
            hud._hpFill = UIFactory.Bar(status.transform, "HP", new Color(0.85f, 0.15f, 0.2f), out hud._hpText);
            UIFactory.Place((RectTransform)hud._hpFill.transform.parent, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -66), new Vector2(430, 40));
            // Mana stays hidden until Level 4 (GDD §8); the slice shows stamina here instead.
            hud._stFill = UIFactory.Bar(status.transform, "Stamina", new Color(0.55f, 0.85f, 0.25f), out hud._stText);
            UIFactory.Place((RectTransform)hud._stFill.transform.parent, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -114), new Vector2(430, 34));
            hud._xpFill = UIFactory.Bar(status.transform, "XP", UIFactory.SystemBlue, out hud._xpText);
            UIFactory.Place((RectTransform)hud._xpFill.transform.parent, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -158), new Vector2(430, 30));
            hud._xpText.fontSize = 22;

            // Top-right: quest + session timer
            var quest = UIFactory.Panel(safe, "Quest", new Color(0.02f, 0.05f, 0.1f, 0.6f), false);
            UIFactory.Place(quest.rectTransform, new Vector2(1, 1), new Vector2(1, 1), new Vector2(-24, -24), new Vector2(470, 170));
            hud._questTitle = UIFactory.Label(quest.transform, "QuestTitle", "QUEST", 28, TextAnchor.UpperLeft, UIFactory.SystemBlue);
            UIFactory.Place(hud._questTitle.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -12), new Vector2(440, 70));
            hud._questObjective = UIFactory.Label(quest.transform, "Objective", "", 30, TextAnchor.UpperLeft, Color.white);
            UIFactory.Place(hud._questObjective.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -84), new Vector2(440, 44));
            hud._timer = UIFactory.Label(quest.transform, "Timer", "Session 00:00", 22, TextAnchor.UpperLeft, new Color(1, 1, 1, 0.6f));
            UIFactory.Place(hud._timer.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(18, -128), new Vector2(440, 32));

            // Centre: crosshair + flash text
            hud._crosshair = UIFactory.Label(safe, "Crosshair", "+", 64, TextAnchor.MiddleCenter, new Color(1, 1, 1, 0.75f));
            UIFactory.Place(hud._crosshair.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(100, 100));
            hud._centerFlash = UIFactory.Label(safe, "CenterFlash", "", 64, TextAnchor.MiddleCenter, Color.white);
            UIFactory.Place(hud._centerFlash.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0, 160), new Vector2(900, 100));
            hud._centerFlash.fontStyle = FontStyle.Bold;
            var shadow = hud._centerFlash.gameObject.AddComponent<Shadow>();
            shadow.effectDistance = new Vector2(3, -3);

            // Bottom
            hud._blockText = UIFactory.Label(safe, "Block", "BLOCKING", 40, TextAnchor.MiddleCenter, UIFactory.SystemBlue);
            UIFactory.Place(hud._blockText.rectTransform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 260), new Vector2(500, 60));
            hud._blockText.gameObject.SetActive(false);
            hud._skillHint = UIFactory.Label(safe, "SkillHint", "Stick: move · Tap up close: punch · Hold: block · Step: dodge", 26, TextAnchor.MiddleCenter, new Color(1, 1, 1, 0.65f));
            UIFactory.Place(hud._skillHint.rectTransform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 200), new Vector2(900, 40));

            // Bottom-left belongs to the move stick (thumb); STATUS / BAG sit under the status block.
            hud.Stick = VirtualStick.Build(safe);
            hud._statusButton = UIFactory.CreateButton(safe, "StatusButton", "STATUS", () => hud.StatusPressed?.Invoke(), 28);
            UIFactory.Place((RectTransform)hud._statusButton.transform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(24, -258), new Vector2(200, 78));
            hud._bagButton = UIFactory.CreateButton(safe, "BagButton", "BAG", () => hud.BagPressed?.Invoke(), 28);
            UIFactory.Place((RectTransform)hud._bagButton.transform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(234, -258), new Vector2(150, 78));

            // Top centre: arrow + distance to the nearest Gate.
            hud._compass = UIFactory.Panel(safe, "Compass", new Color(0.02f, 0.05f, 0.1f, 0.55f), false).rectTransform;
            UIFactory.Place(hud._compass, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), new Vector2(0f, -258f), new Vector2(250f, 78f));
            hud._compassArrow = UIFactory.Rect("Arrow", hud._compass);
            UIFactory.Place(hud._compassArrow, new Vector2(0f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(42f, 0f), new Vector2(60f, 60f));
            var shaft = UIFactory.CreateImage(hud._compassArrow, "Shaft", UIFactory.SystemBlue);
            UIFactory.Place(shaft.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -6f), new Vector2(8f, 38f));
            var head = UIFactory.CreateImage(hud._compassArrow, "Head", UIFactory.SystemBlue);
            UIFactory.Place(head.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 12f), new Vector2(22f, 22f));
            head.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            hud._compassText = UIFactory.Label(hud._compass, "Distance", "", 26, TextAnchor.MiddleLeft, Color.white);
            UIFactory.Place(hud._compassText.rectTransform, new Vector2(0f, 0.5f), new Vector2(0f, 0.5f), new Vector2(82f, 0f), new Vector2(165f, 70f));
            hud._compass.gameObject.SetActive(false);
            hud._bagButton.gameObject.SetActive(false);
            hud._potionButton = UIFactory.CreateButton(safe, "PotionButton", "POTION x0", () => hud.PotionPressed?.Invoke(), 32);
            UIFactory.Place((RectTransform)hud._potionButton.transform, new Vector2(1, 0), new Vector2(1, 0), new Vector2(-30, 40), new Vector2(300, 110));
            hud._potionButton.gameObject.SetActive(false);

            BossHealthBar.Build(safe);

            hud.SetVisible(false);
            return hud;
        }

        private void OnEnable()
        {
            EventBus.Subscribe<PlayerVitalsChangedEvent>(OnVitals);
            EventBus.Subscribe<PlayerDamagedEvent>(OnDamaged);
            EventBus.Subscribe<CenterFlashEvent>(OnFlash);
            EventBus.Subscribe<QuestUpdatedEvent>(OnQuest);
            EventBus.Subscribe<PlayerBlockChangedEvent>(OnBlock);
        }

        private void OnDisable()
        {
            EventBus.Unsubscribe<PlayerVitalsChangedEvent>(OnVitals);
            EventBus.Unsubscribe<PlayerDamagedEvent>(OnDamaged);
            EventBus.Unsubscribe<CenterFlashEvent>(OnFlash);
            EventBus.Unsubscribe<QuestUpdatedEvent>(OnQuest);
            EventBus.Unsubscribe<PlayerBlockChangedEvent>(OnBlock);
        }

        public void SetVisible(bool visible)
        {
            _group.alpha = visible ? 1f : 0f;
            _group.blocksRaycasts = visible;
            _group.interactable = visible;
        }

        public void SetCombatHints(bool combat) => _crosshair.gameObject.SetActive(combat);

        /// <summary>Arrow to a Gate: <paramref name="angleDeg"/> = signed yaw from where the camera faces (+ = right).</summary>
        public void SetCompass(bool visible, float angleDeg = 0f, float meters = 0f, string label = "GATE")
        {
            if (_compass.gameObject.activeSelf != visible) _compass.gameObject.SetActive(visible);
            if (!visible) return;
            _compassArrow.localRotation = Quaternion.Euler(0f, 0f, -angleDeg);
            _compassText.text = $"{label}  {meters:0} m";
        }

        public void Refresh(PlayerProgression p, int potionCount, bool showBag)
        {
            _levelTitle.text = $"Lv. {p.Level}  <color=#9fe6ff>{p.Title}</color>";
            int need = p.XpToNext;
            UIFactory.SetFill(_xpFill, need > 0 ? p.Xp / (float)need : 1f);
            _xpText.text = $"XP {p.Xp} / {need}";
            UIFactory.SetButtonLabel(_statusButton, p.UnspentStatPoints > 0 ? $"STATUS (+{p.UnspentStatPoints})" : "STATUS");
            _potionButton.gameObject.SetActive(p.PotionsUnlocked);
            _bagButton.gameObject.SetActive(p.PotionsUnlocked || showBag);
            UIFactory.SetButtonLabel(_potionButton, $"POTION x{potionCount}");
            _potionButton.interactable = potionCount > 0;
            _skillHint.text = p.SkillPointsUnlocked
                ? $"Stick: move · Tap up close: punch · Hold: block · Step: dodge · Swipe: skill   (SP {p.SkillPoints})"
                : "Stick: move · Tap up close: punch · Hold: block · Step: dodge";
        }

        public void SetSessionTime(float seconds)
        {
            int s = Mathf.FloorToInt(seconds);
            _timer.text = $"Session {s / 60:00}:{s % 60:00}";
        }

        private void OnVitals(PlayerVitalsChangedEvent e)
        {
            UIFactory.SetFill(_hpFill, e.MaxHp > 0 ? e.Hp / (float)e.MaxHp : 0f);
            _hpText.text = $"HP {e.Hp} / {e.MaxHp}";
            UIFactory.SetFill(_stFill, e.MaxStamina > 0 ? e.Stamina / (float)e.MaxStamina : 0f);
            _stText.text = $"STAMINA {e.Stamina}";
        }

        private void OnQuest(QuestUpdatedEvent e)
        {
            _questTitle.text = e.Title;
            _questObjective.text = e.Objective;
        }

        private void OnBlock(PlayerBlockChangedEvent e) => _blockText.gameObject.SetActive(e.Blocking);

        private void OnDamaged(PlayerDamagedEvent e)
        {
            if (_vignetteRoutine != null) StopCoroutine(_vignetteRoutine);
            _vignetteRoutine = StartCoroutine(Vignette(e.Blocked ? 0.2f : 0.45f));
        }

        private void OnFlash(CenterFlashEvent e)
        {
            if (_flashRoutine != null) StopCoroutine(_flashRoutine);
            _flashRoutine = StartCoroutine(Flash(e.Text, e.Color));
        }

        private IEnumerator Flash(string text, Color color)
        {
            _centerFlash.text = text;
            float t = 0f;
            const float duration = 0.9f;
            var rt = _centerFlash.rectTransform;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                float k = t / duration;
                _centerFlash.color = new Color(color.r, color.g, color.b, 1f - k * k);
                rt.localScale = Vector3.one * (1f + 0.25f * (1f - k));
                yield return null;
            }
            _centerFlash.text = "";
        }

        private IEnumerator Vignette(float peak)
        {
            float t = 0f;
            const float duration = 0.5f;
            while (t < duration)
            {
                t += Time.unscaledDeltaTime;
                _vignette.color = new Color(0.8f, 0f, 0f, peak * (1f - t / duration));
                yield return null;
            }
            _vignette.color = new Color(0.8f, 0f, 0f, 0f);
        }
    }
}
