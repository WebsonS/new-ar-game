using System.Collections.Generic;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace MonarkX.UI
{
    /// <summary>
    /// The dungeon map: works like a GTA radar, looks like the System (dark glass, thin cyan edges, gold for the Gate).
    /// Minimap (top-left, ScreenLayout.Minimap): heading-up, ~60 m around the player, zooms out while running; the Gate
    /// blip clamps to the rim when far; red dots = aggressive or near enemies; a gold GPS route along the cavern path.
    /// Tap it (laptop: M) → full-screen map: north-up (north = deeper into the dungeon), drag to pan, pinch / wheel to zoom,
    /// fog of war over unexplored ground (the Gate and its route always show). Pauses unless a fight is on.
    /// The terrain is painted once into a Texture2D from the CavernPlan; per frame only RectTransforms move.
    /// </summary>
    public class MapView : MonoBehaviour, IPointerClickHandler
    {
        private const float Ppm = 2f;      // terrain texture pixels per metre
        private const float Margin = 4f;   // metres of map round the dungeon's bounds
        private static readonly Color32 Void = new Color32(0, 0, 0, 0), Floor = new Color32(16, 30, 46, 235),
            Corridor = new Color32(26, 50, 72, 245), Rock = new Color32(4, 8, 14, 235), Edge = new Color32(90, 200, 255, 255),
            Glint = new Color32(150, 235, 255, 255), Fogged = new Color32(1, 3, 8, 225), Clear = new Color32(0, 0, 0, 0);
        private static readonly Color EnemyRed = new Color(1f, 0.2f, 0.15f);

        /// <summary>World positions of enemies to show (the director refills it every frame).</summary>
        public readonly List<Vector3> Enemies = new List<Vector3>();
        /// <summary>A fight is on: the full map opens without pausing.</summary>
        public bool InFight;
        public Camera Viewer;

        private Transform _space; // the hall (or realm): map coordinates are its local (x, z)
        private Vector2 _min, _max;
        private Texture2D _terrain, _fogTex;
        private FogGrid _fog;
        private bool _fogDirty, _shown, _paused;
        private readonly List<Vector2> _path = new List<Vector2>(), _route = new List<Vector2>(), _routeUv = new List<Vector2>();
        private Vector2 _routeFrom, _routeGoal, _revealedAt, _lastPos;
        private bool _routeValid;
        private float _view = MapMath.RadarMetres;
        private Transform _goal;
        private string _goalLabel = "";
        private int _shownMetres = -1;
        private readonly List<Image> _goalTint = new List<Image>();
        private Color _goalColor = UIIcons.Gold;

        private CanvasGroup _group;
        private RectTransform _mask, _content, _goalMini, _goalPointer, _north;
        private RawImage _terrainMini;
        private MapLine _routeMini;
        private Text _distance;
        private readonly List<Image> _dots = new List<Image>();

        private RectTransform _full, _frame, _fContent, _fPlayer, _fGoal;
        private RawImage _terrainFull, _fogFull;
        private MapLine _routeFull;
        private float _zoom = 1f;
        private Vector2 _pan, _fitFor;

        public bool IsOpen => _full && _full.gameObject.activeSelf;

        /// <summary>The minimap (HudView places it) and the hidden full-screen map, both under the HUD's safe area.</summary>
        public static MapView Build(RectTransform parent)
        {
            var root = UIFactory.Rect("Minimap", parent);
            root.gameObject.AddComponent<Canvas>(); // own batch: it moves every frame
            root.gameObject.AddComponent<GraphicRaycaster>();
            var map = root.gameObject.AddComponent<MapView>();
            map._group = root.gameObject.AddComponent<CanvasGroup>();

            var ring = UIFactory.CreateImage(root, "Ring", new Color(UIFactory.SystemBlue.r, UIFactory.SystemBlue.g, UIFactory.SystemBlue.b, 0.85f));
            ring.sprite = UIFactory.Circle();
            UIFactory.Stretch(ring.rectTransform);
            var mask = UIFactory.CreateImage(root, "Mask", new Color(0.02f, 0.05f, 0.1f, 0.8f), true); // raycast: tap opens the map
            mask.sprite = UIFactory.Circle();
            UIFactory.Stretch(mask.rectTransform, 4f);
            mask.gameObject.AddComponent<Mask>().showMaskGraphic = true;
            map._mask = mask.rectTransform;

            map._content = UIFactory.Rect("Terrain", map._mask);
            map._content.anchorMin = map._content.anchorMax = new Vector2(0.5f, 0.5f);
            map._terrainMini = map._content.gameObject.AddComponent<RawImage>();
            map._terrainMini.raycastTarget = false;
            map._routeMini = MapLine.Build(map._content, map._routeUv, 7f);

            map._north = UIFactory.Label(map._mask, "N", "N", 22, TextAnchor.MiddleCenter, UIFactory.SystemBlue).rectTransform;
            UIFactory.Place(map._north, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(30f, 30f));
            map._goalMini = map.GateIcon(map._mask, 34f, out map._goalPointer);
            Arrow(root, 34f);
            map._distance = UIFactory.Label(root, "Distance", "", 20, TextAnchor.MiddleCenter, Color.white);
            UIFactory.Place(map._distance.rectTransform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f), new Vector2(0f, 18f), new Vector2(220f, 28f));
            map._distance.gameObject.AddComponent<Shadow>().effectDistance = new Vector2(2f, -2f);

            map.BuildFull(parent);
            map.SetShown(false);
            return map;
        }

        private void BuildFull(RectTransform parent)
        {
            _full = UIFactory.Rect("DungeonMap", parent);
            UIFactory.Stretch(_full);
            var back = UIFactory.CreateImage(_full, "Backdrop", new Color(0.01f, 0.02f, 0.05f, 0.93f), true);
            UIFactory.Stretch(back.rectTransform, -200f);
            var backButton = back.gameObject.AddComponent<Button>(); // tap outside the map closes it
            backButton.transition = Selectable.Transition.None;
            backButton.onClick.AddListener(Close);

            var title = UIFactory.Label(_full, "Title", "DUNGEON MAP", 40, TextAnchor.UpperLeft, UIFactory.SystemBlue);
            title.fontStyle = FontStyle.Bold;
            UIFactory.Place(title.rectTransform, new Vector2(0f, 1f), new Vector2(0f, 1f), new Vector2(40f, -28f), new Vector2(700f, 60f));
            var close = UIFactory.CreateButton(_full, "Close", "CLOSE", Close, 30);
            UIFactory.Place((RectTransform)close.transform, new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-24f, -20f), new Vector2(200f, 80f));

            var frame = UIFactory.Panel(_full, "Frame", new Color(0f, 0f, 0f, 0.35f), true);
            _frame = frame.rectTransform;
            _frame.anchorMin = Vector2.zero;
            _frame.anchorMax = Vector2.one;
            _frame.offsetMin = new Vector2(40f, 90f);
            _frame.offsetMax = new Vector2(-40f, -110f);
            frame.gameObject.AddComponent<RectMask2D>();
            frame.gameObject.AddComponent<MapPan>().Map = this;

            _fContent = UIFactory.Rect("Terrain", _frame);
            _fContent.anchorMin = _fContent.anchorMax = new Vector2(0.5f, 0.5f);
            _terrainFull = _fContent.gameObject.AddComponent<RawImage>();
            _terrainFull.raycastTarget = false;
            _fogFull = UIFactory.Rect("Fog", _fContent).gameObject.AddComponent<RawImage>();
            UIFactory.Stretch(_fogFull.rectTransform);
            _fogFull.raycastTarget = false;
            _routeFull = MapLine.Build(_fContent, _routeUv, 5f);
            _fGoal = GateIcon(_fContent, 40f, out _);
            _fPlayer = Arrow(_fContent, 40f);
            _fGoal.anchorMin = _fGoal.anchorMax = _fPlayer.anchorMin = _fPlayer.anchorMax = Vector2.zero;

            // legend, bottom-left
            float x = 60f;
            void Item(RectTransform icon, string word)
            {
                icon.anchorMin = icon.anchorMax = Vector2.zero;
                icon.anchoredPosition = new Vector2(x, 45f);
                var t = UIFactory.Label(_full, word, word, 24, TextAnchor.MiddleLeft, Color.white);
                UIFactory.Place(t.rectTransform, Vector2.zero, new Vector2(0f, 0.5f), new Vector2(x + 28f, 45f), new Vector2(200f, 40f));
                x += 60f + t.preferredWidth;
            }
            Item(GateIcon(_full, 30f, out _, false), "GATE");
            Item(Arrow(_full, 30f), "YOU");
            var line = UIFactory.CreateImage(_full, "RouteKey", UIIcons.Gold).rectTransform;
            line.sizeDelta = new Vector2(34f, 6f);
            Item(line, "ROUTE");
            var fog = UIFactory.CreateImage(_full, "FogKey", Fogged).rectTransform;
            fog.sizeDelta = new Vector2(28f, 28f);
            fog.gameObject.AddComponent<Outline>().effectColor = new Color(1f, 1f, 1f, 0.3f);
            Item(fog, "NOT EXPLORED");
            _full.gameObject.SetActive(false);
        }

        /// <summary>Gold gate blip: ring + core, and a pointer that shows when it sits on the rim.</summary>
        private RectTransform GateIcon(Transform parent, float size, out RectTransform pointer, bool tinted = true)
        {
            var rt = UIFactory.Rect("Gate", parent);
            UIFactory.Place(rt, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(size, size));
            var p = UIFactory.CreateImage(rt, "Pointer", UIIcons.Gold);
            UIFactory.Place(p.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, size * 0.55f), Vector2.one * size * 0.36f);
            p.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            p.gameObject.SetActive(false);
            pointer = p.rectTransform;
            var ringImg = UIFactory.CreateImage(rt, "Ring", UIIcons.Gold);
            ringImg.sprite = UIFactory.Circle();
            UIFactory.Stretch(ringImg.rectTransform);
            var hole = UIFactory.CreateImage(rt, "Hole", new Color(0.02f, 0.05f, 0.1f, 1f));
            hole.sprite = UIFactory.Circle();
            UIFactory.Stretch(hole.rectTransform, size * 0.18f);
            var core = UIFactory.CreateImage(rt, "Core", UIIcons.Gold);
            core.sprite = UIFactory.Circle();
            UIFactory.Stretch(core.rectTransform, size * 0.36f);
            if (tinted) _goalTint.AddRange(new[] { p, ringImg, core });
            return rt;
        }

        private static RectTransform Arrow(Transform parent, float size)
        {
            var rt = UIFactory.Rect("PlayerArrow", parent);
            UIFactory.Place(rt, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(size, size));
            var shaft = UIFactory.CreateImage(rt, "Shaft", Color.white);
            UIFactory.Place(shaft.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -size * 0.14f), new Vector2(size * 0.24f, size * 0.5f));
            var head = UIFactory.CreateImage(rt, "Head", Color.white);
            UIFactory.Place(head.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, size * 0.1f), Vector2.one * size * 0.5f);
            head.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 45f);
            foreach (var g in new Graphic[] { shaft, head })
                g.gameObject.AddComponent<Outline>().effectColor = UIFactory.SystemBlue;
            return rt;
        }

        // ---------------- what the director calls ----------------

        /// <summary>
        /// Paints the map of a hall (with its cavern plan, or null for a boss realm). <paramref name="fog"/>: null = no fog
        /// of war, "" = all unexplored, else a FogGrid.Save() string. Returns the fog grid (null without fog).
        /// </summary>
        public FogGrid Bind(Transform space, HallLayout layout, CavernPlan plan, string fog)
        {
            Close();
            _space = space;
            _min = new Vector2(layout.BoundsMin.x, layout.BoundsMin.z) - Vector2.one * Margin;
            _max = new Vector2(layout.BoundsMax.x, layout.BoundsMax.z) + Vector2.one * Margin;
            if (_terrain) Destroy(_terrain);
            _terrain = Paint(layout, plan, _min, _max);
            _terrainMini.texture = _terrainFull.texture = _terrain;
            _path.Clear();
            if (plan != null)
                foreach (var p in plan.Path) _path.Add(new Vector2(p.x, p.z));
            _routeValid = false;
            _revealedAt = _lastPos = new Vector2(1e6f, 1e6f);
            _fitFor = Vector2.zero;

            _fog = fog == null ? null : new FogGrid(_min, _max);
            _fog?.Load(fog);
            if (_fogTex) Destroy(_fogTex);
            _fogTex = null;
            _fogFull.gameObject.SetActive(_fog != null);
            if (_fog != null)
            {
                _fogTex = new Texture2D(_fog.W, _fog.H, TextureFormat.RGBA32, false) { name = "MapFog", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
                _fogFull.texture = _fogTex;
                var size = _max - _min;
                _fogFull.uvRect = new Rect(0f, 0f, size.x / (_fog.W * FogGrid.Cell), size.y / (_fog.H * FogGrid.Cell));
                _fogDirty = true;
            }
            return _fog;
        }

        /// <summary>Where the gold blip and the route go (null = nowhere), its label and colour.</summary>
        public void SetGoal(Transform goal, string label, Color color)
        {
            if (_goal != goal) _routeValid = false;
            _goal = goal;
            if (_goalLabel != label) _shownMetres = -1;
            _goalLabel = label;
            if (_goalColor == color) return;
            _goalColor = color;
            foreach (var i in _goalTint) i.color = color;
        }

        public void SetShown(bool on)
        {
            _shown = on;
            _group.alpha = on ? 1f : 0f;
            _group.blocksRaycasts = on;
            if (!on) Close();
        }

        public void OnPointerClick(PointerEventData e) => Open();

        public void Toggle()
        {
            if (IsOpen) Close();
            else Open();
        }

        public void Open()
        {
            if (!_shown || IsOpen || !_space) return;
            _full.SetAsLastSibling();
            _full.gameObject.SetActive(true);
            _zoom = 1f;
            _pan = Vector2.zero;
            _fitFor = Vector2.zero;
            _routeFull.Width = 5f;
            _routeFull.SetVerticesDirty();
            _paused = !InFight; // like GTA: the map stops the world, unless something is attacking you
            if (_paused) PauseService.Pause("map");
        }

        public void Close()
        {
            if (!IsOpen) return;
            _full.gameObject.SetActive(false);
            if (_paused) PauseService.Resume("map");
            _paused = false;
        }

        private void OnDisable() => Close();

        public void PanBy(Vector2 screenDelta)
        {
            var c = GetComponentInParent<Canvas>().rootCanvas;
            _pan += screenDelta / (c ? c.scaleFactor : 1f);
            ClampPan();
        }

        public void ZoomBy(float factor)
        {
            float old = _zoom;
            _zoom = Mathf.Clamp(_zoom * factor, 1f, 5f);
            _pan *= _zoom / old;
            ClampPan();
            _routeFull.Width = 5f / _zoom;
            _routeFull.SetVerticesDirty();
        }

        private void ClampPan()
        {
            var lim = _fContent.sizeDelta * _zoom * 0.5f;
            _pan = new Vector2(Mathf.Clamp(_pan.x, -lim.x, lim.x), Mathf.Clamp(_pan.y, -lim.y, lim.y));
        }

        // ---------------- every frame ----------------

        private void Update()
        {
            if (!_shown || !_space || !Viewer) return;
            var cam = Viewer.transform;
            var p3 = _space.InverseTransformPoint(cam.position);
            var me = new Vector2(p3.x, p3.z);
            var f = _space.InverseTransformDirection(cam.forward);
            if (f.x * f.x + f.z * f.z < 1e-4f) f = _space.InverseTransformDirection(cam.up);
            float yaw = MapMath.YawOf(new Vector2(f.x, f.z));

            float dt = Time.deltaTime;
            if (dt > 0f)
            {
                float speed = (me - _lastPos).magnitude / dt; // a teleport reads as absurdly fast: ignored
                if (speed < 50f) _view = Mathf.Lerp(_view, Mathf.Lerp(MapMath.RadarMetres, MapMath.RadarMetresFast, Mathf.InverseLerp(4f, 8f, speed)), 1f - Mathf.Exp(-2f * dt));
            }
            _lastPos = me;

            if (_fog != null && (me - _revealedAt).sqrMagnitude > MapMath.RouteStep * MapMath.RouteStep)
            {
                _revealedAt = me;
                _fogDirty |= _fog.Reveal(me);
            }

            bool hasGoal = _goal;
            var goal = Vector2.zero;
            if (hasGoal)
            {
                var g = _space.InverseTransformPoint(_goal.position);
                goal = new Vector2(g.x, g.z);
                const float step2 = MapMath.RouteStep * MapMath.RouteStep;
                if (!_routeValid || (me - _routeFrom).sqrMagnitude > step2 || (goal - _routeGoal).sqrMagnitude > step2) RebuildRoute(me, goal);
            }
            else if (_routeUv.Count > 0)
            {
                _routeValid = false;
                _routeUv.Clear();
                _routeMini.SetVerticesDirty();
                _routeFull.SetVerticesDirty();
            }

            // minimap: heading-up, the terrain image turns round the player
            float r = _mask.rect.width * 0.5f, k = r / _view;
            var contentSize = (_max - _min) * (r / MapMath.RadarMetres);
            if (_content.sizeDelta != contentSize) _content.sizeDelta = contentSize;
            _content.localScale = Vector3.one * (MapMath.RadarMetres / _view);
            _content.pivot = MapMath.ToUv(me, _min, _max);
            _content.anchoredPosition = Vector2.zero;
            _content.localRotation = Quaternion.Euler(0f, 0f, yaw);
            _north.anchoredPosition = MapMath.HeadingUp(Vector2.up, yaw) * (r - 16f);

            if (_goalMini.gameObject.activeSelf != hasGoal) _goalMini.gameObject.SetActive(hasGoal);
            int metres = hasGoal ? Mathf.RoundToInt((goal - me).magnitude) : -2;
            if (hasGoal)
            {
                var v = MapMath.ClampToRim(MapMath.HeadingUp(goal - me, yaw) * k, r - 18f, out bool onRim);
                _goalMini.anchoredPosition = v;
                _goalMini.localRotation = Quaternion.Euler(0f, 0f, -MapMath.YawOf(v));
                if (_goalPointer.gameObject.activeSelf != onRim) _goalPointer.gameObject.SetActive(onRim);
            }
            if (metres != _shownMetres)
            {
                _shownMetres = metres;
                _distance.text = hasGoal ? $"{_goalLabel}  {metres} m" : "";
            }

            int n = 0;
            foreach (var e in Enemies)
            {
                var l = _space.InverseTransformPoint(e);
                var v = MapMath.HeadingUp(new Vector2(l.x, l.z) - me, yaw) * k;
                if (v.sqrMagnitude > (r - 8f) * (r - 8f)) continue;
                Dot(n++).anchoredPosition = v;
            }
            for (int i = n; i < _dots.Count; i++)
                if (_dots[i].gameObject.activeSelf) _dots[i].gameObject.SetActive(false);

            if (IsOpen) UpdateFull(me, yaw, hasGoal, goal);
        }

        private void RebuildRoute(Vector2 me, Vector2 goal)
        {
            _routeValid = true;
            _routeFrom = me;
            _routeGoal = goal;
            MapMath.Route(me, _path, goal, _route);
            _routeUv.Clear();
            foreach (var p in _route) _routeUv.Add(MapMath.ToUv(p, _min, _max));
            _routeMini.SetVerticesDirty();
            _routeFull.SetVerticesDirty();
        }

        private RectTransform Dot(int i)
        {
            if (i == _dots.Count)
            {
                var d = UIFactory.CreateImage(_mask, "Enemy", EnemyRed);
                d.sprite = UIFactory.Circle();
                UIFactory.Place(d.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(16f, 16f));
                _dots.Add(d);
            }
            if (!_dots[i].gameObject.activeSelf) _dots[i].gameObject.SetActive(true);
            return _dots[i].rectTransform;
        }

        /// <summary>Full map: north-up, fitted to the frame, then the player's pan and zoom.</summary>
        private void UpdateFull(Vector2 me, float yaw, bool hasGoal, Vector2 goal)
        {
            var frame = _frame.rect.size;
            if ((frame - _fitFor).sqrMagnitude > 1f)
            {
                _fitFor = frame;
                var world = _max - _min;
                _fContent.sizeDelta = world * Mathf.Min(frame.x / world.x, frame.y / world.y);
                ClampPan();
            }
            var size = _fContent.sizeDelta;
            _fContent.localScale = Vector3.one * _zoom;
            _fContent.anchoredPosition = _pan;
            var counter = Vector3.one / _zoom; // icons keep their size when zoomed
            _fPlayer.anchoredPosition = Vector2.Scale(MapMath.ToUv(me, _min, _max), size);
            _fPlayer.localRotation = Quaternion.Euler(0f, 0f, -yaw);
            _fPlayer.localScale = counter;
            if (_fGoal.gameObject.activeSelf != hasGoal) _fGoal.gameObject.SetActive(hasGoal);
            _fGoal.anchoredPosition = Vector2.Scale(MapMath.ToUv(goal, _min, _max), size);
            _fGoal.localScale = counter;

            if (!_fogDirty || _fog == null) return;
            _fogDirty = false;
            var px = new Color32[_fog.W * _fog.H];
            for (int y = 0; y < _fog.H; y++)
            for (int x = 0; x < _fog.W; x++)
                px[y * _fog.W + x] = _fog.Seen(x, y) ? Clear : Fogged;
            _fogTex.SetPixels32(px);
            _fogTex.Apply(false);
        }

        // ---------------- the terrain picture (once per hall) ----------------

        private static Texture2D Paint(HallLayout l, CavernPlan plan, Vector2 min, Vector2 max)
        {
            int w = Mathf.CeilToInt((max.x - min.x) * Ppm), h = Mathf.CeilToInt((max.y - min.y) * Ppm);
            var kind = new byte[w * h]; // 0 nothing, 1 floor, 2 corridor, 3 rock, 4 crystal

            void Box(Vector2 a, Vector2 b, byte k)
            {
                int x0 = Mathf.Max(0, Mathf.FloorToInt((a.x - min.x) * Ppm)), x1 = Mathf.Min(w, Mathf.CeilToInt((b.x - min.x) * Ppm));
                int y0 = Mathf.Max(0, Mathf.FloorToInt((a.y - min.y) * Ppm)), y1 = Mathf.Min(h, Mathf.CeilToInt((b.y - min.y) * Ppm));
                for (int y = y0; y < y1; y++)
                for (int x = x0; x < x1; x++)
                    kind[y * w + x] = k;
            }

            void Disc(Vector3 c, float radius, byte k)
            {
                float cx = (c.x - min.x) * Ppm, cy = (c.z - min.y) * Ppm, rp = radius * Ppm;
                int x0 = Mathf.Max(0, (int)(cx - rp)), x1 = Mathf.Min(w - 1, (int)(cx + rp) + 1);
                int y0 = Mathf.Max(0, (int)(cy - rp)), y1 = Mathf.Min(h - 1, (int)(cy + rp) + 1);
                for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                {
                    float dx = x + 0.5f - cx, dy = y + 0.5f - cy;
                    if (dx * dx + dy * dy <= rp * rp) kind[y * w + x] = k;
                }
            }

            void Line(Vector3 a, Vector3 b, float halfWidth)
            {
                float len = CavernPlan.Flat(b - a);
                for (float d = 0f; d <= len; d += 1f) Disc(Vector3.Lerp(a, b, len > 0f ? d / len : 0f), halfWidth, 2);
                Disc(b, halfWidth, 2);
            }

            var roomMin = plan != null ? l.HallMin : l.BoundsMin;
            var roomMax = plan != null ? l.HallMax : l.BoundsMax;
            Box(new Vector2(roomMin.x, roomMin.z), new Vector2(roomMax.x, roomMax.z), 1);
            if (plan != null)
            {
                Box(new Vector2(plan.Min.x, plan.Min.z), new Vector2(plan.Max.x, plan.Max.z), 1);
                float dz = plan.Door.z, half = CavernPlan.DoorWidth * 0.5f; // the hall's far wall, with its doorway
                Box(new Vector2(-13.5f, dz - 0.5f), new Vector2(-half, dz + 0.5f), 3);
                Box(new Vector2(half, dz - 0.5f), new Vector2(13.5f, dz + 0.5f), 3);
                for (int i = 1; i < plan.Path.Count; i++) Line(plan.Path[i - 1], plan.Path[i], CavernPlan.PathHalfWidth);
                foreach (var (a, b) in plan.Spurs) Line(a, b, CavernPlan.SpurHalfWidth);
                foreach (var lair in plan.Lairs) Disc(lair, CavernPlan.PocketRadius, 2);
                Disc(plan.Gate, 12f, 2);
                foreach (var p in plan.Pieces)
                    if (p.Kind != CavernPlan.Kind.Crystal && p.Solid) Disc(p.Position, p.Radius, 3);
                foreach (var p in plan.Pieces)
                    if (p.Kind == CavernPlan.Kind.Crystal) Disc(p.Position, Mathf.Max(0.5f, p.Radius * 0.6f), 4);
            }

            bool Walkable(int x, int y) => x >= 0 && y >= 0 && x < w && y < h && (kind[y * w + x] == 1 || kind[y * w + x] == 2);
            var px = new Color32[w * h];
            for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                byte k = kind[y * w + x];
                var c = k == 1 ? Floor : k == 2 ? Corridor : k == 3 ? Rock : k == 4 ? Glint : Void;
                if ((k == 0 || k == 3) && (Walkable(x - 1, y) || Walkable(x + 1, y) || Walkable(x, y - 1) || Walkable(x, y + 1))) c = Edge;
                px[y * w + x] = c;
            }
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false) { name = "DungeonMap", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            tex.SetPixels32(px);
            tex.Apply(false, true); // never written again: drop the CPU copy
            return tex;
        }

        private void OnDestroy()
        {
            if (_terrain) Destroy(_terrain);
            if (_fogTex) Destroy(_fogTex);
        }
    }

    /// <summary>The route: a gold polyline over its rect, points as 0..1 of the rect (rebuilt only when the route changes).</summary>
    public class MapLine : MaskableGraphic
    {
        public List<Vector2> Uv;
        public float Width = 6f;

        public static MapLine Build(Transform parent, List<Vector2> uv, float width)
        {
            var rt = UIFactory.Rect("Route", parent);
            UIFactory.Stretch(rt);
            rt.pivot = Vector2.zero;
            rt.gameObject.AddComponent<CanvasRenderer>(); // Graphic does not add it to a subclass by itself
            var line = rt.gameObject.AddComponent<MapLine>();
            line.Uv = uv;
            line.Width = width;
            line.color = UIIcons.Gold;
            line.raycastTarget = false;
            return line;
        }

        protected override void OnPopulateMesh(VertexHelper vh)
        {
            vh.Clear();
            if (Uv == null || Uv.Count < 2) return;
            var r = rectTransform.rect;
            float half = Width * 0.5f;
            Color32 c = color;
            for (int i = 0; i < Uv.Count; i++)
            {
                var b = r.min + Vector2.Scale(Uv[i], r.size);
                Quad(vh, b - new Vector2(half, half), b + new Vector2(-half, half), b + new Vector2(half, half), b + new Vector2(half, -half), c); // joint
                if (i == 0) continue;
                var a = r.min + Vector2.Scale(Uv[i - 1], r.size);
                var d = b - a;
                if (d.sqrMagnitude < 1e-4f) continue;
                var n = new Vector2(-d.y, d.x).normalized * half;
                Quad(vh, a - n, a + n, b + n, b - n, c);
            }
        }

        private static void Quad(VertexHelper vh, Vector2 p0, Vector2 p1, Vector2 p2, Vector2 p3, Color32 c)
        {
            int v = vh.currentVertCount;
            vh.AddVert(p0, c, Vector4.zero);
            vh.AddVert(p1, c, Vector4.zero);
            vh.AddVert(p2, c, Vector4.zero);
            vh.AddVert(p3, c, Vector4.zero);
            vh.AddTriangle(v, v + 1, v + 2);
            vh.AddTriangle(v + 2, v + 3, v);
        }
    }

    /// <summary>Full map input: drag to pan, two fingers to pinch-zoom, mouse wheel to zoom.</summary>
    public class MapPan : MonoBehaviour, IPointerDownHandler, IPointerUpHandler, IDragHandler, IScrollHandler
    {
        public MapView Map;
        private readonly Dictionary<int, Vector2> _fingers = new Dictionary<int, Vector2>();

        public void OnPointerDown(PointerEventData e) => _fingers[e.pointerId] = e.position;
        public void OnPointerUp(PointerEventData e) => _fingers.Remove(e.pointerId);
        private void OnDisable() => _fingers.Clear();

        public void OnDrag(PointerEventData e)
        {
            if (_fingers.Count >= 2)
                foreach (var kv in _fingers)
                {
                    if (kv.Key == e.pointerId) continue;
                    float before = (kv.Value - (e.position - e.delta)).magnitude, after = (kv.Value - e.position).magnitude;
                    if (before > 10f) Map.ZoomBy(after / before);
                    break;
                }
            else Map.PanBy(e.delta);
            _fingers[e.pointerId] = e.position;
        }

        public void OnScroll(PointerEventData e)
        {
            if (e.scrollDelta.y != 0f) Map.ZoomBy(e.scrollDelta.y > 0f ? 1.15f : 1f / 1.15f);
        }
    }
}
