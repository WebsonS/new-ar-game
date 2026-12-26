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
        public StatAllocationPanel Stats;
        public ArenaBoundary Boundary;
        public ARCameraBackground CameraBackground; // null without AR
        public GameObject FallbackGround;          // null with AR
    }

    /// <summary>
    /// Owns the GameStateMachine and runs the loop:
    /// Safety → floor scan → Intro (one wake-up, eyes open inside the sealed dungeon hall) → Explore (move stick,
    /// roaming monsters you may fight, a Gate 5–6 steps ahead) → walk into the Gate → whiteout → closed arena →
    /// Combat (boss) → rewards / LevelUp → Results → back in the hall in front of a new Gate, monsters one tier harder.
    /// </summary>
    public class GameDirector : MonoBehaviour
    {
        private const float PortalHeight = 2.6f;
        private const float BossSpawnDistance = 1.8f;
        private const float LaptopArenaScale = 1.8f; // no real room to fit into without AR: a bigger arena shows the whole boss and leaves space to dodge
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
        private bool _introSeen;
        private int _highestRankCleared = -1;
        private int _portalsCleared;
        private readonly HashSet<string> _codex = new HashSet<string>();
        private readonly System.Random _rng = new System.Random();

        private DungeonHall _hall;
        private Portal _portal;
        private GateRankDefinition _portalGate;
        private readonly List<MonsterController> _monsters = new List<MonsterController>();
        private readonly Queue<(MonsterDefinition def, int xp)> _pendingKills = new Queue<(MonsterDefinition, int)>();
        private ArenaRoot _arena;
        private BossController _boss;
        private bool _playerDied;
        private bool _resetRequested;
        private bool _statusOpen;
        private float _fightStart;
        private int _tutStep;
        private bool _tutBlock, _tutStagger, _tutAggro;
        private int _tooFarHints;

        public GameStateMachine Fsm { get; } = new GameStateMachine();

        private float ArenaScale => _s.ArMode ? 1f : LaptopArenaScale;

        private bool Tutorial => _s.Progression.TotalKills == 0;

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
            _s.Hud.BagPressed += () => { if (!_statusOpen) StartCoroutine(OpenInventory()); };
            _s.Inventory.Changed += (_, __) => RefreshHud();

            var data = _s.Save.Load();
            if (data != null)
            {
                data.ApplyTo(_s.Progression, _s.Inventory);
                _introSeen = data.introSeen;
                _highestRankCleared = data.highestRankCleared;
                _portalsCleared = Mathf.Max(0, data.portalsCleared);
                if (data.codex != null) _codex.UnionWith(data.codex);
                _s.Player.RecalculateStats(true);
            }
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
                yield return _s.System.ShowAndWait("…You are awake. Good.");
                yield return _s.System.ShowAndWait("Player detected. You have been selected.");
                yield return _s.System.ShowAndWait("You are inside a sealed dungeon. A Gate has opened ahead of you.", null, 2.5f);
                yield return _s.System.ShowAndWait(_s.ArMode
                    ? "Move with the stick (bottom left). Monsters roam this hall: they leave you alone unless you get close or strike first.\n<b>Walk into the Gate</b> when you are ready."
                    : "Move with the stick or WASD. Monsters roam this hall: they leave you alone unless you get close or strike first.\n<b>Walk into the Gate</b> when you are ready.", null, 3f);
            }
            else
            {
                yield return _s.System.ShowAndWait(
                    $"Welcome back, {_s.Progression.Title}. The hall remembers you.\n<b>{_portalGate.displayName}</b> is open.", null, 2.5f);
            }

            while (true)
            {
                yield return Explore();
                if (_resetRequested) { ResetGame(); yield break; }

                var gate = _portalGate;
                var facing = -_portal.transform.forward; // the direction they walked
                _s.System.ClearQueue();
                _s.Audio.Play(Sfx.Rush);
                yield return _s.Fx.Whiteout(() => BuildArena(facing, gate));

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
            SpawnMonsters();
        }

        private void OpenHallPortal(bool instant)
        {
            if (_portal) Destroy(_portal.gameObject);
            _portalGate = _s.Content.GateAfter(_portalsCleared);
            var layout = _hall.Layout;
            var pos = _hall.ToWorld(layout.Portal);
            float height = PortalHeight;
            if (layout.PortalRingRadius > 0f && layout.Portal.y > 0.5f) // fill the hall's modelled stone ring
            {
                height = Mathf.Min(PortalHeight, layout.PortalRingRadius * 2f * 0.96f);
                pos.y = _hall.FloorY + layout.Portal.y - height * 0.5f;
            }
            var toStart = _hall.ToWorld(layout.PlayerStart) - pos;
            toStart.y = 0f;
            if (toStart.sqrMagnitude < 0.01f) toStart = -_hall.transform.forward;
            _portal = Portal.Create(new Pose(pos, Quaternion.LookRotation(toStart.normalized, Vector3.up)),
                _portalGate.portalColor, _s.Content.materials, height);
            _portal.transform.SetParent(_hall.transform, true);
            var glow = _portal.transform.Find("FloorGlow"); // keep the floor ring on the dais, not in the air
            if (glow) glow.position = new Vector3(glow.position.x, _hall.FloorY + layout.PortalFloorY + 0.01f, glow.position.z);
            _portal.SetLabel($"{_portalGate.displayName}\n<size=40>{_s.Content.BossFor(_portalGate).displayName}</size>", _portalGate.portalColor);
            if (instant) _portal.OpenInstant();
            else StartCoroutine(_portal.Open(_s.Audio));
        }

        private void SpawnMonsters()
        {
            foreach (var m in _monsters)
                if (m) Destroy(m.gameObject);
            _monsters.Clear();
            var defs = _s.Content.Monsters;
            if (defs == null || defs.Length == 0) return;
            var lairs = _hall.Layout.Lairs;
            for (int i = 0; i < lairs.Count; i++)
            {
                var def = defs[i % defs.Length];
                if (!def) continue;
                _monsters.Add(MonsterController.Spawn(def, _portalsCleared, _hall, _hall.ToWorld(lairs[i]), i + 1,
                    _s.Content.art, _s.Content.materials, _s.Player, _s.Camera, _s.Audio));
            }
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
            float nextHint = Time.unscaledTime + 45f;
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
                if (_portal && _portal.CheckCrossing(PlayerTarget.Position(_s.Camera))) break;
                if (Time.unscaledTime > nextHint)
                {
                    nextHint = Time.unscaledTime + 60f;
                    _s.System.Enqueue("The Gate is waiting. Follow the arrow at the top of the screen.", 3f);
                }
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
                PublishQuest("QUEST: Enter the Gate", $"{_portalGate.displayName} · {_s.Content.BossFor(_portalGate).displayName}");
            }
            _s.Locomotion.StickEnabled = on;
            _s.Hud.Stick.SetVisible(on);
            _s.Player.SetCombatEnabled(on);
            if (!on) _s.Hud.SetCompass(false);
        }

        private void UpdateCompass()
        {
            if (!_portal)
            {
                _s.Hud.SetCompass(false);
                return;
            }
            var camT = _s.Camera.transform;
            var to = _portal.transform.position - camT.position;
            to.y = 0f;
            var fwd = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
            if (fwd.sqrMagnitude < 0.001f) fwd = Vector3.ProjectOnPlane(camT.up, Vector3.up);
            _s.Hud.SetCompass(true, Vector3.SignedAngle(fwd, to, Vector3.up), to.magnitude);
        }

        private IEnumerator FallInHall()
        {
            _playerDied = false;
            SetExploring(false);
            To(GameState.Results);
            yield return new WaitForSeconds(1.2f);
            SaveNow();
            yield return _s.Prompt.Show("YOU HAVE FALLEN",
                "Your HP reached zero. Progress is kept.\n\nThe monsters return to their lairs. Watch the cracks: step aside when they flare, strike while it recovers.",
                "GET UP", "RESET PROGRESS");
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
            _monsters.RemoveAll(m => !m || !m.IsAlive);

            foreach (var (entry, count) in LootTable.Roll(def.loot, _rng.NextDouble))
            {
                var offset = Quaternion.Euler(0f, (float)_rng.NextDouble() * 360f, 0f) * Vector3.forward * (0.3f + 0.4f * (float)_rng.NextDouble());
                var id = entry.itemId;
                var label = count > 1 ? $"{entry.displayName} ×{count}" : entry.displayName;
                LootPickup.Create(_hall ? _hall.transform : null, e.Position + offset, def.crackColor, _s.Content.materials, _s.Camera, () =>
                {
                    _s.Inventory.Add(id, count);
                    _s.Audio.Play(Sfx.SystemChime, 0.6f);
                    _s.System.Enqueue($"Obtained: <b>{label}</b>", 2f);
                    SaveNow();
                });
            }
            _pendingKills.Enqueue((def, e.Xp));
        }

        private IEnumerator MonsterReward(MonsterDefinition def, int xp)
        {
            var kill = _s.Progression.RegisterKill();
            _s.System.Enqueue($"{def.displayName} defeated.  +{xp} XP", 2.5f);
            if (_codex.Add(def.id))
            {
                _s.Audio.Play(Sfx.Unlock);
                _s.System.Enqueue($"[CODEX] New entry: <b>{def.displayName}</b>\n<size=30>{def.personality}</size>\n<size=26>(BAG → Codex)</size>", 4f);
            }
            if (kill.UnlockedPotionsAndSkillPoints) yield return UnlockFlow();
            int levels = _s.Progression.AddXp(xp);
            RefreshHud();
            SaveNow();
            if (levels > 0) yield return LevelUpFlow(true);
        }

        private void OnMonsterAggro(MonsterAggroEvent e)
        {
            if (Fsm.Current != GameState.Explore) return;
            if (e.Aggressive)
            {
                PublishQuest("QUEST: Survive", $"Defeat {e.Name}, or get 10 m away");
                if (_tutAggro || !Tutorial) return;
                _tutAggro = true;
                _s.System.Enqueue($"{e.Name} has noticed you.\nWatch its cracks: step aside when they flare, punch while it recovers. Hold to block.", 4f);
            }
            else PublishQuest("QUEST: Enter the Gate", $"{_portalGate.displayName} · {_s.Content.BossFor(_portalGate).displayName}");
        }

        // ---------------- Gate → arena → boss → back to the hall ----------------

        private void BuildArena(Vector3 facing, GateRankDefinition gate)
        {
            if (_arena) Destroy(_arena.gameObject);
            _hall.gameObject.SetActive(false); // hides the Gate, monsters and loot with it
            _s.Locomotion.SetHall(null);
            var c = _s.Camera.transform.position;
            var center = new Vector3(c.x, _floorY, c.z);
            _arena = ArenaRoot.Create(center, facing, _s.Content.art, _s.Content.materials, gate.portalColor, ArenaScale);
            if (_s.ArMode)
            {
                _s.Boundary.SetArena(center); // real room: darken past the cleared space and pause the boss
                _s.Locomotion.SetArena(center, ArenaBoundary.SoftRadius + 0.1f);
            }
            else _s.Locomotion.SetArena(center, 2f * ArenaScale); // just inside the walls (clear radius 2.2 m)
        }

        private IEnumerator ReturnToHall(bool cleared)
        {
            yield return _s.Fx.Whiteout(() =>
            {
                if (_arena) Destroy(_arena.gameObject);
                _arena = null;
                _s.Boundary.Clear();
                _s.Locomotion.ClearArena();
                _hall.gameObject.SetActive(true);
                _s.Locomotion.SetHall(_hall);
                if (cleared)
                {
                    OpenHallPortal(false);
                    SpawnMonsters();
                }
                _s.Locomotion.Teleport(_portal.transform.position + _portal.transform.forward * ReturnDistance);
                _s.Player.RecalculateStats(true);
            });
            if (cleared)
            {
                _s.System.Enqueue($"WARNING. A new Gate has opened: <b>{_portalGate.displayName}</b>.", 2.5f);
                _s.System.Enqueue($"The monsters of this hall have grown stronger.  [Tier {MonsterRules.TierLabel(_portalsCleared)}]", 3f);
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
            PublishQuest("QUEST: Gatekeeper", $"Defeat {bossDef.displayName}");

            var pos = _arena.Center + _arena.Forward * (BossSpawnDistance * ArenaScale);
            _boss = BossController.Spawn(bossDef, gate, _s.Content.art, _s.Content.materials, _s.Player, _s.Camera,
                _s.Audio, _arena.Center, pos, Quaternion.LookRotation(-_arena.Forward, Vector3.up), 1.9f * ArenaScale);
            _s.System.Enqueue(Tutorial
                ? "[QUEST] Defeat the Gatekeeper.\nTap to strike when you are close. Hold to block. Step to dodge."
                : $"<b>{gate.displayName}</b> · {bossDef.displayName}\n<color=#ff9a9a>{gate.dangerWarning}</color>", 4f);
            _s.System.SetCompact(true);
            _s.Player.SetCombatEnabled(true);
            _fightStart = Time.time;

            while (!_playerDied && !_boss.DeathFinished)
            {
                _boss.Paused = _s.Boundary.PastHardLine; // only for safety: standing at the soft line no longer freezes the fight
                yield return null;
            }
            _s.Player.SetCombatEnabled(false);
            _s.Hud.SetCombatHints(false);
            _s.System.SetCompact(false);

            if (_playerDied)
            {
                _playerDied = false;
                To(GameState.Results);
                yield return new WaitForSeconds(1.2f);
                Destroy(_boss.gameObject);
                _boss = null;
                SaveNow();
                yield return _s.Prompt.Show("YOU HAVE FALLEN",
                    $"Your HP reached zero. {bossDef.displayName} remains.\n\nProgress is kept. You wake in the hall, in front of its Gate. Watch its wind-ups: step aside, block the burst, strike when it staggers.",
                    "RETURN TO THE HALL", "RESET PROGRESS");
                _resetRequested = _s.Prompt.LastResult == 1;
                won(false);
                yield break;
            }

            // ---------- VICTORY: rewards → level up → stats → results ----------
            float seconds = Time.time - _fightStart;
            int xp = _boss.XpReward;
            Destroy(_boss.gameObject);
            _boss = null;

            var kill = _s.Progression.RegisterKill();
            bool unlocked = _s.Progression.UnlockPotionsAndSkillPoints() || kill.UnlockedPotionsAndSkillPoints;
            _s.Audio.Play(Sfx.SystemChime);
            yield return _s.System.ShowAndWait($"[QUEST COMPLETE] {bossDef.displayName} defeated.\n+{xp} XP", null, 2.5f);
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
                $"A new Gate is opening in the hall. Its monsters grow stronger (Tier {MonsterRules.TierLabel(_portalsCleared)}).",
                "CONTINUE", "RESET PROGRESS");
            _resetRequested = _s.Prompt.LastResult == 1;
            won(true);
        }

        private IEnumerator UnlockFlow()
        {
            _s.Inventory.Add(_s.Content.potion.id, _s.Content.player.potionsGrantedOnUnlock);
            _s.Audio.Play(Sfx.Unlock);
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "Inventory" });
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "Potions" });
            EventBus.Publish(new FeatureUnlockedEvent { Feature = "SkillPoints" });
            yield return _s.System.ShowAndWait("New functions unlocked:\n[Inventory]  [Recovery Potion x1]  [Skill Points]", null, 3.5f);
            _s.System.Enqueue("Tap POTION when your HP is low. It restores 40% of your max HP.", 3.5f);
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
                $"LEVEL UP. You are now Level {_s.Progression.Level}.\nHP fully restored. Stat points available: {_s.Progression.UnspentStatPoints}.", null, 2.5f);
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
            foreach (var kv in _s.Inventory.All) body.AppendLine($"{_s.Content.ItemName(kv.Key)}  x{kv.Value}");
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
            if (!Tutorial) return;
            if (e.MustBlock)
            {
                if (_tutBlock) return;
                _tutBlock = true;
                EventBus.Publish(new CenterFlashEvent("HOLD TO BLOCK!", new Color(0.5f, 0.85f, 1f)));
                _s.System.Enqueue("Hold to block the shard burst.", 3f);
            }
            else if (_tutStep < 2)
            {
                EventBus.Publish(new CenterFlashEvent("STEP ASIDE!", new Color(1f, 0.5f, 0.3f)));
                if (_tutStep == 0) _s.System.Enqueue("Step aside when it winds up.", 3f);
                _tutStep++;
            }
        }

        private void OnStaggered(BossStaggeredEvent e)
        {
            if (!Tutorial || _tutStagger) return;
            _tutStagger = true;
            _s.System.Enqueue("Strike when it staggers.", 3f);
        }

        private void OnPhase(BossPhaseEvent e)
        {
            EventBus.Publish(new CenterFlashEvent("ENRAGED", new Color(1f, 0.35f, 0.25f)));
            _s.System.Enqueue("Warning: the Gatekeeper is enraged. It is faster, and it has new attacks.", 3f);
        }

        private void OnPunchMissed(PunchMissedEvent e)
        {
            if (!e.TooFar || _tooFarHints >= 2) return;
            _tooFarHints++;
            EventBus.Publish(new CenterFlashEvent("TOO FAR", new Color(0.8f, 0.8f, 0.8f)));
            if (_tooFarHints == 1) _s.System.Enqueue("Too far. Its reach is longer than yours: step in to strike, then step back out.", 3.5f);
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
            _s.Player.PublishVitals();
        }

        private void SaveNow()
        {
            if (_s?.Save == null) return;
            _s.Save.Save(SaveData.FromRuntime(_s.Progression, _s.Inventory, _introSeen, _highestRankCleared, _portalsCleared, _codex));
        }
    }
}
