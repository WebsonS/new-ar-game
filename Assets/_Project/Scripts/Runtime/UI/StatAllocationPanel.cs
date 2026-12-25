using System.Collections;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>Status window: spend stat points with live preview of derived values (formulas from DerivedStats).</summary>
    public class StatAllocationPanel : MonoBehaviour
    {
        private static readonly string[] Names = { "STRENGTH", "AGILITY", "VITALITY", "INTELLIGENCE", "PERCEPTION" };

        private static readonly string[] Blurbs =
        {
            "Punch damage", "Attack speed · dodge · crit", "HP · defense · block", "Mana · mana regen", "Crit · danger sense"
        };

        private PlayerProgression _progression;
        private StatCoefficients _coefficients;
        private StatBlock _pending;
        private Text _header, _points, _summary;
        private readonly Text[] _values = new Text[StatBlock.Count];
        private readonly Text[] _effects = new Text[StatBlock.Count];
        private readonly Button[] _plus = new Button[StatBlock.Count];
        private readonly Button[] _minus = new Button[StatBlock.Count];
        private Button _confirm;
        private bool _closed;

        public static StatAllocationPanel Build(Transform canvasRoot)
        {
            var dim = UIFactory.CreateImage(canvasRoot, "StatusWindow", new Color(0, 0, 0, 0.6f), true);
            UIFactory.Stretch(dim.rectTransform);
            var p = dim.gameObject.AddComponent<StatAllocationPanel>();

            var panel = UIFactory.Panel(dim.transform, "Panel", UIFactory.PanelDark, true);
            UIFactory.Place(panel.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(1000, 1560));

            p._header = UIFactory.Label(panel.transform, "Header", "STATUS", 50, TextAnchor.UpperCenter, UIFactory.SystemBlue);
            UIFactory.Place(p._header.rectTransform, new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -30), new Vector2(940, 130));
            p._points = UIFactory.Label(panel.transform, "Points", "", 38, TextAnchor.UpperCenter, Color.white);
            UIFactory.Place(p._points.rectTransform, new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -170), new Vector2(940, 50));

            for (int i = 0; i < StatBlock.Count; i++)
            {
                int index = i;
                float y = -250 - i * 170;
                var row = UIFactory.CreateImage(panel.transform, "Row_" + Names[i], new Color(1, 1, 1, 0.04f));
                UIFactory.Place(row.rectTransform, new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, y), new Vector2(940, 150));

                var name = UIFactory.Label(row.transform, "Name", $"{Names[i]}\n<size=24><color=#9fb8c8>{Blurbs[i]}</color></size>", 34, TextAnchor.UpperLeft, Color.white);
                UIFactory.Place(name.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(20, -12), new Vector2(420, 80));
                p._values[i] = UIFactory.Label(row.transform, "Value", "5", 48, TextAnchor.MiddleCenter, Color.white);
                UIFactory.Place(p._values[i].rectTransform, new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(520, 10), new Vector2(200, 70));
                p._effects[i] = UIFactory.Label(row.transform, "Effect", "", 24, TextAnchor.LowerLeft, UIFactory.SystemBlue);
                UIFactory.Place(p._effects[i].rectTransform, new Vector2(0, 0), new Vector2(0, 0), new Vector2(20, 10), new Vector2(640, 40));

                p._minus[i] = UIFactory.CreateButton(row.transform, "Minus", "-", () => p.Change(index, -1), 54);
                UIFactory.Place((RectTransform)p._minus[i].transform, new Vector2(1, 0.5f), new Vector2(1, 0.5f), new Vector2(-140, 0), new Vector2(110, 110));
                p._plus[i] = UIFactory.CreateButton(row.transform, "Plus", "+", () => p.Change(index, +1), 54);
                UIFactory.Place((RectTransform)p._plus[i].transform, new Vector2(1, 0.5f), new Vector2(1, 0.5f), new Vector2(-16, 0), new Vector2(110, 110));
            }

            p._summary = UIFactory.Label(panel.transform, "Summary", "", 28, TextAnchor.UpperLeft, new Color(0.85f, 0.92f, 1f));
            UIFactory.Place(p._summary.rectTransform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 170), new Vector2(920, 140));

            p._confirm = UIFactory.CreateButton(panel.transform, "Confirm", "CONFIRM", p.Confirm, 40);
            UIFactory.Place((RectTransform)p._confirm.transform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(-220, 40), new Vector2(400, 110));
            var later = UIFactory.CreateButton(panel.transform, "Later", "LATER", () => p._closed = true, 40);
            UIFactory.Place((RectTransform)later.transform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(220, 40), new Vector2(400, 110));

            dim.gameObject.SetActive(false);
            return p;
        }

        /// <summary>Opens the panel and yields until Confirm or Later.</summary>
        public IEnumerator Open(PlayerProgression progression, StatCoefficients coefficients, bool isLevelUp)
        {
            _progression = progression;
            _coefficients = coefficients;
            _pending = default;
            _closed = false;
            _header.text = isLevelUp
                ? $"LEVEL UP!\n<size=34>You reached Level {progression.Level}</size>"
                : $"STATUS\n<size=34>Lv. {progression.Level} · {progression.Title}</size>";
            Refresh();
            gameObject.SetActive(true);
            transform.SetAsLastSibling();
            while (!_closed) yield return null;
            gameObject.SetActive(false);
        }

        private void Change(int index, int delta)
        {
            var type = (StatType)index;
            int current = _pending.Get(type);
            int remaining = _progression.UnspentStatPoints - _pending.Total;
            if (delta > 0 && remaining <= 0) return;
            if (delta < 0 && current <= 0) return;
            _pending = _pending.Add(type, delta);
            Refresh();
        }

        private void Confirm()
        {
            if (_pending.Total > 0) _progression.ApplyAllocation(_pending);
            _pending = default;
            _closed = true;
        }

        private void Refresh()
        {
            int remaining = _progression.UnspentStatPoints - _pending.Total;
            _points.text = remaining > 0 ? $"Available points: <color=#ffd54a>{remaining}</color>" : "Available points: 0";
            var preview = DerivedStats.Compute(_progression.Stats + _pending, _progression.Level, _coefficients);
            for (int i = 0; i < StatBlock.Count; i++)
            {
                var type = (StatType)i;
                int add = _pending.Get(type);
                _values[i].text = add > 0
                    ? $"{_progression.Stats.Get(type) + add}<size=30><color=#7fe3ff> (+{add})</color></size>"
                    : _progression.Stats.Get(type).ToString();
                _effects[i].text = preview.Describe(type);
                _plus[i].interactable = remaining > 0;
                _minus[i].interactable = add > 0;
            }
            _summary.text =
                $"HP {preview.MaxHp}   MP {preview.MaxMana}   Power {preview.PhysicalPower}   Def {preview.Defense}\n" +
                $"Crit {preview.CritChance:P1}   Cooldown {preview.AttackCooldown:0.00}s   Dodge step {preview.DodgeDistance:0.00} m";
            _confirm.interactable = true;
        }
    }
}
