using System.Collections;
using System.Collections.Generic;
using System.Text;
using MonarkX.AR;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using MonarkX.UI;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.XR.ARFoundation;

namespace MonarkX.Gameplay
{
    /// <summary>Everything the director needs, wired by GameBootstrap.</summary>
    public class GameServices
    {
        public GameContent Content;
        public Camera Camera;
        public bool ArMode;
        public bool KeepPostProcessing;
        public ARPlacement Placement;
        public SaveService Save;
        public PlayerProgression Progression;
        public Inventory Inventory;
        public AudioHub Audio;
        public SessionSafety Safety;
        public PlayerCombat Player;
        public PlayerLocomotion Locomotion;
        public HudView Hud;
        public SystemWindow System;
        public IntroSequence Intro;
        public ScreenFx Fx;
        public PromptPanel Prompt;
        public PromptPanel InventoryPrompt;
        public BagPanel Bag;
        public StatAllocationPanel Stats;
        public ArenaBoundary Boundary;
        public TutorialCard Tutorial;
        public ARCameraBackground CameraBackground; // null without AR
        public GameObject FallbackGround;          // null with AR
    }

    /// <summary>
    /// Owns the GameStateMachine and runs the loop:
    /// Safety → floor scan → Intro (one wake-up, eyes open inside the sealed dungeon hall) → first run: Tutorial →
    /// Explore (train: roaming monsters drop weapons for the bag, lairs refill; the Gate at the far end is optional until
    /// the player feels ready) → walk into the
    /// Gate → whiteout → the boss realm (a second, recoloured hall; the boss in its territory at the far end) →
    /// Combat → rewards / LevelUp → Results → exit portal → back in the hall in front of a new Gate, monsters one tier harder.
    /// </summary>
    public partial class GameDirector : MonoBehaviour
    {
        private const float PortalHeight = 2.6f;
        private const float ReturnDistance = 2.2f;   // stand this far in front of the Gate when coming back
        private const float AssumedEyeHeight = 1.45f; // floor estimate when no floor plane is found
        private const float HallFarClip = 45f;

        private const string SafetyText =
            "• Clear about <b>2 × 2 m</b> around you. You travel the dungeon with the <b>on-screen stick</b>, not by walking.\n" +
            "• Small real steps dodge attacks. Never run.\n" +
            "• Keep away from stairs, windows, glass and roads.\n" +
            "• Take a break every 10 minutes, or right away if you feel dizzy. Children: adult supervision.";

        private GameServices _s;
        private float _floorY;
        private bool _introSeen, _tutorialDone;
        private int _highestRankCleared = -1;
        private int _portalsCleared;
        private readonly HashSet<string> _codex = new HashSet<string>();
        private readonly System.Random _rng = new System.Random();

        private DungeonHall _hall;
        private Portal _portal;
        private GateRankDefinition _portalGate;
        private MonsterController[] _lairMonsters = new MonsterController[0];
        private float[] _lairEmptySince = new float[0]; // Time.time a lair went empty, -1 while its monster lives
        private int[] _lairKills = new int[0];             // each kill makes that lair's next monster one tier stronger
        private string _equipped;                         // weapon key in the hand (MergeRules), null = fists
        private bool _bookRequested;
        private readonly Queue<(MonsterDefinition def, int xp)> _pendingKills = new Queue<(MonsterDefinition, int)>();
        private DungeonHall _realm;
        private Portal _exit;
        private BossController _boss;
        private bool _playerDied;
        private bool _resetRequested;
        private bool _statusOpen;
        private float _fightStart;
        private bool _tutBlock, _tutStagger, _tutAggro, _tutDodge;
        private int _tooFarHints;

        public GameStateMachine Fsm { get; } = new GameStateMachine();

        /// <summary>Short fight hints until the first kill.</summary>
        private bool FirstFights => _s.Progression.TotalKills == 0;

        public void Init(GameServices services)
        {
            _s = services;
            Fsm.Changed += (from, to) =>
            {
                Debug.Log($"[MonarkX] State {from} → {to}");
                EventBus.Publish(new StateChangedEvent { From = from, To = to });
            };
            _s.Hud.StatusPressed += () => { if (!_statusOpen && (Fsm.Current == GameState.Combat || Fsm.Current == GameState.Explore)) StartCoroutine(OpenStatus()); };
            _s.Hud.PotionPressed += () => _s.Player.TryUsePotion();
            _s.Hud.BagPressed += () => { if (!_statusOpen) StartCoroutine(OpenBag()); };
            _s.Bag.EquipPressed += key => { Equip(key); ShowBag(); };
            _s.Bag.MergePressed += MergeWeapon;
            _s.Bag.BookPressed += () => { _bookRequested = true; _s.Bag.Close(); };
            _s.Inventory.Changed += (_, __) => RefreshHud();

            var data = _s.Save.Load();
            if (data != null)
            {
                data.ApplyTo(_s.Progression, _s.Inventory);
                _introSeen = data.introSeen;
                _tutorialDone = data.tutorialDone; // older saves see the tutorial once too; it has a skip button
                _highestRankCleared = data.highestRankCleared;
                _portalsCleared = Mathf.Max(0, data.portalsCleared);
                if (data.codex != null) _codex.UnionWith(data.codex);
                _s.Player.RecalculateStats(true);
                Equip(data.equippedWeapon);
            }
            // only now may the game save: a quit, pause or exception before this point would have written Level 1 over it
            _saveLoaded = !_s.Save.LastLoadFailed;
            if (!_saveLoaded) Debug.LogError("[MonarkX] The save file could not be read; this session will not overwrite it.");
        }

