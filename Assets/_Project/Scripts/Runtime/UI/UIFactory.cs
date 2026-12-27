using System;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>Runtime uGUI builders so the slice needs no prefabs or TMP resources.</summary>
    public static class UIFactory
    {
        public static readonly Color SystemBlue = new Color(0.45f, 0.85f, 1f);
        public static readonly Color PanelDark = new Color(0.02f, 0.05f, 0.1f, 0.88f);
        public static readonly Color ButtonDark = new Color(0.06f, 0.16f, 0.26f, 0.95f);

        private static Font _font;

        public static Font DefaultFont
        {
            get
            {
                if (_font) return _font;
                _font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
                if (!_font) _font = Font.CreateDynamicFontFromOSFont("Arial", 32);
                return _font;
            }
        }

        public static Canvas CreateCanvas(string name, int sortOrder, Transform parent = null)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            if (parent) go.transform.SetParent(parent, false);
            var canvas = go.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = sortOrder;
            var scaler = go.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920, 1080); // landscape
            scaler.matchWidthOrHeight = 0.5f;
            return canvas;
        }

        private static Sprite _circle;

        /// <summary>A soft-edged white disc made at runtime (no sprite assets needed).</summary>
        public static Sprite Circle()
        {
            if (_circle) return _circle;
            const int n = 128;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false) { name = "UICircle", wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[n * n];
            for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
            {
                float dx = x + 0.5f - n * 0.5f, dy = y + 0.5f - n * 0.5f;
                float a = Mathf.Clamp01(n * 0.5f - Mathf.Sqrt(dx * dx + dy * dy));
                px[y * n + x] = new Color32(255, 255, 255, (byte)(a * 255));
            }
            tex.SetPixels32(px);
            tex.Apply();
            _circle = Sprite.Create(tex, new Rect(0, 0, n, n), new Vector2(0.5f, 0.5f), 100f);
            return _circle;
        }

        public static RectTransform Rect(string name, Transform parent)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            return (RectTransform)go.transform;
        }

        public static RectTransform Stretch(RectTransform rt, float padding = 0f)
        {
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = new Vector2(padding, padding);
            rt.offsetMax = new Vector2(-padding, -padding);
            return rt;
        }

        public static RectTransform Place(RectTransform rt, Vector2 anchor, Vector2 pivot, Vector2 pos, Vector2 size)
        {
            rt.anchorMin = anchor;
            rt.anchorMax = anchor;
            rt.pivot = pivot;
            rt.anchoredPosition = pos;
            rt.sizeDelta = size;
            return rt;
        }

        public static Image CreateImage(Transform parent, string name, Color color, bool raycast = false)
        {
            var rt = Rect(name, parent);
            var img = rt.gameObject.AddComponent<Image>();
            img.color = color;
            img.raycastTarget = raycast;
            return img;
        }

        public static Image Panel(Transform parent, string name, Color color, bool blocksInput, bool border = true)
        {
            var img = CreateImage(parent, name, color, blocksInput);
            if (border)
            {
                var o = img.gameObject.AddComponent<Outline>();
                o.effectColor = new Color(SystemBlue.r, SystemBlue.g, SystemBlue.b, 0.9f);
                o.effectDistance = new Vector2(3, -3);
            }
            return img;
        }

        public static Text Label(Transform parent, string name, string text, int size, TextAnchor anchor, Color color)
        {
            var rt = Rect(name, parent);
            var t = rt.gameObject.AddComponent<Text>();
            t.font = DefaultFont;
            t.text = text;
            t.fontSize = size;
            t.alignment = anchor;
            t.color = color;
            t.raycastTarget = false;
            t.horizontalOverflow = HorizontalWrapMode.Wrap;
            t.verticalOverflow = VerticalWrapMode.Overflow;
            t.supportRichText = true;
            return t;
        }

        public static Button CreateButton(Transform parent, string name, string label, Action onClick, int fontSize = 40)
        {
            var img = CreateImage(parent, name, ButtonDark, true);
            var o = img.gameObject.AddComponent<Outline>();
            o.effectColor = SystemBlue;
            o.effectDistance = new Vector2(2, -2);
            var btn = img.gameObject.AddComponent<Button>();
            var colors = btn.colors;
            colors.highlightedColor = new Color(0.8f, 0.95f, 1f);
            colors.pressedColor = new Color(0.5f, 0.8f, 1f);
            colors.disabledColor = new Color(0.4f, 0.4f, 0.4f, 0.6f);
            btn.colors = colors;
            var t = Label(img.transform, "Label", label, fontSize, TextAnchor.MiddleCenter, Color.white);
            Stretch(t.rectTransform);
            if (onClick != null) btn.onClick.AddListener(() => onClick());
            return btn;
        }

        public static void SetButtonLabel(Button b, string text)
        {
            var t = b.GetComponentInChildren<Text>();
            if (t) t.text = text;
        }

        /// <summary>Horizontal bar. Returns the fill image; call SetFill to update.</summary>
        public static Image Bar(Transform parent, string name, Color fillColor, out Text label)
        {
            var bg = CreateImage(parent, name, new Color(0f, 0f, 0f, 0.6f));
            var o = bg.gameObject.AddComponent<Outline>();
            o.effectColor = new Color(1f, 1f, 1f, 0.25f);
            var fill = CreateImage(bg.transform, "Fill", fillColor);
            Stretch(fill.rectTransform);
            label = Label(bg.transform, "Value", "", 26, TextAnchor.MiddleCenter, Color.white);
            Stretch(label.rectTransform);
            return fill;
        }

        public static void SetFill(Image fill, float t)
        {
            var rt = fill.rectTransform;
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = new Vector2(Mathf.Clamp01(t), 1f);
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
        }
    }
}
