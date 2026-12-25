using System.Collections;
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
    }

    /// <summary>
    /// Owns the GameStateMachine and runs the vertical-slice flow:
    /// Intro (real room) → PlaneScan → Safety → RealityBreak → Dungeon → PortalOpen → Combat ⇄ LevelUp → Results.
    /// </summary>
    public class GameDirector : MonoBehaviour
    {
        private const string SafetyText =
            "• Clear a space of at least <b>2 × 2 m</b> (about 7 × 7 ft).\n" +
            "• Move pets, furniture corners, cables and glass out of the way.\n" +
            "• Stay away from stairs, balconies, windows and roads.\n" +
            "• You will dodge by <b>taking small steps</b>. Never run, never walk backwards blindly.\n" +
            "• Keep a firm grip on your phone; consider a wrist strap.\n" +
            "• Take a break every 10 minutes, or immediately if you feel dizzy or tired.\n" +
            "• Children should play with adult supervision.";

        private GameServices _s;
        private float _floorY;
        private bool _introSeen;
        private int _highestRankCleared = -1;
        private Portal _portal;
        private DungeonShell _dungeon;
        private WaveSpawner _spawner;
        private bool _pendingLevelUp;
        private bool _playerDied;
        private bool _resetRequested;
        private bool _statusOpen;
        private int _gateKills;
        private int _gateXp;
        private float _gateStart;
        private int _telegraphTutorials;
        private bool _firstHitShown;

        public GameStateMachine Fsm { get; } = new GameStateMachine();

        public void Init(GameServices services)
        {
            _s = services;
            _spawner = gameObject.AddComponent<WaveSpawner>();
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
            EventBus.Subscribe<MonsterKilledEvent>(OnMonsterKilled);
            EventBus.Subscribe<MonsterTelegraphEvent>(OnTelegraph);
            EventBus.Subscribe<MonsterHitEvent>(OnMonsterHit);
            EventBus.Subscribe<PlayerDiedEvent>(OnPlayerDied);
            EventBus.Subscribe<ProgressionChangedEvent>(OnProgressionChanged);
        }

        private void OnDisable()
        {
            EventBus.Unsubscribe<MonsterKilledEvent>(OnMonsterKilled);
            EventBus.Unsubscribe<MonsterTelegraphEvent>(OnTelegraph);
            EventBus.Unsubscribe<MonsterHitEvent>(OnMonsterHit);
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

            // ---------- REALITY BREAK (first run only): room distorts, shatters, player faints ----------
            if (!returning)
            {
                yield return new WaitForSecondsRealtime(2.5f); // a few quiet seconds of the normal room
                yield return _s.Break.Anomaly();
                yield return _s.Break.Shatter();
                yield return _s.Intro.Faint();
                _s.Break.Clear();
            }

            // ---------- DUNGEON: built around the real floor while the screen is black ----------
            if (_dungeon) Destroy(_dungeon.gameObject);
            var c = _s.Camera.transform.position;
            _dungeon = DungeonShell.Create(new Vector3(c.x, _floorY, c.z), _s.Content.materials.monsterBody,
                _s.Content.materials.monsterGlow, _s.Content.startingGate.portalColor);
            if (!returning) yield return _s.Intro.Reawaken(_s.KeepPostProcessing);

            // ---------- THE SYSTEM SPEAKS FOR THE FIRST TIME ----------
            _s.Audio.Play(Sfx.SystemChime);
            yield return _s.System.ShowAndWait("…You are awake. Good.");
            yield return _s.System.ShowAndWait(returning
                ? $"Welcome back, {_s.Progression.Title}. The Gates have not stopped."
                : "Player detected. You have been selected.\nYou are inside a Gate. Survive, and you may leave.");

            // ---------- GATE LOOP ----------
            while (true)
            {
                yield return RunGate(_s.Content.startingGate);
                if (_resetRequested)
                {
                    _s.Save.Delete();
                    PauseService.Reset();
                    var scene = SceneManager.GetActiveScene();
                    if (scene.buildIndex >= 0) SceneManager.LoadScene(scene.buildIndex);
                    else SceneManager.LoadScene(scene.name);
                    yield break;
                }
            }
        }

        /// <summary>Before the System awakens, instructions are plain quiet hints, not System messages.</summary>
        private void Say(bool systemAwake, string text, float seconds)
        {
            if (systemAwake) _s.System.Enqueue(text, seconds);
            else _s.Break.Hint(text);
        }

        private IEnumerator RunGate(GateRankDefinition gate)
        {
            // ---------- PORTAL OPEN ----------
            To(GameState.PortalOpen);
            _playerDied = false;
            _pendingLevelUp = false;
            _gateKills = 0;
            _gateXp = 0;
            _s.Player.RecalculateStats(true);

            if (_s.ArMode && _s.Placement.TryGetFloorHeight(out var latestFloor)) _floorY = latestFloor;
            var pose = _s.Placement.ComputePortalPose(_floorY, 2.6f) /* farther so it does not fill a portrait view */;
            if (_portal) Destroy(_portal.gameObject);
            _portal = Portal.Create(pose, gate.portalColor, _s.Content.materials, gate.portalHeight);
            if (_s.ArMode && _s.AnchorManager) _portal.gameObject.AddComponent<ARAnchor>();
            _s.Safety.SetPlayAreaCenter(_s.Camera.transform.position);
            _s.Placement.SetPlanesVisible(false);
            _s.Placement.SetPlaneDetection(false);

            _s.System.Enqueue("WARNING. A Gate is opening in your vicinity.", 2f);
            yield return _portal.Open(_s.Audio);
            yield return _s.System.ShowAndWait($"<b>{gate.displayName}</b>\n<color=#ff9a9a>{gate.dangerWarning}</color>", null, 3f);
            int total = gate.spawnSequence != null ? gate.spawnSequence.Length : 0;
            yield return _s.System.ShowAndWait(
                $"[QUEST] Survival Quest\nDefeat the intruders (0/{total}).\nFailure: death.", "ACCEPT");

            _s.Hud.SetVisible(true);
            _s.Hud.SetCombatHints(true);
            RefreshHud();
            PublishQuest(total);

            // ---------- COMBAT ----------
            To(GameState.Combat);
            _gateStart = Time.time;
            _s.Player.SetCombatEnabled(true);
            _spawner.Begin(gate, _portal, _s.Content.materials, _s.Player, _s.Camera, _floorY);
            _s.System.Enqueue("Tap to strike. Hold your finger on the screen to block.", 4f);

            while (true)
            {
                if (_playerDied) break;
                if (_pendingLevelUp && !_spawner.Finished) yield return LevelUpFlow(true);
                if (_spawner.Finished) break;
                yield return null;
            }
            _s.Player.SetCombatEnabled(false);

            if (!_playerDied && _pendingLevelUp) yield return LevelUpFlow(false);

            // ---------- RESULTS ----------
            To(GameState.Results);
            _spawner.Stop();
            bool cleared = !_playerDied;
            float seconds = Time.time - _gateStart;
            if (cleared)
            {
                if (_highestRankCleared < (int)gate.rank)
                {
                    _highestRankCleared = (int)gate.rank;
                    _s.Progression.Title = "Gate Survivor";
                    _s.System.Enqueue("Title acquired: <b>Gate Survivor</b>.", 2.5f);
                }
                _s.System.Enqueue("[QUEST COMPLETE] Survival Quest. Reward: survival.", 3f);
                yield return _portal.Close();
            }
            SaveNow();
            RefreshHud();

            string body = cleared
                ? $"Intruders defeated: {_gateKills}/{_spawner.Total}\nXP gained: {_gateXp}\nTime: {seconds:0}s\n\nLevel {_s.Progression.Level}  ·  {_s.Progression.Title}\n\nRest for a moment before entering again."
                : $"Your HP reached zero.\nIntruders defeated: {_gateKills}/{_spawner.Total}\n\nProgress is kept. Step back to your clear area and try again.";
            yield return _s.Prompt.Show(cleared ? "GATE CLEARED" : "YOU HAVE FALLEN", body, "ENTER AGAIN", "RESET PROGRESS");
            _resetRequested = _s.Prompt.LastResult == 1;
            _s.Hud.SetCombatHints(false);
        }

        private IEnumerator LevelUpFlow(bool returnToCombat)
        {
            _pendingLevelUp = false;
            To(GameState.LevelUp);
            _s.Player.SetCombatEnabled(false);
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
            if (returnToCombat)
            {
                To(GameState.Combat);
                _s.Player.SetCombatEnabled(true);
            }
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

        private void OnMonsterKilled(MonsterKilledEvent e)
        {
            _gateKills++;
            var kill = _s.Progression.RegisterKill();
            _s.System.Enqueue($"{e.DisplayName} eliminated. +{e.Xp} XP", 1.8f);

            if (kill.UnlockedPotionsAndSkillPoints)
            {
                _s.Inventory.Add(_s.Content.potion.id, _s.Content.player.potionsGrantedOnUnlock);
                _s.Audio.Play(Sfx.Unlock);
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "Inventory" });
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "Potions" });
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "SkillPoints" });
                _s.System.Enqueue("New functions unlocked:\n[Inventory]  [Recovery Potion x1]  [Skill Points]", 4f);
                _s.System.Enqueue("Tap POTION when your HP is low. It restores 40% of your max HP.", 3.5f);
            }

            int levels = _s.Progression.AddXp(e.Xp);
            _gateXp += e.Xp;
            if (levels > 0) _pendingLevelUp = true;

            PublishQuest(_spawner.Total);
            RefreshHud();
            SaveNow();
        }

        private void OnTelegraph(MonsterTelegraphEvent e)
        {
            _s.Audio.Play(Sfx.Telegraph);
            if (_telegraphTutorials < 2)
            {
                EventBus.Publish(new CenterFlashEvent("STEP ASIDE!", new Color(1f, 0.5f, 0.3f)));
                if (_telegraphTutorials == 0)
                    _s.System.Enqueue("It is charging. Take one step to the side before it strikes. Or hold to block.", 3.5f);
                _telegraphTutorials++;
            }
        }

        private void OnMonsterHit(MonsterHitEvent e)
        {
            if (_firstHitShown) return;
            _firstHitShown = true;
            _s.System.Enqueue("Good. Critical hits during its charge will stagger it.", 3f);
        }

        private void OnPlayerDied(PlayerDiedEvent e) => _playerDied = true;

        private void OnProgressionChanged(ProgressionChangedEvent e) => RefreshHud();

        private void PublishQuest(int total)
        {
            EventBus.Publish(new QuestUpdatedEvent
            {
                Title = "QUEST: Survival Quest",
                Objective = $"Defeat the intruders ({Mathf.Min(_gateKills, total)}/{total})"
            });
        }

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