        private void OnEnable()
        {
            EventBus.Subscribe<BossTelegraphEvent>(OnTelegraph);
            EventBus.Subscribe<BossStaggeredEvent>(OnStaggered);
            EventBus.Subscribe<BossPhaseEvent>(OnPhase);
            EventBus.Subscribe<PunchMissedEvent>(OnPunchMissed);
            EventBus.Subscribe<PlayerDiedEvent>(OnPlayerDied);
            EventBus.Subscribe<ProgressionChangedEvent>(OnProgressionChanged);
            EventBus.Subscribe<MonsterKilledEvent>(OnMonsterKilled);
            EventBus.Subscribe<MonsterAggroEvent>(OnMonsterAggro);
        }

        private void OnDisable()
        {
            EventBus.Unsubscribe<BossTelegraphEvent>(OnTelegraph);
            EventBus.Unsubscribe<BossStaggeredEvent>(OnStaggered);
            EventBus.Unsubscribe<BossPhaseEvent>(OnPhase);
            EventBus.Unsubscribe<PunchMissedEvent>(OnPunchMissed);
            EventBus.Unsubscribe<PlayerDiedEvent>(OnPlayerDied);
            EventBus.Unsubscribe<ProgressionChangedEvent>(OnProgressionChanged);
            EventBus.Unsubscribe<MonsterKilledEvent>(OnMonsterKilled);
            EventBus.Unsubscribe<MonsterAggroEvent>(OnMonsterAggro);
        }

        private void OnApplicationPause(bool paused)
        {
            if (paused) SaveNow();
        }

        private void OnApplicationQuit() => SaveNow();

        private void To(GameState state)
        {
            if (Fsm.Current == state) return;
            if (!Fsm.TryTransition(state))
                Debug.LogWarning($"[MonarkX] Invalid transition {Fsm.Current} → {state}");
        }

        public IEnumerator Run()
        {
            _s.Hud.SetVisible(false);

            // ---------- SAFETY (short, over the camera view) ----------
            To(GameState.Safety);
            yield return _s.Prompt.Show("BEFORE YOU PLAY", SafetyText, "MY AREA IS CLEAR");
            _s.Safety.StartSession();

            // ---------- FLOOR (quiet hint; the hall is placed on it) ----------
            To(GameState.PlaneScan);
            yield return FindFloor();

            // ---------- THE ONE WAKE-UP: eyes open inside the sealed dungeon hall ----------
            To(GameState.Intro);
            bool returning = _introSeen;
            _introSeen = true;
            yield return _s.Intro.Play(_s.KeepPostProcessing, BuildHall);
            SaveNow();

            _s.Audio.Play(Sfx.SystemChime);
            if (!returning)
            {
                yield return _s.System.ShowAndWait("…You are awake.");
                yield return _s.System.ShowAndWait("Player detected. You have been chosen.");
            }
            else
                yield return _s.System.ShowAndWait($"Welcome back, {_s.Progression.Title}.", null, 2f);

            bool trained = !_tutorialDone;
            if (trained)
            {
                yield return RunTutorial();
                _tutorialDone = true;
                SaveNow();
            }
            SpawnMonsters(); // after the tutorial, so nothing interrupts it
            // no portal hint at all (webson): the player finds it by exploring, and trains first

            while (true)
            {
                yield return Explore();
                if (_resetRequested) { ResetGame(); yield break; }

                var gate = _portalGate;
                _s.System.ClearQueue();
                _s.Audio.Play(Sfx.Rush);
                yield return _s.Fx.Whiteout(() => BuildRealm(gate));

                bool won = false;
                yield return Fight(gate, v => won = v);
                if (_resetRequested) { ResetGame(); yield break; }
                yield return ReturnToHall(won);
            }
        }

        private void ResetGame()
        {
            _s.Save.Delete();
            PauseService.Reset();
            var scene = SceneManager.GetActiveScene();
            if (scene.buildIndex >= 0) SceneManager.LoadScene(scene.buildIndex);
            else SceneManager.LoadScene(scene.name);
        }

        private IEnumerator FindFloor()
        {
            _s.Placement.SetPlaneDetection(true);
            _s.Placement.SetPlanesVisible(false);
            _s.Fx.Hint("Point your phone at the floor and move it slowly.");
            float stable = 0f;
            float giveUpAt = Time.unscaledTime + 15f;
            while (true)
            {
                if (_s.Placement.TryGetFloorHeight(out var y))
                {
                    _floorY = y;
                    stable += Time.unscaledDeltaTime;
                    if (stable >= 0.75f) break;
                }
                else stable = 0f;
                if (Time.unscaledTime > giveUpAt)
                {
                    _floorY = _s.Camera.transform.position.y - AssumedEyeHeight; // shortcut: assumes the phone at eye height; fine for a closed virtual hall
                    break;
                }
                yield return null;
            }
            _s.Fx.Hint("");
        }

