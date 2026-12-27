using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>Picture icons drawn from plain UI rectangles (no sprite assets): a weapon, a star row, a bag.</summary>
    public static class UIIcons
    {
        public static readonly Color Gold = new Color(1f, 0.85f, 0.25f);

        /// <summary>HDR colour → displayable UI colour (brightest channel at 1).</summary>
        public static Color Ui(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m, 1f);
        }

        private static Image Bar(Transform parent, string name, Color c, float x, float y, float w, float h, float rot = 0f)
        {
            var img = UIFactory.CreateImage(parent, name, c);
            UIFactory.Place(img.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(x, y), new Vector2(w, h));
            img.rectTransform.localRotation = Quaternion.Euler(0f, 0f, rot);
            return img;
        }

        /// <summary>A diagonal blade with a guard and a grip, <paramref name="size"/> units square, centred in the parent.</summary>
        public static RectTransform Weapon(Transform parent, Color color, float size)
        {
            var root = UIFactory.Rect("WeaponIcon", parent);
            UIFactory.Place(root, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(size, size));
            root.localRotation = Quaternion.Euler(0f, 0f, -45f); // blade up-right
            float s = size;
            Bar(root, "Blade", Ui(color), 0f, 0.12f * s, 0.16f * s, 0.7f * s);
            Bar(root, "Tip", Ui(color), 0f, 0.47f * s, 0.113f * s, 0.113f * s, 45f);
            Bar(root, "Edge", new Color(1f, 1f, 1f, 0.7f), -0.03f * s, 0.12f * s, 0.035f * s, 0.62f * s);
            Bar(root, "Guard", new Color(0.75f, 0.7f, 0.6f), 0f, -0.24f * s, 0.42f * s, 0.07f * s);
            Bar(root, "Grip", new Color(0.35f, 0.22f, 0.12f), 0f, -0.36f * s, 0.1f * s, 0.2f * s);
            return root;
        }

        /// <summary>A gold star (two crossed squares), centred at (x, y).</summary>
        public static void Star(Transform parent, float x, float y, float size)
        {
            Bar(parent, "StarA", Gold, x, y, size * 0.7f, size * 0.7f);
            Bar(parent, "StarB", Gold, x, y, size * 0.7f, size * 0.7f, 45f);
        }

        /// <summary><paramref name="count"/> stars in a centred row at height y.</summary>
        public static void Stars(Transform parent, int count, float y, float size)
        {
            float gap = size * 1.05f;
            for (int i = 0; i < count; i++) Star(parent, (i - (count - 1) * 0.5f) * gap, y, size);
        }

        /// <summary>A brown satchel with a handle, <paramref name="size"/> units square, centred at (x, y).</summary>
        public static void Bag(Transform parent, float x, float y, float size)
        {
            float s = size;
            var strap = new Color(0.45f, 0.28f, 0.14f);
            Bar(parent, "HandleL", strap, x - 0.22f * s, y + 0.25f * s, 0.08f * s, 0.25f * s);
            Bar(parent, "HandleR", strap, x + 0.22f * s, y + 0.25f * s, 0.08f * s, 0.25f * s);
            Bar(parent, "HandleTop", strap, x, y + 0.36f * s, 0.52f * s, 0.08f * s);
            Bar(parent, "Body", new Color(0.7f, 0.45f, 0.22f), x, y - 0.1f * s, 0.85f * s, 0.6f * s);
            Bar(parent, "Flap", new Color(0.55f, 0.34f, 0.16f), x, y + 0.12f * s, 0.85f * s, 0.18f * s);
            Bar(parent, "Clasp", Gold, x, y + 0.02f * s, 0.14f * s, 0.12f * s);
        }
    }
}
