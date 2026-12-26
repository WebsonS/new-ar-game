using UnityEngine;

namespace MonarkX.Logic
{
    /// <summary>
    /// Where every HUD element sits, in canvas units with the origin at the bottom-left (CanvasScaler 1080×1920,
    /// match 0.5, so a 1920×1080 landscape screen is a 1920×1080 canvas). One place, so the System messages and the
    /// tutorial card provably never cover the bars, buttons, crosshair or stick (see HallTests).
    /// </summary>
    public static class ScreenLayout
    {
        private static bool Portrait(Vector2 c) => c.y >= c.x;

        public static Rect StatusBlock(Vector2 c) => new Rect(24f, c.y - 244f, 470f, 220f);
        public static Rect StatusButton(Vector2 c) => new Rect(24f, c.y - 336f, 200f, 78f);
        public static Rect BagButton(Vector2 c) => new Rect(234f, c.y - 376f, 160f, 118f);
        public static Rect Quest(Vector2 c) => new Rect(c.x - 454f, c.y - 174f, 430f, 150f);
        public static Rect Compass(Vector2 c) => new Rect(c.x * 0.5f - 125f, c.y - 336f, 250f, 78f);
        public static Rect BossBar(Vector2 c) => new Rect(c.x * 0.5f - 430f, c.y - 420f, 860f, 70f);
        public static Rect Crosshair(Vector2 c) => new Rect(c.x * 0.5f - 50f, c.y * 0.5f - 50f, 100f, 100f);
        public static Rect Potion(Vector2 c) => new Rect(c.x - 330f, 40f, 300f, 110f);
        /// <summary>The move stick's base at rest (it follows the thumb inside the bottom-left zone).</summary>
        public static Rect StickBase(Vector2 c) => new Rect(70f, 90f, 260f, 260f);

        /// <summary>"+1 Hound's Fang": under the top HUD, where the tutorial card was (no loot drops during the tutorial).</summary>
        public static Rect LootToast(Vector2 c) => Portrait(c)
            ? new Rect(c.x * 0.5f - 350f, c.y - 560f, 700f, 120f)
            : new Rect(c.x * 0.5f - 350f, c.y - 250f, 700f, 110f);

        public static Rect CenterFlash(Vector2 c) => Portrait(c)
            ? new Rect(c.x * 0.5f - 450f, c.y * 0.5f + 150f, 900f, 100f)
            : new Rect(c.x * 0.5f + 80f, c.y * 0.5f - 50f, 700f, 100f); // landscape: right of the crosshair, under the boss bar

        public static Rect BlockLabel(Vector2 c) => Portrait(c)
            ? new Rect(c.x * 0.5f - 250f, c.y * 0.5f + 55f, 500f, 60f)
            : new Rect(c.x * 0.5f - 580f, c.y * 0.5f - 30f, 500f, 60f);

        public static Rect Hints(Vector2 c) => Portrait(c)
            ? new Rect(360f, 165f, c.x - 380f, 90f)  // right of the stick, above the potion button
            : new Rect(c.x * 0.5f - 450f, 160f, 900f, 44f);

        /// <summary>The System message band: above the hints and the stick, below the crosshair. Messages grow up to its height.</summary>
        public static Rect Message(Vector2 c)
        {
            float bottom = Portrait(c) ? c.y * 0.36f + 20f : 220f;
            float width = Portrait(c) ? c.x - 80f : 900f;
            float top = Crosshair(c).yMin - 10f;
            return new Rect(c.x * 0.5f - width * 0.5f, bottom, width, Mathf.Clamp(top - bottom, 120f, 200f));
        }

        /// <summary>The tutorial card: under the top HUD blocks and the boss bar, above the centre flash.</summary>
        public static Rect TutorialCard(Vector2 c)
        {
            if (!Portrait(c)) return new Rect(c.x * 0.5f - 440f, c.y - 250f, 880f, 230f);
            float top = BossBar(c).yMin - 10f;
            float height = Mathf.Clamp(top - (CenterFlash(c).yMax + 10f), 160f, 300f);
            return new Rect(40f, top - height, c.x - 80f, height);
        }

        /// <summary>Puts a RectTransform at a layout rect (bottom-left anchored, so call again when the canvas size changes).</summary>
        public static void Apply(RectTransform rt, Rect r)
        {
            rt.anchorMin = rt.anchorMax = Vector2.zero;
            rt.pivot = Vector2.zero;
            rt.anchoredPosition = r.position;
            rt.sizeDelta = r.size;
        }
    }
}