        // ---------------- the hall ----------------

        /// <summary>Runs while the screen is black during the wake-up: hall, Gate and monsters around the player.</summary>
        private void BuildHall()
        {
            var camT = _s.Camera.transform;
            var fwd = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
            if (fwd.sqrMagnitude < 0.001f) fwd = Vector3.ProjectOnPlane(camT.up, Vector3.up);
            // Not an ARAnchor: the stick moves the XR Origin, and anchors would travel with it.
            _hall = DungeonHall.Create(new Vector3(camT.position.x, _floorY, camT.position.z), fwd, _s.Content.art, _s.Content.materials);
            var startOffset = _hall.transform.TransformVector(_hall.Layout.PlayerStart);
            _hall.transform.position -= new Vector3(startOffset.x, 0f, startOffset.z);

            _s.Placement.SetPlanesVisible(false);
            _s.Placement.SetPlaneDetection(false);
            SetRealRoomVisible(false);
            _s.Locomotion.SetHall(_hall);
            OpenHallPortal(true);
        }

        private void OpenHallPortal(bool instant)
        {
            if (_portal) Destroy(_portal.gameObject);
            _portalGate = _s.Content.GateAfter(_portalsCleared);
            var layout = _hall.Layout;
            // far end, on the floor in front of the throne dais: the player passes every lair on the way
            var pos = _hall.ToWorld(layout.FarEnd);
            var toStart = _hall.ToWorld(layout.PlayerStart) - pos;
            toStart.y = 0f;
            if (toStart.sqrMagnitude < 0.01f) toStart = -_hall.transform.forward;
            _portal = Portal.Create(new Pose(pos, Quaternion.LookRotation(toStart.normalized, Vector3.up)),
                _portalGate.portalColor, _s.Content.materials, PortalHeight);
            _portal.transform.SetParent(_hall.transform, true);
            _portal.SetLabel($"{_portalGate.displayName}\n<size=40>{_s.Content.BossFor(_portalGate).displayName}</size>", _portalGate.portalColor);
            if (instant) _portal.OpenInstant();
            else StartCoroutine(_portal.Open(_s.Audio));
        }

        private void SpawnMonsters()
        {
            foreach (var m in _lairMonsters)
                if (m) Destroy(m.gameObject);
            int n = _hall.Layout.Lairs.Count;
            _lairMonsters = new MonsterController[n];
            _lairEmptySince = new float[n];
            if (_lairKills.Length != n) _lairKills = new int[n];
            for (int i = 0; i < n; i++) SpawnAt(i);
        }

        /// <summary>Lair i's monster (one per lair, definitions cycled), at the current tier.</summary>
        private void SpawnAt(int i, bool randomSpot = false)
        {
            _lairEmptySince[i] = -1f;
            var defs = _s.Content.Monsters;
            var def = defs != null && defs.Length > 0 ? defs[i % defs.Length] : null;
            if (!def) return;
            var home = randomSpot ? RandomSpawnSpot(_hall.Layout.Lairs[i]) : _hall.Layout.Lairs[i];
            // tier grows with portals cleared AND with how often this lair's monster was killed: XP and drops grow with it
            _lairMonsters[i] = MonsterController.Spawn(def, _portalsCleared + _lairKills[i], _hall, _hall.ToWorld(home), i + 1,
                _s.Content.art, _s.Content.materials, _s.Player, _s.Camera, _s.Audio);
        }

        /// <summary>The hall can be farmed: an empty lair fills again ~45 s later, once the player is far from it.</summary>
        private void TickRespawns()
        {
            var player = PlayerTarget.Position(_s.Camera);
            for (int i = 0; i < _lairMonsters.Length; i++)
            {
                var m = _lairMonsters[i];
                if (m && m.IsAlive) continue;
                if (_lairEmptySince[i] < 0f)
                {
                    _lairEmptySince[i] = Time.time;
                    _lairKills[i]++;
                    continue;
                }
                if (MonsterRules.ShouldRespawn(Time.time - _lairEmptySince[i], float.MaxValue)) SpawnAt(i, true); // the spot is chosen far from the player
            }
        }

        /// <summary>Every empty lair fills at once (after falling to a boss: the hall has monsters to train on again).</summary>
        private void RefillEmptyLairs()
        {
            for (int i = 0; i < _lairMonsters.Length; i++)
                if (!_lairMonsters[i] || !_lairMonsters[i].IsAlive)
                {
                    if (_lairEmptySince[i] >= 0f || _lairMonsters[i]) _lairKills[i] += _lairEmptySince[i] >= 0f ? 0 : 1;
                    if (_lairMonsters[i]) Destroy(_lairMonsters[i].gameObject);
                    SpawnAt(i, true);
                }
        }

