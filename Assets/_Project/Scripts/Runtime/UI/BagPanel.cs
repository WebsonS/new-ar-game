using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// The weapon bag: one big tile per weapon stack (picture, stars, how many), tap a tile to hold that weapon, a big
    /// MERGE button once there are enough copies. The first tile is bare fists. B or Esc closes it. Few words: a
    /// six-year-old plays it from the pictures.
    /// </summary>
    public class BagPanel : MonoBehaviour
    {
        public struct Tile
        {
            public string Key;
            public string Name;
            public Color Color;
            public int Stars;
            public int Count;
            public bool Equipped;
            public bool CanMerge;
            public int MergeNeed; // copies needed for the next star, 0 = max stars
        }

        private RectTransform _grid;
        private int _openedFrame;
        private bool _open;

        public bool IsOpen => _open;
        /// <summary>A weapon tile was tapped: its key, or null for bare fists.</summary>
        public event Action<string> EquipPressed;
        public event Action<string> MergePressed;
        public event Action BookPressed;

        public static BagPanel Build(Transform canvasRoot)
        {
            var dim = UIFactory.CreateImage(canvasRoot, "BagPanel", new Color(0f, 0f, 0f, 0.7f), true);
            UIFactory.Stretch(dim.rectTransform);
            var p = dim.gameObject.AddComponent<BagPanel>();
            var panel = UIFactory.Panel(dim.transform, "Panel", UIFactory.PanelDark, true);
            UIFactory.Stretch(panel.rectTransform, 30f);

            var header = UIFactory.Rect("Header", panel.transform);
            UIFactory.Place(header, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(30f, -20f), new Vector2(400f, 140f));
            UIIcons.Bag(header, -140f, 0f, 100f); // measured from the middle of the header
            var title = UIFactory.Label(header, "Title", "BAG", 64, TextAnchor.MiddleLeft, UIFactory.SystemBlue);
            title.fontStyle = FontStyle.Bold;
            UIFactory.Place(title.rectTransform, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(140f, -20f), new Vector2(260f, 100f));

            var close = UIFactory.CreateButton(panel.transform, "Close", "X", () => p.Close(), 64);
            UIFactory.Place((RectTransform)close.transform, new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-24f, -24f), new Vector2(130f, 130f));
            var book = UIFactory.CreateButton(panel.transform, "Book", "BOOK", () => p.BookPressed?.Invoke(), 40);
            UIFactory.Place((RectTransform)book.transform, new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-174f, -34f), new Vector2(200f, 110f));

            p._grid = UIFactory.Rect("Tiles", panel.transform);
            p._grid.anchorMin = Vector2.zero;
            p._grid.anchorMax = Vector2.one;
            p._grid.offsetMin = new Vector2(30f, 30f);
            p._grid.offsetMax = new Vector2(-30f, -180f);
            dim.gameObject.SetActive(false);
            return p;
        }

        public void Open(IReadOnlyList<Tile> tiles, bool fistsEquipped)
        {
            if (!_open) _openedFrame = Time.frameCount;
            _open = true;
            gameObject.SetActive(true);
            transform.SetAsLastSibling();
            Canvas.ForceUpdateCanvases(); // the grid's size is needed below on the first open
            Rebuild(tiles, fistsEquipped);
        }

        public void Close()
        {
            _open = false;
            gameObject.SetActive(false);
        }

        private void Update()
        {
            var kb = Keyboard.current;
            if (kb == null || Time.frameCount == _openedFrame) return; // the B that opened it
            if (kb.bKey.wasPressedThisFrame || kb.escapeKey.wasPressedThisFrame) Close();
        }

        private void Rebuild(IReadOnlyList<Tile> tiles, bool fistsEquipped)
        {
            for (int i = _grid.childCount - 1; i >= 0; i--) Destroy(_grid.GetChild(i).gameObject);
            var area = _grid.rect.size;
            if (area.x < 10f || area.y < 10f) area = new Vector2(1000f, 1400f);
            bool portrait = area.y >= area.x;
            int n = tiles.Count + 1;
            int cols = Mathf.Min(n, portrait ? 3 : 5);
            int rows = Mathf.CeilToInt(n / (float)cols);
            float cw = area.x / Mathf.Max(3, cols);
            float ch = Mathf.Min(cw * 1.2f, area.y / rows);
            var size = new Vector2(cw - 16f, ch - 16f);

            for (int i = 0; i < n; i++)
            {
                var pos = new Vector2((i % cols + 0.5f) * cw, -(i / cols + 0.5f) * ch);
                if (i == 0) FistTile(pos, size, fistsEquipped);
                else WeaponTile(tiles[i - 1], pos, size);
            }
            if (tiles.Count == 0)
            {
                var hint = UIFactory.Label(_grid, "Empty", "Beat monsters\nto get weapons!", 56, TextAnchor.MiddleCenter, Color.white);
                UIFactory.Place(hint.rectTransform, new Vector2(0f, 1f), new Vector2(0.5f, 0.5f), new Vector2(area.x * 0.5f, -ch - 160f), new Vector2(area.x, 260f));
            }
        }

        private RectTransform TileBase(string name, Vector2 pos, Vector2 size, bool equipped, Action onTap)
        {
            var b = UIFactory.CreateButton(_grid, name, "", onTap, 20);
            var rt = (RectTransform)b.transform;
            UIFactory.Place(rt, new Vector2(0f, 1f), new Vector2(0.5f, 0.5f), pos, size);
            if (equipped)
            {
                var o = b.GetComponent<Outline>();
                o.effectColor = UIIcons.Gold;
                o.effectDistance = new Vector2(8f, -8f);
                b.GetComponent<Image>().color = new Color(0.2f, 0.18f, 0.05f, 0.95f);
                var hand = UIFactory.Label(rt, "InHand", "IN HAND", Mathf.RoundToInt(size.y * 0.07f), TextAnchor.UpperLeft, UIIcons.Gold);
                hand.fontStyle = FontStyle.Bold;
                UIFactory.Place(hand.rectTransform, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(12f, -8f), new Vector2(size.x, size.y * 0.1f));
            }
            return rt;
        }

        private void FistTile(Vector2 pos, Vector2 size, bool equipped)
        {
            var rt = TileBase("Fists", pos, size, equipped, () => EquipPressed?.Invoke(null));
            float s = Mathf.Min(size.x, size.y) * 0.36f;
            var fist = UIFactory.CreateImage(rt, "Fist", new Color(0.85f, 0.65f, 0.5f));
            UIFactory.Place(fist.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, size.y * 0.12f), new Vector2(s, s * 0.8f));
            for (int k = 0; k < 3; k++)
            {
                var line = UIFactory.CreateImage(fist.rectTransform, "Knuckle", new Color(0.5f, 0.35f, 0.28f));
                UIFactory.Place(line.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2((k - 1) * s * 0.25f, s * 0.15f), new Vector2(4f, s * 0.4f));
            }
            Words(rt, "FISTS", size, -0.25f, 0.1f, Color.white);
        }

        private void WeaponTile(Tile t, Vector2 pos, Vector2 size)
        {
            var key = t.Key;
            var rt = TileBase(t.Name, pos, size, t.Equipped, () => EquipPressed?.Invoke(key));
            float s = Mathf.Min(size.x, size.y);
            UIIcons.Weapon(rt, t.Color, s * 0.4f).anchoredPosition = new Vector2(0f, size.y * 0.2f);
            var count = UIFactory.Label(rt, "Count", $"x{t.Count}", Mathf.RoundToInt(s * 0.14f), TextAnchor.UpperRight, Color.white);
            count.fontStyle = FontStyle.Bold;
            UIFactory.Place(count.rectTransform, new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-12f, -8f), new Vector2(size.x * 0.5f, s * 0.18f));
            var stars = UIFactory.Rect("Stars", rt);
            UIFactory.Place(stars, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -size.y * 0.05f), Vector2.zero);
            UIIcons.Stars(stars, t.Stars, 0f, Mathf.Min(s * 0.1f, size.x / 6f));
            Words(rt, t.Name, size, -0.18f, 0.065f, new Color(1f, 1f, 1f, 0.8f));

            if (t.CanMerge)
            {
                var merge = UIFactory.CreateButton(rt, "Merge", "MERGE!", () => MergePressed?.Invoke(key), Mathf.RoundToInt(s * 0.1f));
                merge.GetComponent<Image>().color = new Color(0.15f, 0.55f, 0.2f, 1f);
                UIFactory.Place((RectTransform)merge.transform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 10f), new Vector2(size.x * 0.88f, size.y * 0.2f));
            }
            else if (t.MergeNeed > 0) // how close the next star is: "3 / 5"
                Words(rt, $"{t.Count} / {t.MergeNeed}", size, -0.38f, 0.08f, new Color(1f, 0.85f, 0.4f, 0.8f));
        }

        private static void Words(RectTransform tile, string text, Vector2 size, float y, float height, Color color)
        {
            var l = UIFactory.Label(tile, "Words", text, Mathf.RoundToInt(size.y * height * 0.9f), TextAnchor.MiddleCenter, color);
            l.resizeTextForBestFit = true;
            l.resizeTextMinSize = 14;
            l.resizeTextMaxSize = Mathf.RoundToInt(size.y * height * 0.9f);
            l.verticalOverflow = VerticalWrapMode.Truncate;
            UIFactory.Place(l.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, size.y * y), new Vector2(size.x - 16f, size.y * height));
        }
    }
}
