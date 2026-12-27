using System;
using System.Collections;
using MonarkX.Core;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>A control the tutorial can point at.</summary>
    public enum HudControl { None, Stick, Look, Attack, Block, Dodge, Potion }

    /// <summary>
    /// System HUD (landscape): level/title, HP/stamina/XP, target bar, quest, timer, portal compass, crosshair (red when a
    /// punch would land), feedback flashes, and the touch controls: look layer, floating move stick, ATTACK / BLOCK /
    /// DODGE / POTION in the bottom-right thumb arc, STATUS / BAG top-right. Positions come from ScreenLayout and are
    /// re-applied whenever the canvas size changes.
    /// </summary>
    public class HudView : MonoBehaviour
    {
        private CanvasGroup _group;
        private Text _levelTitle;
        private Image _hpFill, _stFill, _xpFill;
        private Text _hpText, _stText, _xpText;
        private Text _questTitle, _questObjective, _timer;
        private Text _centerFlash, _blockText, _crosshair;
        private Image _vignette;
        private Button _potionButton, _statusButton, _bagButton;
        private Coroutine _flashRoutine, _vignetteRoutine;
        private RectTransform _compass, _compassArrow, _status, _quest, _threat;
        private RectTransform _bossBar;
        private Text _compassText;
        private RectTransform _lootToast, _lootIcon, _bagAlert;
        private CanvasGroup _lootGroup;
        private Text _lootText;
        private Coroutine _lootRoutine;
        private Vector2 _laidOutFor;
        private HudControl _pulse;
        private CanvasGroup _actions;

        /// <summary>Bottom-left thumb stick that walks the player through the hall.</summary>
        public VirtualStick Stick { get; private set; }
        /// <summary>Drag anywhere not covered by a control to look around.</summary>
        public LookZone Look { get; private set; }
        public ActionButton Attack { get; private set; }
        public ActionButton Block { get; private set; }
        public ActionButton Dodge { get; private set; }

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

            // Damage vignette (behind everything in the HUD), then the look layer under every control
            hud._vignette = UIFactory.CreateImage(safe, "DamageVignette", new Color(0.8f, 0f, 0f, 0f));
            UIFactory.Stretch(hud._vignette.rectTransform, -200);
            hud.Look = LookZone.Build(safe);

            // Top-left: status block
            var status = UIFactory.Panel(safe, "StatusBlock", new Color(0.02f, 0.05f, 0.1f, 0.6f), false);
            hud._status = status.rectTransform;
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
            hud._quest = quest.rectTransform;
            hud._questTitle = UIFactory.Label(quest.transform, "QuestTitle", "QUEST", 26, TextAnchor.UpperLeft, UIFactory.SystemBlue);
            UIFactory.Place(hud._questTitle.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(16, -10), new Vector2(400, 36));
            hud._questObjective = UIFactory.Label(quest.transform, "Objective", "", 28, TextAnchor.UpperLeft, Color.white);
            UIFactory.Place(hud._questObjective.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(16, -48), new Vector2(400, 66));
            hud._questObjective.resizeTextForBestFit = true; // long monster names ran into the timer line
            hud._questObjective.resizeTextMinSize = 16;
            hud._questObjective.resizeTextMaxSize = hud._questObjective.fontSize;
            hud._questObjective.verticalOverflow = VerticalWrapMode.Truncate;
            hud._timer = UIFactory.Label(quest.transform, "Timer", "Session 00:00", 20, TextAnchor.UpperLeft, new Color(1, 1, 1, 0.5f));
            UIFactory.Place(hud._timer.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(16, -116), new Vector2(400, 28));

            // Centre: crosshair + flash text
            hud._crosshair = UIFactory.Label(safe, "Crosshair", "+", 72, TextAnchor.MiddleCenter, CrosshairIdle);
            hud._crosshair.fontStyle = FontStyle.Bold;
            hud._centerFlash = UIFactory.Label(safe, "CenterFlash", "", 64, TextAnchor.MiddleCenter, Color.white);
            hud._centerFlash.fontStyle = FontStyle.Bold;
            var shadow = hud._centerFlash.gameObject.AddComponent<Shadow>();
            shadow.effectDistance = new Vector2(3, -3);

            // Bottom
            hud._blockText = UIFactory.Label(safe, "Block", "BLOCKING", 40, TextAnchor.MiddleCenter, UIFactory.SystemBlue);
            hud._blockText.gameObject.SetActive(false);

            // Bottom-left: the move stick. Bottom-right: the action buttons. Top-right: STATUS / BAG.
            hud.Stick = VirtualStick.Build(safe);
            var actions = UIFactory.Rect("Actions", safe);
            UIFactory.Stretch(actions);
            hud._actions = actions.gameObject.AddComponent<CanvasGroup>();
            hud.Attack = ActionButton.Build(actions, "AttackButton", "ATTACK", new Color(1f, 0.45f, 0.25f), 36);
            hud.Block = ActionButton.Build(actions, "BlockButton", "BLOCK", UIFactory.SystemBlue, 30);
            hud.Dodge = ActionButton.Build(actions, "DodgeButton", "DODGE", new Color(0.45f, 1f, 0.7f), 28);
            hud.SetActionsVisible(false);
            hud._statusButton = UIFactory.CreateButton(safe, "StatusButton", "STATUS", () => hud.StatusPressed?.Invoke(), 28);
            hud._bagButton = UIFactory.CreateButton(safe, "BagButton", "", () => hud.BagPressed?.Invoke(), 28);
            var bagRt = (RectTransform)hud._bagButton.transform;
            var bagIcon = UIFactory.Rect("Icon", bagRt);
            UIFactory.Place(bagIcon, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 12f), Vector2.zero);
            UIIcons.Bag(bagIcon, 0f, 0f, 80f);
            var bagWord = UIFactory.Label(bagRt, "Word", "BAG", 24, TextAnchor.LowerCenter, Color.white);
            UIFactory.Place(bagWord.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 2f), new Vector2(150f, 30f));
            hud._bagAlert = UIFactory.CreateImage(bagRt, "Alert", UIIcons.Gold).rectTransform; // a merge is ready
            UIFactory.Place(hud._bagAlert, new Vector2(1f, 1f), new Vector2(0.5f, 0.5f), new Vector2(-8f, -8f), new Vector2(44f, 44f));
            hud._bagAlert.localRotation = Quaternion.Euler(0f, 0f, 45f);
            var bang = UIFactory.Label(hud._bagAlert, "Bang", "!", 36, TextAnchor.MiddleCenter, Color.black);
            bang.fontStyle = FontStyle.Bold;
            UIFactory.Stretch(bang.rectTransform);
            bang.rectTransform.localRotation = Quaternion.Euler(0f, 0f, -45f);
            hud._bagAlert.gameObject.SetActive(false);

            // Top centre: arrow + distance to the nearest Gate.
            hud._compass = UIFactory.Panel(safe, "Compass", new Color(0.02f, 0.05f, 0.1f, 0.55f), false).rectTransform;
            hud._compassArrow = UIFactory.Rect("Arrow", hud._compass);
            UIFactory.Place(hud._compassArrow, new Vector2(0f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(42f, 0f), new Vector2(60f, 60f));
            var shaft = UIFactory.CreateImage(hud._compassArrow, "Shaft", UIFactory.SystemBlue);
            UIFactory.Place(shaft.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -6f), new Vector2(8f, 38f));
            var head = UIFactory.CreateImage(hud._compassArrow, "Head", UIFactory.SystemBlue);
            UIFactory.Place(head.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 12f), new Vector2(22f, 22f));
            head.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            hud._compassText = UIFactory.Label(hud._compass, "Distance", "", 22, TextAnchor.MiddleLeft, Color.white);
            UIFactory.Place(hud._compassText.rectTransform, new Vector2(0f, 0.5f), new Vector2(0f, 0.5f), new Vector2(82f, 0f), new Vector2(165f, 70f));
            hud._compass.gameObject.AddComponent<CanvasGroup>().alpha = 0.5f; // subtle: the portal is optional
            hud._compass.gameObject.SetActive(false);

            // Red arrow at the screen edge toward an attacker you cannot see (PlayerRig.Threat)
            hud._threat = UIFactory.Rect("ThreatArrow", safe);
            UIFactory.Place(hud._threat, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(90f, 90f));
            var threatColor = new Color(1f, 0.15f, 0.1f, 0.9f);
            var tShaft = UIFactory.CreateImage(hud._threat, "Shaft", threatColor);
            UIFactory.Place(tShaft.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -10f), new Vector2(14f, 50f));
            var tHead = UIFactory.CreateImage(hud._threat, "Head", threatColor);
            UIFactory.Place(tHead.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 18f), new Vector2(38f, 38f));
            tHead.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            hud._threat.gameObject.SetActive(false);

            // "+1 Hound's Fang": picture, words, fades by itself
            hud._lootToast = UIFactory.Panel(safe, "LootToast", new Color(0.02f, 0.05f, 0.1f, 0.85f), false).rectTransform;
            hud._lootToast.GetComponent<Outline>().effectColor = UIIcons.Gold;
            hud._lootGroup = hud._lootToast.gameObject.AddComponent<CanvasGroup>();
            hud._lootGroup.blocksRaycasts = false;
            hud._lootText = UIFactory.Label(hud._lootToast, "Text", "", 50, TextAnchor.MiddleLeft, Color.white);
            hud._lootText.fontStyle = FontStyle.Bold;
            hud._lootText.rectTransform.anchorMin = Vector2.zero;
            hud._lootText.rectTransform.anchorMax = Vector2.one;
            hud._lootText.rectTransform.offsetMin = new Vector2(130f, 0f);
            hud._lootText.rectTransform.offsetMax = new Vector2(-10f, 0f);
            hud._lootToast.gameObject.SetActive(false);
            hud._bagButton.gameObject.SetActive(false);
            hud._potionButton = UIFactory.CreateButton(actions, "PotionButton", "POTION\nx0", () => hud.PotionPressed?.Invoke(), 28);
            hud._potionButton.gameObject.SetActive(false);

            hud._bossBar = (RectTransform)BossHealthBar.Build(safe).transform;

            hud.ApplyLayout();
            hud.SetVisible(false);
            return hud;
        }

        private static readonly Color CrosshairIdle = new Color(1f, 1f, 1f, 0.75f);
        private static readonly Color CrosshairHot = new Color(1f, 0.3f, 0.25f, 1f);

        /// <summary>Everything from ScreenLayout, for the current canvas size.</summary>
        private void ApplyLayout()
        {
            var c = ((RectTransform)transform).rect.size;
            _laidOutFor = c;
            ScreenLayout.Apply(_status, ScreenLayout.StatusBlock(c));
            ScreenLayout.Apply((RectTransform)_statusButton.transform, ScreenLayout.StatusButton(c));
            ScreenLayout.Apply((RectTransform)_bagButton.transform, ScreenLayout.BagButton(c));
            ScreenLayout.Apply(_quest, ScreenLayout.Quest(c));
            ScreenLayout.Apply(_compass, ScreenLayout.Compass(c));
            ScreenLayout.Apply(_bossBar, ScreenLayout.BossBar(c));
            ScreenLayout.Apply(_crosshair.rectTransform, ScreenLayout.Crosshair(c));
            ScreenLayout.Apply(_centerFlash.rectTransform, ScreenLayout.CenterFlash(c));
            ScreenLayout.Apply(_blockText.rectTransform, ScreenLayout.BlockLabel(c));
            ScreenLayout.Apply((RectTransform)_potionButton.transform, ScreenLayout.Potion(c));
            ScreenLayout.Apply((RectTransform)Stick.transform, ScreenLayout.StickZone(c));
            ScreenLayout.Apply((RectTransform)Attack.transform, ScreenLayout.Attack(c));
            ScreenLayout.Apply((RectTransform)Block.transform, ScreenLayout.Block(c));
            ScreenLayout.Apply((RectTransform)Dodge.transform, ScreenLayout.Dodge(c));
            ScreenLayout.Apply(_lootToast, ScreenLayout.LootToast(c));
        }

        private void Update()
        {
            var c = ((RectTransform)transform).rect.size;
            if ((c - _laidOutFor).sqrMagnitude > 1f) ApplyLayout();
            if (_pulse == HudControl.Potion)
                _potionButton.transform.localScale = Vector3.one * (1f + 0.12f * Mathf.Abs(Mathf.Sin(Time.unscaledTime * 4f)));
            if (_bagAlert.gameObject.activeSelf) _bagAlert.localScale = Vector3.one * (1f + 0.15f * Mathf.Abs(Mathf.Sin(Time.unscaledTime * 4f)));
            var kb = Keyboard.current; // laptop: B opens the bag
            if (kb != null && kb.bKey.wasPressedThisFrame && _bagButton.gameObject.activeInHierarchy && _group.interactable) BagPressed?.Invoke();
        }

        /// <summary>A gold "!" on the BAG button: some weapon can be merged.</summary>
        public void SetBagAlert(bool on) => _bagAlert.gameObject.SetActive(on);

        /// <summary>Big "+1 Hound's Fang" with a weapon picture, fades out after a moment.</summary>
        public void ShowLoot(string text, Color color)
        {
            if (_lootIcon) Destroy(_lootIcon.gameObject);
            _lootIcon = UIIcons.Weapon(_lootToast, color, 90f);
            _lootIcon.anchorMin = _lootIcon.anchorMax = new Vector2(0f, 0.5f);
            _lootIcon.anchoredPosition = new Vector2(65f, 0f);
            _lootText.text = text;
            if (_lootRoutine != null) StopCoroutine(_lootRoutine);
            _lootRoutine = StartCoroutine(Loot());
        }

        private IEnumerator Loot()
        {
            _lootToast.gameObject.SetActive(true);
            for (float t = 0f; t < 2.6f; t += Time.unscaledDeltaTime)
            {
                _lootGroup.alpha = Mathf.Clamp01((2.6f - t) / 0.5f);
                _lootToast.localScale = Vector3.one * (1f + 0.2f * Mathf.Clamp01(1f - t / 0.2f));
                yield return null;
            }
            _lootToast.gameObject.SetActive(false);
            _lootRoutine = null;
        }

        /// <summary>Tutorial: this control throbs (None = stop).</summary>
        public void Pulse(HudControl control)
        {
            _pulse = control;
            Attack.Pulsing = control == HudControl.Attack;
            Block.Pulsing = control == HudControl.Block;
            Dodge.Pulsing = control == HudControl.Dodge;
            if (control != HudControl.Potion) _potionButton.transform.localScale = Vector3.one;
        }

        /// <summary>Canvas-space centre of a control (the tutorial card's arrow points there).</summary>
        public Vector2 ControlCentre(HudControl control)
        {
            var c = ((RectTransform)transform).rect.size;
            return control switch
            {
                HudControl.Stick => ScreenLayout.StickBase(c).center,
                HudControl.Look => new Vector2(c.x * 0.7f, c.y * 0.55f),
                HudControl.Attack => ScreenLayout.Attack(c).center,
                HudControl.Block => ScreenLayout.Block(c).center,
                HudControl.Dodge => ScreenLayout.Dodge(c).center,
                HudControl.Potion => ScreenLayout.Potion(c).center,
                _ => c * 0.5f
            };
        }

        /// <summary>ATTACK / BLOCK / DODGE / POTION shown and pressable (combat allowed).</summary>
        public void SetActionsVisible(bool visible)
        {
            _actions.alpha = visible ? 1f : 0f;
            _actions.blocksRaycasts = visible;
            _actions.interactable = visible;
        }

        private void OnEnable()
        {
            EventBus.Subscribe<PlayerVitalsChangedEvent>(OnVitals);
            EventBus.Subscribe<PlayerDamagedEvent>(OnDamaged);
            EventBus.Subscribe<CenterFlashEvent>(OnFlash);
            EventBus.Subscribe<QuestUpdatedEvent>(OnQuest);
            EventBus.Subscribe<PlayerBlockChangedEvent>(OnBlock);
            EventBus.Subscribe<AimChangedEvent>(OnAim);
        }

        private void OnDisable()
        {
            EventBus.Unsubscribe<PlayerVitalsChangedEvent>(OnVitals);
            EventBus.Unsubscribe<PlayerDamagedEvent>(OnDamaged);
            EventBus.Unsubscribe<CenterFlashEvent>(OnFlash);
            EventBus.Unsubscribe<QuestUpdatedEvent>(OnQuest);
            EventBus.Unsubscribe<PlayerBlockChangedEvent>(OnBlock);
            EventBus.Unsubscribe<AimChangedEvent>(OnAim);
        }

        private void OnAim(AimChangedEvent e)
        {
            _crosshair.color = e.InReach ? CrosshairHot : CrosshairIdle;
            _crosshair.rectTransform.localScale = Vector3.one * (e.InReach ? 1.25f : 1f);
        }

        public void SetVisible(bool visible)
        {
            _group.alpha = visible ? 1f : 0f;
            _group.blocksRaycasts = visible;
            _group.interactable = visible;
        }

        public void SetCombatHints(bool combat) => _crosshair.gameObject.SetActive(combat);

        /// <summary>Arrow to a Gate: <paramref name="angleDeg"/> = signed yaw from where the camera faces (+ = right).</summary>
        public void SetCompass(bool visible, float angleDeg = 0f, float meters = 0f, string label = "PORTAL")
        {
            if (_compass.gameObject.activeSelf != visible) _compass.gameObject.SetActive(visible);
            if (!visible) return;
            _compassArrow.localRotation = Quaternion.Euler(0f, 0f, -angleDeg);
            _compassText.text = $"{label}  {meters:0} m";
        }

        /// <summary>Red edge arrow toward an attacker: <paramref name="angleDeg"/> = signed yaw from the view (+ = right, ±180 = behind → bottom edge).</summary>
        public void SetThreat(bool visible, float angleDeg)
        {
            if (_threat.gameObject.activeSelf != visible) _threat.gameObject.SetActive(visible);
            if (!visible) return;
            var size = ((RectTransform)transform).rect.size;
            float a = angleDeg * Mathf.Deg2Rad;
            _threat.anchoredPosition = new Vector2(Mathf.Sin(a) * size.x * 0.44f, Mathf.Cos(a) * size.y * 0.4f);
            _threat.localRotation = Quaternion.Euler(0f, 0f, -angleDeg);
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
            UIFactory.SetButtonLabel(_potionButton, $"POTION\nx{potionCount}");
            _potionButton.interactable = potionCount > 0;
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