        /// <summary>
        /// A random floor spot (hall space) for a respawn: inside the hall, reachable from the lair, and well away from the
        /// player, the start and the portal so nothing pops in beside you or jumps you as you come out of a boss fight.
        /// </summary>
        private Vector3 RandomSpawnSpot(Vector3 lair)
        {
            var l = _hall.Layout;
            var player = _hall.transform.InverseTransformPoint(PlayerTarget.Position(_s.Camera));
            for (int tries = 0; tries < 24; tries++)
            {
                var p = new Vector3(Mathf.Lerp(l.BoundsMin.x + 2f, l.BoundsMax.x - 2f, (float)_rng.NextDouble()), 0f,
                                    Mathf.Lerp(l.BoundsMin.z + 2f, l.BoundsMax.z - 2f, (float)_rng.NextDouble()));
                if (Flat(p - player).magnitude < MonsterRules.RespawnMinDistance) continue;
                if (Flat(p - l.FarEnd).magnitude < 8f || Flat(p - l.PlayerStart).magnitude < 6f) continue;
                var reached = _hall.transform.InverseTransformPoint(_hall.Slide(_hall.ToWorld(lair), _hall.ToWorld(p), 0.8f));
                if (Flat(reached - p).magnitude > 0.3f) continue; // behind a pillar or wall
                return p;
            }
            return lair;
        }

        private void SetRealRoomVisible(bool visible)
        {
            if (_s.CameraBackground) _s.CameraBackground.enabled = visible;
            if (_s.FallbackGround) _s.FallbackGround.SetActive(visible);
            if (visible) return;
            _s.Camera.clearFlags = CameraClearFlags.SolidColor;
            _s.Camera.backgroundColor = Color.black;
            _s.Camera.farClipPlane = HallFarClip;
        }

        /// <summary>Walking the hall until the player crosses the Gate. Handles monster rewards and falling in the hall.</summary>
        private IEnumerator Explore()
        {
            SetExploring(true);
            while (true)
            {
                if (_playerDied)
                {
                    yield return FallInHall();
                    if (_resetRequested) yield break;
                    SetExploring(true);
                    continue;
                }
                if (_pendingKills.Count > 0 && !_statusOpen)
                {
                    var k = _pendingKills.Dequeue();
                    yield return MonsterReward(k.def, k.xp);
                    SetExploring(true);
                    continue;
                }
                UpdateCompass();
                TickRespawns();
                if (_portal && _portal.CheckCrossing(PlayerTarget.Position(_s.Camera))) break;
                yield return null;
            }
            SetExploring(false);
        }

        private void SetExploring(bool on)
        {
            if (on)
            {
                To(GameState.Explore);
                _s.Hud.SetVisible(true);
                _s.Hud.SetCombatHints(true);
                RefreshHud();
                TrainQuest();
            }
            _s.Locomotion.StickEnabled = on;
            _s.Hud.Stick.SetVisible(on);
            _s.Player.SetCombatEnabled(on);
            if (!on) _s.Hud.SetCompass(false);
        }

        private bool _portalFound; // no arrow to the portal until the player has found it by exploring (webson: don't steer them there)

        private void UpdateCompass()
        {
            if (_portal && !_portalFound)
                _portalFound = Flat(_portal.transform.position - PlayerTarget.Position(_s.Camera)).magnitude < 10f;
            PointCompass(_portal && _portalFound ? _portal.transform : null, "PORTAL");
        }

        private void PointCompass(Transform target, string label)
        {
            if (!target)
            {
                _s.Hud.SetCompass(false);
                return;
            }
            var camT = _s.Camera.transform;
            var to = target.position - camT.position;
            to.y = 0f;
            var fwd = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
            if (fwd.sqrMagnitude < 0.001f) fwd = Vector3.ProjectOnPlane(camT.up, Vector3.up);
            _s.Hud.SetCompass(true, Vector3.SignedAngle(fwd, to, Vector3.up), to.magnitude, label);
        }

        private IEnumerator FallInHall()
        {
            _playerDied = false;
            SetExploring(false);
            To(GameState.Results);
            yield return new WaitForSeconds(1.2f);
            SaveNow();
            yield return _s.Prompt.Show("YOU HAVE FALLEN",
                "Your HP reached zero. Progress is kept.\n\nWhen a red mark shows on the floor: step aside. Punch while it rests.",
                "GET UP");
            _resetRequested = _s.Prompt.LastResult == 1;
            if (_resetRequested) yield break;
            yield return _s.Fx.Whiteout(() =>
            {
                SpawnMonsters();
                _s.Locomotion.Teleport(_hall.ToWorld(_hall.Layout.PlayerStart));
                _s.Player.RecalculateStats(true);
            });
        }

        // ---------------- loot, kills, codex ----------------

        private void OnMonsterKilled(MonsterKilledEvent e)
        {
            MonsterDefinition def = null;
            foreach (var m in _s.Content.Monsters)
                if (m && m.id == e.MonsterId) def = m;
            if (!def) return;
            DropWeapon(def, e.Position);

            foreach (var (entry, count) in LootTable.Roll(def.loot, _rng.NextDouble))
            {
                var offset = Quaternion.Euler(0f, (float)_rng.NextDouble() * 360f, 0f) * Vector3.forward * (0.3f + 0.4f * (float)_rng.NextDouble());
                var id = entry.itemId;
                var label = count > 1 ? $"{entry.displayName} ×{count}" : entry.displayName;
                LootPickup.Create(_hall ? _hall.transform : null, e.Position + offset, def.crackColor, _s.Content.materials, _s.Camera, () =>
                {
                    _s.Inventory.Add(id, count);
                    _s.Audio.Play(Sfx.SystemChime, 0.6f);
                    _s.System.Enqueue($"Got: <b>{label}</b>", 2f);
                    SaveNow();
                });
            }
            _pendingKills.Enqueue((def, e.Xp));
        }

