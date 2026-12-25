using System.Collections;
using System.Collections.Generic;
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
        public ARAnchorManager AnchorManager;
        public SaveService Save;
        public PlayerProgression Progression;
        public Inventory Inventory;
        public AudioHub Audio;
        public SessionSafety Safety;
        public PlayerCombat Player;
        public HudView Hud;
        public SystemWindow System;
        public IntroSequence Intro;
        public RealityBreak Break;
        public PromptPanel Prompt;
        public PromptPanel InventoryPrompt;
        public StatAllocationPanel Stats;
        public ArenaBoundary Boundary;
        public ARCameraBackground CameraBackground; // null without AR
        public GameObject FallbackGround;          // null with AR
    }

    /// <summary>
    /// Owns the GameStateMachine and runs the slice:
    /// Intro (real room) → PlaneScan → Safety → [first run: reality break → faint → wake with a Gate torn open]
    /// → PortalOpen (walk through) → whiteout → closed arena → Combat (one boss) → LevelUp → Results
    /// → PortalOpen (two new Gates) → walk through one → next boss …
    /// </summary>
    public class GameDirector : MonoBehaviour
    {
        private const float RoomPortalDistance = 2.6f;
        private const float RoomPortalHeight = 2.6f;
        private const float ArenaPortalHeight = 2.0f;
        private const float ArenaPortalDistance = 1.15f; // from the arena centre, inside the 1.3 m boundary
        private const float BossSpawnDistance = 1.8f;

        private const string SafetyText =
            "• Clear a space of at least <b>2 × 2 m</b> (about 7 × 7 ft), with a clear path about <b>3 m</b> straight ahead: you will walk into a Gate.\n" +
            "• Move pets, furniture corners, cables and glass out of the way.\n" +
            "• Stay away from stairs, balconies, windows and roads.\n" +
            "• You will dodge by <b>taking small steps</b>. Never run, never walk backwards blindly.\n" +
            "• If the screen darkens, you have left the arena: step back toward its centre.\n" +
            "• Keep a firm grip on your phone; consider a wrist strap.\n" +
            "• Take a break every 10 minutes, or immediately if you feel dizzy or tired.\n" +
            "• Children should play with adult supervision.";

        private GameServices _s;
        private float _floorY;
        private bool _introSeen;
        private int _highestRankCleared = -1;
        private readonly List<Portal> _portals = new List<Portal>();
        private readonly List<GateRankDefinition> _portalGates = new List<GateRankDefinition>();
        private GateRankDefinition _chosenGate;
        private ArenaRoot _arena;
        private BossController _boss;
        private bool _playerDied;
        private bool _resetRequested;
        private bool _retry;
        private bool _statusOpen;
        private float _fightStart;
        private bool _tutorial;
        private int _tutStep;
        private bool _tutBlock, _tutStagger;
        private int _tooFarHints;

        public GameStateMachine Fsm { get; } = new GameStateMachine();

        public void Init(GameServices services)
        {
            _s = services;
            Fsm.Changed += (from, to) =>
            {
                Debug.Log($"[MonarkX] State {from} → {to}");
                EventBus.Publish(new StateChangedEvent { From = from, To = to });
            };
            _s.Hud.StatusPressed += () => { if (!_statusOpen && (Fsm.Current == GameState.Combat || Fsm.Current == GameState.PortalOpen)) StartCoroutine(OpenStatus()); };
            _s.Hud.PotionPressed += () => _s.Player.TryUsePotion();
            _s.Hud.BagPressed += () => { if (!_statusOpen) StartCoroutine(OpenInventory()); };
            _s.Inventory.Changed += (_, __) => RefreshHud();

            var data = _s.Save.Load();
            if (data != null)
            {
                data.ApplyTo(_s.Progression, _s.Inventory);
                _introSeen = data.introSeen;
                _highestRankCleared = data.highestRankCleared;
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
        }

        private void OnDisable()
        {
            EventBus.Unsubscribe<BossTelegraphEvent>(OnTelegraph);
            EventBus.Unsubscribe<BossStaggeredEvent>(OnStaggered);
            EventBus.Unsubscribe<BossPhaseEvent>(OnPhase);
            EventBus.Unsubscribe<PunchMissedEvent>(OnPunchMissed);
            EventBus.Unsubscribe<PlayerDiedEvent>(OnPlayerDied);
            EventBus.Unsubscribe<ProgressionChangedEvent>(OnProgressionChanged);
        }

        private void OnApplicationPause(bool paused)
        {
            if (paused) SaveNow();
        }

        private void OnApplicationQuit() => SaveNow();

        private void To(GameState state)
        {
            if (!Fsm.TryTransition(state))
                Debug.LogWarning($"[MonarkX] Invalid transition {Fsm.Current} → {state}");
        }

        public IEnumerator Run()
        {
            // ---------- INTRO: wake up in the real room ----------
            To(GameState.Intro);
            _s.Hud.SetVisible(false);
            bool returning = _introSeen;
            _introSeen = true;
            yield return _s.Intro.Play(_s.KeepPostProcessing);

            // ---------- PLANE SCAN (quiet; the System has not spoken yet on a first run) ----------
            To(GameState.PlaneScan);
            _s.Placement.SetPlaneDetection(true);
            _s.Placement.SetPlanesVisible(returning);
            Say(returning, "Look down at the floor around you and move your phone slowly.", 8f);
            float stable = 0f;
            float hintAt = Time.unscaledTime + 12f;
            while (true)
            {
                if (_s.Placement.TryGetFloorHeight(out var y))
                {
                    _floorY = y;
                    stable += Time.unscaledDeltaTime;
                    if (stable >= 0.75f) break;
                }
                else stable = 0f;

                if (Time.unscaledTime > hintAt)
                {
                    hintAt = Time.unscaledTime + 12f;
                    Say(returning, "Turn on more light and aim at a textured floor (rugs and wood work best).", 5f);
                }
                yield return null;
            }
            _s.System.ClearQueue();
            _s.Break.Hint("");
            _s.Placement.SetPlanesVisible(false);

            // ---------- SAFETY ----------
            To(GameState.Safety);
            yield return _s.Prompt.Show("BEFORE YOU PLAY", SafetyText, "MY AREA IS CLEAR");
            _s.Safety.StartSession();

            var gate = _s.Content.startingGate;
            if (!returning)
            {
                // ---------- REALITY BREAK: the room distorts, shatters, the player faints ----------
                yield return new WaitForSecondsRealtime(2.5f); // a few quiet seconds of the normal room
                yield return _s.Break.Anomaly();
                yield return _s.Break.Shatter();
                yield return _s.Intro.Faint();
                _s.Break.Clear();

                // ---------- WAKE IN THE SAME ROOM: a Gate has torn open while they were out ----------
                OpenRoomPortal(gate, true);
                yield return _s.Intro.Reawaken(_s.KeepPostProcessing);
                _s.Audio.Play(Sfx.SystemChime);
                yield return _s.System.ShowAndWait("…You are awake. Good.");
                yield return _s.System.ShowAndWait("Player detected. You have been selected.");
                yield return _s.System.ShowAndWait("A Gate has opened in front of you.\n<b>Walk through it.</b>", null, 2.5f);
            }
            else
            {
                OpenRoomPortal(gate, false);
                _s.System.Enqueue("WARNING. A Gate is opening in your vicinity.", 2f);
                yield return _portals[0].Open(_s.Audio);
                _s.Audio.Play(Sfx.SystemChime);
                yield return _s.System.ShowAndWait($"Welcome back, {_s.Progression.Title}. The Gates have not stopped.\n<b>Walk through it.</b>", null, 2.5f);
            }
            yield return WalkIntoGate();
            gate = _chosenGate;

            // ---------- BOSS LOOP ----------
            while (true)
            {
                yield return Fight(gate);
                if (_resetRequested)
                {
                    _s.Save.Delete();
                    PauseService.Reset();
                    var scene = SceneManager.GetActiveScene();
                    if (scene.buildIndex >= 0) SceneManager.LoadScene(scene.buildIndex);
                    else SceneManager.LoadScene(scene.name);
                    yield break;
                }
                if (_retry) continue;
                yield return OfferNextGates();
                gate = _chosenGate;
            }
        }

        /// <summary>Before the System awakens, instructions are plain quiet hints, not System messages.</summary>
        private void Say(bool systemAwake, string text, float seconds)
        {
            if (systemAwake) _s.System.Enqueue(text, seconds);
            else _s.Break.Hint(text);
        }

        // ---------------- portals ----------------

        private void OpenRoomPortal(GateRankDefinition gate, bool instant)
        {
            To(GameState.PortalOpen);
            if (_s.ArMode && _s.Placement.TryGetFloorHeight(out var latestFloor)) _floorY = latestFloor;
            var pose = _s.Placement.ComputePortalPose(_floorY, RoomPortalDistance);
            var portal = Portal.Create(pose, gate.portalColor, _s.Content.materials, RoomPortalHeight);
            if (_s.ArMode && _s.AnchorManager) portal.gameObject.AddComponent<ARAnchor>();
            _s.Placement.SetPlanesVisible(false);
            _s.Placement.SetPlaneDetection(false);
            if (instant) portal.OpenInstant();
            _portals.Add(portal);
            _portalGates.Add(gate);
        }

        /// <summary>Waits until the player physically walks through one of the open Gates, then swaps in the arena.</summary>
        private IEnumerator WalkIntoGate()
        {
            _s.Hud.SetVisible(true);
            _s.Hud.SetCombatHints(false);
            RefreshHud();
            PublishQuest("QUEST: Enter the Gate", _s.ArMode ? "Walk into the Gate" : "Walk into the Gate (WASD)");
            float nextHint = Time.unscaledTime + 15f;
            int chosen = -1;
            while (chosen < 0)
            {
                var body = PlayerTarget.Position(_s.Camera);
                for (int i = 0; i < _portals.Count; i++)
                    if (_portals[i] && _portals[i].CheckCrossing(body)) { chosen = i; break; }
                if (chosen < 0 && Time.unscaledTime > nextHint)
                {
                    nextHint = Time.unscaledTime + 15f;
                    _s.System.Enqueue(_s.ArMode ? "The Gate is waiting. Walk into it." : "The Gate is waiting. Walk into it with W.", 3f);
                }
                yield return null;
            }

            _chosenGate = _portalGates[chosen];
            var facing = -_portals[chosen].transform.forward; // the direction they walked
            var gate = _chosenGate;
            _s.System.ClearQueue();
            _s.Audio.Play(Sfx.Rush);
            yield return _s.Break.Whiteout(() => BuildArena(facing, gate));
        }

        private void BuildArena(Vector3 facing, GateRankDefinition gate)
        {
            foreach (var p in _portals)
                if (p) Destroy(p.gameObject);
            _portals.Clear();
            _portalGates.Clear();
            if (_arena) Destroy(_arena.gameObject);

            var c = _s.Camera.transform.position;
            var center = new Vector3(c.x, _floorY, c.z);
            _arena = ArenaRoot.Create(center, facing, _s.Content.art, _s.Content.materials, gate.portalColor);
            if (_s.ArMode && _s.AnchorManager) _arena.gameObject.AddComponent<ARAnchor>();
            SetRealRoomVisible(false);
            _s.Boundary.SetArena(center);
        }

        private void SetRealRoomVisible(bool visible)
        {
            if (_s.CameraBackground) _s.CameraBackground.enabled = visible;
            if (_s.FallbackGround) _s.FallbackGround.SetActive(visible);
        }

        private IEnumerator OfferNextGates()
        {
            To(GameState.PortalOpen);
            var gates = _s.Content.NextGates;
            float[] angles = { -38f, 38f };
            for (int i = 0; i < gates.Length && i < angles.Length; i++)
            {
                var g = gates[i];
                if (!g) continue;
                var pos = _arena.PointAt(angles[i], ArenaPortalDistance);
                pos.y = _floorY;
                var toCenter = _arena.Center - pos;
                toCenter.y = 0f;
                var portal = Portal.Create(new Pose(pos, Quaternion.LookRotation(toCenter.normalized, Vector3.up)),
                    g.portalColor, _s.Content.materials, ArenaPortalHeight);
                portal.transform.SetParent(_arena.transform, true);
                portal.SetLabel($"{g.displayName}\n<size=40>{_s.Content.BossFor(g).displayName}</size>", g.portalColor);
                _portals.Add(portal);
                _portalGates.Add(g);
                StartCoroutine(portal.Open(i == 0 ? _s.Audio : null));
            }
            _s.System.Enqueue("WARNING. Multiple Gates detected.", 2f);
            yield return new WaitForSeconds(2f);
            yield return _s.System.ShowAndWait("Two Gates have opened.\nChoose one and <b>walk into it</b>.", null, 3f);
            yield return WalkIntoGate();
        }

        // ---------------- fight ----------------

        private IEnumerator Fight(GateRankDefinition gate)
        {
            To(GameState.Combat);
            _playerDied = false;
            _retry = false;
            _s.Player.RecalculateStats(true);
            var bossDef = _s.Content.BossFor(gate);
            _tutorial = _s.Progression.TotalKills == 0;

            _s.Hud.SetVisible(true);
            _s.Hud.SetCombatHints(true);
            RefreshHud();
            PublishQuest("QUEST: Gatekeeper", $"Defeat {bossDef.displayName}");

            var pos = _arena.Center + _arena.Forward * BossSpawnDistance;
            _boss = BossController.Spawn(bossDef, gate, _s.Content.art, _s.Content.materials, _s.Player, _s.Camera,
                _s.Audio, _arena.Center, pos, Quaternion.LookRotation(-_arena.Forward, Vector3.up));
            _s.System.Enqueue(_tutorial
                ? "[QUEST] Defeat the Gatekeeper.\nTap to strike when you are close. Hold to block. Step to dodge."
                : $"<b>{gate.displayName}</b> · {bossDef.displayName}\n<color=#ff9a9a>{gate.dangerWarning}</color>", 4f);
            _s.Player.SetCombatEnabled(true);
            _fightStart = Time.time;

            while (!_playerDied && !_boss.DeathFinished)
            {
                _boss.Paused = _s.Boundary.OutOfBounds;
                yield return null;
            }
            _s.Player.SetCombatEnabled(false);
            _s.Hud.SetCombatHints(false);

            if (_playerDied)
            {
                To(GameState.Results);
                yield return new WaitForSeconds(1.2f);
                Destroy(_boss.gameObject);
                _boss = null;
                SaveNow();
                yield return _s.Prompt.Show("YOU HAVE FALLEN",
                    $"Your HP reached zero. {bossDef.displayName} remains.\n\nProgress is kept. Move back to the centre of the arena and watch its wind-ups: step aside, block the burst, strike when it staggers.",
                    "ENTER AGAIN", "RESET PROGRESS");
                _resetRequested = _s.Prompt.LastResult == 1;
                _retry = !_resetRequested;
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
            if (unlocked)
            {
                _s.Inventory.Add(_s.Content.potion.id, _s.Content.player.potionsGrantedOnUnlock);
                _s.Audio.Play(Sfx.Unlock);
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "Inventory" });
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "Potions" });
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "SkillPoints" });
                yield return _s.System.ShowAndWait("New functions unlocked:\n[Inventory]  [Recovery Potion x1]  [Skill Points]", null, 3.5f);
                _s.System.Enqueue("Tap POTION when your HP is low. It restores 40% of your max HP.", 3.5f);
            }
            int levels = _s.Progression.AddXp(xp);
            if (_highestRankCleared < (int)gate.rank)
            {
                _highestRankCleared = (int)gate.rank;
                _s.Progression.Title = "Gate Survivor";
                _s.System.Enqueue("Title acquired: <b>Gate Survivor</b>.", 2.5f);
            }
            RefreshHud();
            SaveNow();
            if (levels > 0) yield return LevelUpFlow();

            To(GameState.Results);
            yield return _s.Prompt.Show("GATE CLEARED",
                $"{bossDef.displayName} defeated\nXP gained: {xp}\nTime: {seconds:0}s\n\nLevel {_s.Progression.Level}  ·  {_s.Progression.Title}\n\nMore Gates are opening…",
                "CONTINUE", "RESET PROGRESS");
            _resetRequested = _s.Prompt.LastResult == 1;
        }

        private IEnumerator LevelUpFlow()
        {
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
        }

        private IEnumerator OpenStatus()
        {
            _statusOpen = true;
            PauseService.Pause("status");
            bool wasCombat = Fsm.Current == GameState.Combat;
            if (wasCombat) _s.Player.SetCombatEnabled(false);
            yield return _s.Stats.Open(_s.Progression, _s.Content.player.coefficients, false);
            _s.Player.RecalculateStats(false);
            RefreshHud();
            SaveNow();
            if (wasCombat && Fsm.Current == GameState.Combat) _s.Player.SetCombatEnabled(true);
            PauseService.Resume("status");
            _statusOpen = false;
        }

        private IEnumerator OpenInventory()
        {
            _statusOpen = true;
            PauseService.Pause("inventory");
            bool wasCombat = Fsm.Current == GameState.Combat;
            if (wasCombat) _s.Player.SetCombatEnabled(false);
            var potion = _s.Content.potion;
            int count = _s.Inventory.Count(potion.id);
            string body = count > 0
                ? $"{potion.displayName}  x{count}\n<color=#9fb8c8>{potion.description}</color>"
                : "Empty.";
            yield return _s.InventoryPrompt.Show("INVENTORY", body, count > 0 ? "USE " + potion.displayName.ToUpper() : "CLOSE",
                count > 0 ? "CLOSE" : null);
            PauseService.Resume("inventory");
            if (count > 0 && _s.InventoryPrompt.LastResult == 0) _s.Player.TryUsePotion();
            if (wasCombat && Fsm.Current == GameState.Combat) _s.Player.SetCombatEnabled(true);
            _statusOpen = false;
        }

        // ---------------- tutorial hints (first fight only) ----------------

        private void OnTelegraph(BossTelegraphEvent e)
        {
            if (!_tutorial) return;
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
            if (!_tutorial || _tutStagger) return;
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
            _s.Hud.Refresh(_s.Progression, _s.Inventory.Count(_s.Content.potion.id));
            _s.Player.PublishVitals();
        }

        private void SaveNow()
        {
            if (_s?.Save == null) return;
            _s.Save.Save(SaveData.FromRuntime(_s.Progression, _s.Inventory, _introSeen, _highestRankCleared));
        }
    }
}
