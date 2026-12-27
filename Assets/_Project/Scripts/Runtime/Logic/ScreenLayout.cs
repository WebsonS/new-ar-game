using UnityEngine;

namespace MonarkX.Logic
{
    /// <summary>
    /// Where every HUD element sits, in canvas units with the origin at the bottom-left. The game is landscape only
    /// (CanvasScaler 1920×1080, match 0.5): a 1920×1080 screen is a 1920×1080 canvas, a 2400×1080 phone about 2147×966.
    /// Top-left: level, HP, stamina, XP, the minimap under them. Top-centre: target bar, loot. Top-right: STATUS + BAG,
    /// quest under them. Bottom-left: the floating move stick (its zone stops under the minimap). Bottom-right: ATTACK / BLOCK / DODGE / POTION in a thumb arc.
    /// One place, so the System messages and the tutorial card provably never cover the bars or controls (see PlayTests).
    /// </summary>
    public static class ScreenLayout
    {
        private const float M = 24f; // screen-edge margin
        private const float LeftBlockRight = 494f; // StatusBlock.xMax
        private static float TopCentreWidth(Vector2 c, float max) => Mathf.Min(max, c.x - 2f * (LeftBlockRight + 20f));

        // ---------- top ----------
        public static Rect StatusBlock(Vector2 c) => new Rect(M, c.y - M - 200f, 470f, 200f);
        public static Rect BagButton(Vector2 c) => new Rect(c.x - M - 150f, c.y - M - 118f, 150f, 118f);
        public static Rect StatusButton(Vector2 c) => new Rect(BagButton(c).xMin - 16f - 200f, c.y - M - 90f, 200f, 90f);
        public static Rect Quest(Vector2 c) => new Rect(c.x - M - 430f, BagButton(c).yMin - 12f - 150f, 430f, 150f);
        /// <summary>Debug POV button (Editor / development builds), under the quest.</summary>
        public static Rect DebugPov(Vector2 c) => new Rect(c.x - M - 300f, Quest(c).yMin - 10f - 70f, 300f, 70f);

        public static Rect BossBar(Vector2 c)
        {
            float w = TopCentreWidth(c, 860f);
            return new Rect(c.x * 0.5f - w * 0.5f, c.y - M - 70f, w, 70f);
        }

        /// <summary>The round minimap (MapView), under the status block.</summary>
        public static Rect Minimap(Vector2 c)
        {
            const float d = 260f;
            return new Rect(M, StatusBlock(c).yMin - 12f - d, d, d);
        }

        /// <summary>"+1 Hound's Fang": under the target bar.</summary>
        public static Rect LootToast(Vector2 c)
        {
            float w = TopCentreWidth(c, 700f);
            return new Rect(c.x * 0.5f - w * 0.5f, BossBar(c).yMin - 10f - 110f, w, 110f);
        }

        // ---------- centre ----------
        public static Rect Crosshair(Vector2 c) => new Rect(c.x * 0.5f - 50f, c.y * 0.5f - 50f, 100f, 100f);
        public static Rect CenterFlash(Vector2 c) => new Rect(c.x * 0.5f - 400f, c.y * 0.5f + 60f, 800f, 100f);
        public static Rect BlockLabel(Vector2 c) => new Rect(c.x * 0.5f - 250f, c.y * 0.5f - 120f, 500f, 60f);

        // ---------- bottom-left: move stick ----------
        /// <summary>Where a thumb may land to place the floating stick: the lower-left 45 % of the screen, up to the minimap.</summary>
        public static Rect StickZone(Vector2 c) => new Rect(0f, 0f, c.x * 0.45f, Mathf.Min(c.y * 0.55f, Minimap(c).yMin - 10f));
        /// <summary>The stick's base at rest (it jumps under the thumb anywhere in StickZone).</summary>
        public static Rect StickBase(Vector2 c) => new Rect(70f, 60f, 220f, 220f);

        // ---------- bottom-right: action buttons (thumb arc round ATTACK in the corner) ----------
        public static Rect Attack(Vector2 c) => new Rect(c.x - 290f, 50f, 240f, 240f);
        public static Rect Block(Vector2 c) => new Rect(c.x - 470f, 60f, 160f, 160f);
        public static Rect Dodge(Vector2 c) => new Rect(c.x - 450f, 250f, 150f, 150f);
        public static Rect Potion(Vector2 c) => new Rect(c.x - 250f, 320f, 150f, 130f);

        /// <summary>The System message band, centre-low: between the stick and the buttons, under the block label.</summary>
        public static Rect Message(Vector2 c)
        {
            float w = Mathf.Min(900f, 2f * (Block(c).xMin - 20f - c.x * 0.5f));
            const float bottom = 150f;
            float h = Mathf.Clamp(BlockLabel(c).yMin - 10f - bottom, 120f, 200f);
            return new Rect(c.x * 0.5f - w * 0.5f, bottom, w, h);
        }

        /// <summary>
        /// The tutorial card, top-centre. It shares that spot with the target bar and loot toast, which never
        /// show during the tutorial (no monsters yet, the training crystals have no bar).
        /// </summary>
        public static Rect TutorialCard(Vector2 c)
        {
            float w = TopCentreWidth(c, 880f);
            return new Rect(c.x * 0.5f - w * 0.5f, c.y - M - 230f, w, 230f);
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