        private IEnumerator MonsterReward(MonsterDefinition def, int xp)
        {
            var kill = _s.Progression.RegisterKill();
            _s.System.Enqueue($"{def.displayName} defeated! +{xp} XP", 2.5f);
            if (_codex.Add(def.id))
            {
                _s.Audio.Play(Sfx.Unlock);
                _s.System.Enqueue($"New in your book: <b>{def.displayName}</b> (BAG → BOOK)", 3f);
            }
            if (kill.UnlockedPotionsAndSkillPoints) yield return UnlockFlow();
            int levels = _s.Progression.AddXp(xp);
            RefreshHud();
            SaveNow();
            if (levels > 0) yield return LevelUpFlow(true);
        }

        /// <summary>The monster's weapon (dropChance) floats where it fell; picked up it goes in the bag, the first one straight into the hand.</summary>
        private void DropWeapon(MonsterDefinition def, Vector3 where)
        {
            var w = _s.Content.WeaponFor(def.id);
            if (w == null || _rng.NextDouble() >= w.dropChance) return;
            var key = MergeRules.Key(w.id, 0);
            LootPickup.Create(_hall ? _hall.transform : null, where, w.color, _s.Content.materials, _s.Camera, () =>
            {
                bool firstWeapon = MergeRules.Stacks(_s.Inventory).Count == 0;
                _s.Inventory.Add(key);
                _s.Audio.Play(Sfx.Unlock, 0.7f);
                _s.Hud.ShowLoot($"+1 {w.displayName}", w.color);
                if (string.IsNullOrEmpty(_equipped)) Equip(key);
                if (firstWeapon) _s.System.Enqueue("A weapon! It is in your hand now.", 3f);
                if (_s.Inventory.Count(key) == MergeRules.MergeCount) _s.System.Enqueue($"{MergeRules.MergeCount} the same! Open BAG and MERGE.", 3f);
                RefreshHud();
                SaveNow();
            });
        }

        private void TrainQuest() =>
            PublishQuest("TRAIN", "Beat monsters, get weapons");

        private void OnMonsterAggro(MonsterAggroEvent e)
        {
            if (Fsm.Current != GameState.Explore) return;
            if (e.Aggressive)
            {
                PublishQuest("QUEST: Fight or run", $"Beat {e.Name}, or run 10 m away");
                if (_tutAggro || !FirstFights) return;
                _tutAggro = true;
                _s.System.Enqueue("It saw you! Red mark = step aside.", 3f);
            }
            else TrainQuest();
        }

        // ---------------- Gate → boss realm → boss → exit portal → back to the hall ----------------

        /// <summary>
        /// The boss realm: a second instance of the hall model in the Gate's colour, no monsters, no Gate. The player
        /// stands at its start; the boss lives in its territory at the far end. Runs while the screen is white.
        /// </summary>
        private void BuildRealm(GateRankDefinition gate)
        {
            if (_realm) Destroy(_realm.gameObject);
            _hall.gameObject.SetActive(false); // hides the Gate, monsters and loot with it
            _realm = DungeonHall.Create(_hall.transform.position, _hall.transform.forward, _s.Content.art, _s.Content.materials, gate.portalColor);
            _s.Locomotion.SetHall(_realm);
            _s.Locomotion.Teleport(_realm.ToWorld(_realm.Layout.PlayerStart));
            if (_s.ArMode) _s.Boundary.Begin(_s.Locomotion.Rig); // real steps only: keeps the player inside their cleared space
        }

        private IEnumerator ReturnToHall(bool cleared)
        {
            yield return _s.Fx.Whiteout(() =>
            {
                if (_realm) Destroy(_realm.gameObject);
                _realm = null;
                _exit = null;
                _s.Boundary.Clear();
                _hall.gameObject.SetActive(true);
                _s.Locomotion.SetHall(_hall);
                if (cleared)
                {
                    OpenHallPortal(false);
                    SpawnMonsters();
                }
                else RefillEmptyLairs();
                MonsterController.CalmUntil = Time.time + 8f; // nobody jumps you as you step out of the portal
                _s.Locomotion.Teleport(_portal.transform.position + _portal.transform.forward * ReturnDistance);
                _s.Player.RecalculateStats(true);
            });
            if (cleared)
            {
                _s.System.Enqueue($"A new portal opened: <b>{_portalGate.displayName}</b>.", 2.5f);
                _s.System.Enqueue($"The monsters got stronger! [Tier {MonsterRules.TierLabel(_portalsCleared)}]", 3f);
            }
        }

