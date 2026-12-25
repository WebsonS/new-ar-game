using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>Generic modal: title, body, one or two buttons. Used for Safety and break reminders.</summary>
    public class PromptPanel : MonoBehaviour
    {
        private Text _title;
        private Text _body;
        private Button _primary;
        private Button _secondary;
        private int _result = -1;

        public static PromptPanel Build(Transform canvasRoot, string name)
        {
            var dim = UIFactory.CreateImage(canvasRoot, name, new Color(0, 0, 0, 0.65f), true);
            UIFactory.Stretch(dim.rectTransform);
            var p = dim.gameObject.AddComponent<PromptPanel>();

            var panel = UIFactory.Panel(dim.transform, "Panel", UIFactory.PanelDark, true);
            UIFactory.Place(panel.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(940, 1180));

            p._title = UIFactory.Label(panel.transform, "Title", "", 52, TextAnchor.UpperCenter, UIFactory.SystemBlue);
            UIFactory.Place(p._title.rectTransform, new Vector2(0.5f, 1), new Vector2(0.5f, 1), new Vector2(0, -40), new Vector2(860, 80));
            p._title.fontStyle = FontStyle.Bold;

            p._body = UIFactory.Label(panel.transform, "Body", "", 38, TextAnchor.UpperLeft, Color.white);
            var brt = p._body.rectTransform;
            brt.anchorMin = Vector2.zero;
            brt.anchorMax = Vector2.one;
            brt.offsetMin = new Vector2(50, 200);
            brt.offsetMax = new Vector2(-50, -150);

            p._primary = UIFactory.CreateButton(panel.transform, "Primary", "OK", () => p._result = 0, 40);
            UIFactory.Place((RectTransform)p._primary.transform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, 50), new Vector2(620, 120));
            p._secondary = UIFactory.CreateButton(panel.transform, "Secondary", "", () => p._result = 1, 34);
            UIFactory.Place((RectTransform)p._secondary.transform, new Vector2(0.5f, 0), new Vector2(0.5f, 0), new Vector2(0, -90), new Vector2(620, 100));
            p._secondary.gameObject.SetActive(false);

            dim.gameObject.SetActive(false);
            return p;
        }

        /// <summary>Shows the prompt and yields until a button is pressed. Result: 0 primary, 1 secondary.</summary>
        public IEnumerator Show(string title, string body, string primary, string secondary = null)
        {
            _title.text = title;
            _body.text = body;
            UIFactory.SetButtonLabel(_primary, primary);
            bool hasSecondary = !string.IsNullOrEmpty(secondary);
            _secondary.gameObject.SetActive(hasSecondary);
            if (hasSecondary)
            {
                UIFactory.SetButtonLabel(_secondary, secondary);
                ((RectTransform)_primary.transform).anchoredPosition = new Vector2(0, 170);
                ((RectTransform)_secondary.transform).anchoredPosition = new Vector2(0, 50);
            }
            else ((RectTransform)_primary.transform).anchoredPosition = new Vector2(0, 50);

            _result = -1;
            gameObject.SetActive(true);
            transform.SetAsLastSibling();
            while (_result < 0) yield return null;
            gameObject.SetActive(false);
        }

        public int LastResult => _result;
    }
}