        private IEnumerator Fight(GateRankDefinition gate, System.Action<bool> won)
        {
            To(GameState.Combat);
            _playerDied = false;
            _s.Player.RecalculateStats(true);
            var bossDef = _s.Content.BossFor(gate);

            _s.Hud.SetVisible(true);
            _s.Hud.SetCombatHints(true);
            RefreshHud();
            PublishQuest("QUEST: Beat the boss", $"{bossDef.displayName} waits at the far end");

            var home = _realm.ToWorld(_realm.Layout.FarEnd);
            var toStart = _realm.ToWorld(_realm.Layout.PlayerStart) - home;
            toStart.y = 0f;
            _boss = BossController.Spawn(bossDef, gate, _s.Content.art, _s.Content.materials, _s.Player, _s.Camera, _s.Audio,
                _realm, home, Quaternion.LookRotation(toStart.sqrMagnitude > 0.01f ? toStart.normalized : -_realm.transform.forward, Vector3.up), _portalsCleared / _s.Content.GateCount);
            _s.System.Enqueue($"<b>{gate.displayName}</b> · {bossDef.displayName}\n<color=#ff9a9a>{gate.dangerWarning}</color>", 3.5f);
            _s.Locomotion.StickEnabled = true;
            _s.Hud.Stick.SetVisible(true);
            _s.Player.SetCombatEnabled(true);
            _fightStart = Time.time;

            bool engaged = false;
            while (!_playerDied && !_boss.DeathFinished)
            {
                _boss.Paused = _s.Boundary.PastHardLine; // AR safety only: real steps out of the cleared space
                if (_boss.Engaged != engaged)
                {
                    engaged = _boss.Engaged;
                    if (engaged) PublishQuest("QUEST: Beat the boss", $"Defeat {bossDef.displayName}");
                    else if (_boss.IsAlive)
                    {
                        PublishQuest("QUEST: Beat the boss", $"{bossDef.displayName} went home to heal");
                        _s.System.Enqueue("It went back home. It is healing!", 2.5f);
                    }
                }
                if (engaged) _s.Hud.SetCompass(false);
                else PointCompass(_boss.transform, "BOSS");
                yield return null;
            }
            _s.Hud.SetCompass(false);
            _s.Player.SetCombatEnabled(false);
            _s.Locomotion.StickEnabled = false;
            _s.Hud.Stick.SetVisible(false);
            _s.Hud.SetCombatHints(false);

            if (_playerDied)
            {
                _playerDied = false;
                To(GameState.Results);
                yield return new WaitForSeconds(1.2f);
                Destroy(_boss.gameObject);
                _boss = null;
                SaveNow();
                yield return _s.Prompt.Show("YOU HAVE FALLEN",
                    $"Your HP reached zero. {bossDef.displayName} remains.\n\nProgress is kept. You wake in the hall, in front of its portal.\nRed mark: step aside. Blue mark: hold to block. Punch while it rests.",
                    "RETURN TO THE HALL");
                _resetRequested = _s.Prompt.LastResult == 1;
                won(false);
                yield break;
            }

            // ---------- VICTORY: rewards → level up → stats → results → exit portal ----------
            float seconds = Time.time - _fightStart;
            int xp = _boss.XpReward;
            var deathSpot = _boss.transform.position;
            Destroy(_boss.gameObject);
            _boss = null;

            var kill = _s.Progression.RegisterKill();
            bool unlocked = _s.Progression.UnlockPotionsAndSkillPoints() || kill.UnlockedPotionsAndSkillPoints;
            _s.Audio.Play(Sfx.SystemChime);
            yield return _s.System.ShowAndWait($"[QUEST COMPLETE] {bossDef.displayName} defeated!\n+{xp} XP", null, 2.5f);
            if (unlocked) yield return UnlockFlow();
            int levels = _s.Progression.AddXp(xp);
            if (_highestRankCleared < (int)gate.rank)
            {
                _highestRankCleared = (int)gate.rank;
                _s.Progression.Title = "Gate Survivor";
                _s.System.Enqueue("Title acquired: <b>Gate Survivor</b>.", 2.5f);
            }
            _portalsCleared++;
            RefreshHud();
            SaveNow();
            if (levels > 0) yield return LevelUpFlow(false);

            To(GameState.Results);
            yield return _s.Prompt.Show("GATE CLEARED",
                $"{bossDef.displayName} defeated\nXP gained: {xp}\nTime: {seconds:0}s\n\nLevel {_s.Progression.Level}  ·  {_s.Progression.Title}\n\n" +
                $"Walk into the exit portal to go back. A new portal opens in the hall, and its monsters get stronger (Tier {MonsterRules.TierLabel(_portalsCleared)}).",
                "CONTINUE");
            _resetRequested = _s.Prompt.LastResult == 1;
            if (_resetRequested)
            {
                won(true);
                yield break;
            }
            yield return WalkToExit(deathSpot, gate.portalColor);
            won(true);
        }

        /// <summary>An exit portal opens where the boss fell (never on top of the player); walking into it ends the realm.</summary>
        private IEnumerator WalkToExit(Vector3 deathSpot, Color color)
        {
            var player = PlayerTarget.Position(_s.Camera);
            player.y = _realm.FloorY;
            var away = deathSpot - player;
            away.y = 0f;
            if (away.magnitude < 3f) away = (away.sqrMagnitude > 0.01f ? away.normalized : _realm.transform.forward) * 3f;
            var pos = _realm.Slide(player, player + away, 1.2f);
            var face = player - pos;
            face.y = 0f;
            _exit = Portal.Create(new Pose(pos, Quaternion.LookRotation(face.sqrMagnitude > 0.01f ? face.normalized : -_realm.transform.forward, Vector3.up)),
                color, _s.Content.materials, PortalHeight);
            _exit.transform.SetParent(_realm.transform, true);
            _exit.SetLabel("EXIT", color);
            yield return _exit.Open(_s.Audio);

            To(GameState.Explore);
            PublishQuest("QUEST: Go back", "Walk into the exit portal");
            _s.System.Enqueue("Walk into the portal to go back.", 3f);
            _s.Locomotion.StickEnabled = true;
            _s.Hud.Stick.SetVisible(true);
            while (!_exit.CheckCrossing(PlayerTarget.Position(_s.Camera)))
            {
                PointCompass(_exit.transform, "EXIT");
                yield return null;
            }
            _s.Hud.SetCompass(false);
            _s.Locomotion.StickEnabled = false;
            _s.Hud.Stick.SetVisible(false);
            _s.System.ClearQueue();
            _s.Audio.Play(Sfx.Rush);
        }

        private IEnumerator UnlockFlow()
        {
            _s.Inventory.Add(_s.Content.potion.id, _s.Content.player.potionsGrantedOnUnlock);
            _s.Audio.Play(Sfx.Unlock);
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "Inventory" });
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "Potions" });
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "SkillPoints" });
            yield return _s.System.ShowAndWait("Unlocked: BAG, potions, Skill Points!", null, 3f);
            _s.System.Enqueue("Low HP? Tap POTION.", 2.5f);
        }

        private IEnumerator LevelUpFlow(bool backToHall)
        {
            if (backToHall) _s.Player.SetCombatEnabled(false); // Explore re-enables it
            To(GameState.LevelUp);
            PauseService.Pause("levelup");
            _s.Audio.Play(Sfx.LevelUp);
            EventBus.Publish(new CenterFlashEvent("LEVEL UP!", new Color(0.5f, 0.9f, 1f)));
            _s.Player.RecalculateStats(true);
            RefreshHud();
            yield return _s.System.ShowAndWait(
                $"LEVEL UP! Level {_s.Progression.Level}. HP full. +{_s.Progression.UnspentStatPoints} stat points.", null, 2.5f);
            yield return _s.Stats.Open(_s.Progression, _s.Content.player.coefficients, true);
            _s.Player.RecalculateStats(false);
            RefreshHud();
            SaveNow();
            PauseService.Resume("levelup");
            if (backToHall) To(GameState.Explore);
        }

        private IEnumerator OpenStatus()
        {
            _statusOpen = true;
            PauseService.Pause("status");
            var state = Fsm.Current;
            _s.Player.SetCombatEnabled(false);
            yield return _s.Stats.Open(_s.Progression, _s.Content.player.coefficients, false);
            _s.Player.RecalculateStats(false);
            RefreshHud();
            SaveNow();
            if (Fsm.Current == state) _s.Player.SetCombatEnabled(true);
            PauseService.Resume("status");
            _statusOpen = false;
        }

        // ---------------- weapon bag ----------------

        /// <summary>The bag pauses the hall; in a boss fight the game keeps running (the player chose to look away).</summary>
        private IEnumerator OpenBag()
        {
            _statusOpen = true;
            var state = Fsm.Current;
            bool pause = state != GameState.Combat;
            if (pause) PauseService.Pause("bag");
            bool fighting = state == GameState.Combat || state == GameState.Explore;
            if (fighting) _s.Player.SetCombatEnabled(false);
            _bookRequested = false;
            ShowBag();
            while (_s.Bag.IsOpen) yield return null;
            if (pause) PauseService.Resume("bag");
            _statusOpen = false;
            if (_bookRequested) yield return OpenInventory(); // potions and the monster book; it re-enables combat itself
            else if (fighting && Fsm.Current == state) _s.Player.SetCombatEnabled(true);
        }

        private void ShowBag()
        {
            var tiles = new List<BagPanel.Tile>();
            foreach (var key in MergeRules.Stacks(_s.Inventory))
            {
                MergeRules.TryParse(key, out var id, out int tier);
                var w = _s.Content.Weapon(id);
                tiles.Add(new BagPanel.Tile
                {
                    Key = key, Name = w != null ? w.displayName : id, Color = w != null ? w.color : Color.white,
                    Stars = tier + 1, Count = _s.Inventory.Count(key), Equipped = key == _equipped,
                    CanMerge = MergeRules.CanMerge(_s.Inventory, key), MergeNeed = tier < MergeRules.MaxTier ? MergeRules.MergeCount : 0
                });
            }
            _s.Bag.Open(tiles, string.IsNullOrEmpty(_equipped));
        }

        /// <summary>Holds the weapon stack <paramref name="key"/> (null, unknown or used up = bare fists).</summary>
        private void Equip(string key)
        {
            WeaponDefinition w = null;
            int tier = 0;
            if (!string.IsNullOrEmpty(key) && _s.Inventory.Count(key) > 0 && MergeRules.TryParse(key, out var id, out tier))
                w = _s.Content.Weapon(id);
            _equipped = w != null ? key : null;
            _s.Player.SetWeapon(w, tier, _s.Content.materials);
            SaveNow();
        }

        private void MergeWeapon(string key)
        {
            var up = MergeRules.Merge(_s.Inventory, key);
            if (up == null) return;
            _s.Audio.Play(Sfx.LevelUp);
            MergeRules.TryParse(up, out var id, out int tier);
            var w = _s.Content.Weapon(id);
            // the stronger one goes straight into the hand, unless something even stronger is held
            if (w == null || _s.Inventory.Count(_equipped ?? "") == 0 || MergeRules.Bonus(w.baseDamageBonus, tier) >= _s.Player.WeaponBonus) Equip(up);
            RefreshHud();
            SaveNow();
            ShowBag();
        }

        private IEnumerator OpenInventory()
        {
            _statusOpen = true;
            PauseService.Pause("inventory");
            var state = Fsm.Current;
            bool fighting = state == GameState.Combat || state == GameState.Explore;
            if (fighting) _s.Player.SetCombatEnabled(false);
            var potion = _s.Content.potion;
            int count = _s.Inventory.Count(potion.id);

            var body = new StringBuilder();
            foreach (var kv in _s.Inventory.All)
                if (!MergeRules.IsWeapon(kv.Key)) body.AppendLine($"{_s.Content.ItemName(kv.Key)}  x{kv.Value}"); // weapons have their tiles
            if (body.Length == 0) body.AppendLine("Empty.");
            if (count > 0) body.AppendLine($"<color=#9fb8c8>{potion.description}</color>");
            if (_codex.Count > 0)
            {
                body.AppendLine("\n<b>CODEX</b>");
                foreach (var m in _s.Content.Monsters)
                    if (m && _codex.Contains(m.id))
                        body.AppendLine($"<b>{m.displayName}</b>\n<size=26>{m.codexEntry}\n<i>{m.backstory}</i></size>");
            }
            yield return _s.InventoryPrompt.Show("INVENTORY", body.ToString(), count > 0 ? "USE " + potion.displayName.ToUpper() : "CLOSE",
                count > 0 ? "CLOSE" : null);
            PauseService.Resume("inventory");
            if (count > 0 && _s.InventoryPrompt.LastResult == 0) _s.Player.TryUsePotion();
            if (fighting && Fsm.Current == state) _s.Player.SetCombatEnabled(true);
            _statusOpen = false;
        }

        // ---------------- tutorial hints (until the first kill) ----------------

        private void OnTelegraph(BossTelegraphEvent e)
        {
            if (!FirstFights) return;
            if (e.MustBlock)
            {
                if (_tutBlock) return;
                _tutBlock = true;
                EventBus.Publish(new CenterFlashEvent("HOLD TO BLOCK!", new Color(0.5f, 0.85f, 1f)));
            }
            else if (!_tutDodge)
            {
                _tutDodge = true;
                EventBus.Publish(new CenterFlashEvent("STEP ASIDE!", new Color(1f, 0.5f, 0.3f)));
            }
        }

        private void OnStaggered(BossStaggeredEvent e)
        {
            if (!FirstFights || _tutStagger) return;
            _tutStagger = true;
            _s.System.Enqueue("It is dizzy! Punch now!", 2.5f);
        }

        private void OnPhase(BossPhaseEvent e)
        {
            EventBus.Publish(new CenterFlashEvent("ENRAGED", new Color(1f, 0.35f, 0.25f)));
            _s.System.Enqueue("It is angry now: faster, new attacks!", 3f);
        }

        private void OnPunchMissed(PunchMissedEvent e)
        {
            if (!_tutorialDone || !e.TooFar || _tooFarHints >= 2) return; // the tutorial card already says what to do
            _tooFarHints++;
            EventBus.Publish(new CenterFlashEvent("TOO FAR", new Color(0.8f, 0.8f, 0.8f)));
            if (_tooFarHints == 1) _s.System.Enqueue("Too far! Step closer, punch, step back.", 3f);
        }

        private void OnPlayerDied(PlayerDiedEvent e) => _playerDied = true;

        private void OnProgressionChanged(ProgressionChangedEvent e) => RefreshHud();

        private static void PublishQuest(string title, string objective) =>
            EventBus.Publish(new QuestUpdatedEvent { Title = title, Objective = objective });

        private void RefreshHud()
        {
            if (_s?.Hud == null) return;
            bool anyItems = false;
            foreach (var _ in _s.Inventory.All) { anyItems = true; break; }
            _s.Hud.Refresh(_s.Progression, _s.Inventory.Count(_s.Content.potion.id), anyItems || _codex.Count > 0);
            bool canMerge = false;
            foreach (var key in MergeRules.Stacks(_s.Inventory)) canMerge |= MergeRules.CanMerge(_s.Inventory, key);
            _s.Hud.SetBagAlert(canMerge);
            _s.Player.PublishVitals();
        }

        private bool _saveLoaded; // false until Init has read the save (a quit or pause before that must not write Level 1)

        private void SaveNow()
        {
            if (_s?.Save == null || !_saveLoaded) return;
            var data = SaveData.FromRuntime(_s.Progression, _s.Inventory, _introSeen, _highestRankCleared, _portalsCleared, _codex, _equipped);
            data.tutorialDone = _tutorialDone;
            _s.Save.Save(data);
        }
    }
}
