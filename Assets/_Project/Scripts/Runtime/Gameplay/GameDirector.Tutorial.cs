using System.Collections;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using MonarkX.UI;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// First-run tutorial in the hall's start area (docs/01_GDD.md §4.1): one thing at a time, learned by doing it, a big
    /// animated icon and at most six words per step, an arrow from the card to the real control (which throbs), a big
    /// check when it is done. Move (stick) → look (drag) → ATTACK a training crystal 3× → hold BLOCK against a slow shard →
    /// DODGE out of a red slam marker → drink a potion (this also unlocks potions and skill points) → "beat monsters, get
    /// their weapons" (the portal is the player's choice). Nothing here can hurt the player.
    /// </summary>
    public partial class GameDirector
    {
        private static readonly Color TutorialBlue = new Color(0.4f, 0.8f, 1f) * 2.5f;
        private static readonly Color TutorialRed = new Color(1f, 0.25f, 0.15f);

        private bool _skipStep;

        private IEnumerator RunTutorial()
        {
            var m = new TutorialMachine();
            bool touch = Application.isMobilePlatform;
            _s.Tutorial.SkipPressed += SkipStep;
            To(GameState.Explore);
            _s.Hud.SetVisible(true);
            _s.Hud.SetCombatHints(true);
            _s.Hud.Map.SetShown(false);
            _s.Locomotion.StickEnabled = true;
            _s.Hud.Stick.SetVisible(true);
            _s.Player.SetCombatEnabled(true);
            PublishQuest("TRAINING", "Do what the card says");

            while (!m.IsDone)
            {
                var step = m.Step;
                _skipStep = false;
                var control = TutorialControl(step);
                _s.Hud.Pulse(control);
                _s.Tutorial.Show(step, TutorialMachine.Words(step, touch),
                    control == HudControl.None ? (Vector2?)null : _s.Hud.ControlCentre(control));
                switch (step)
                {
                    case TutorialStep.Move: yield return TutMove(m); break;
                    case TutorialStep.Look: yield return TutLook(m); break;
                    case TutorialStep.Punch: yield return TutPunch(m); break;
                    case TutorialStep.Block: yield return TutBlock(m); break;
                    case TutorialStep.Dodge: yield return TutDodge(m); break;
                    case TutorialStep.Potion: yield return TutPotion(m); break;
                    case TutorialStep.Goal: yield return TutGoal(m); break;
                }
                if (m.Step == step) // skipped
                    while (m.Step == step) m.Report(step);
                _s.Audio.Play(Sfx.SystemChime, 0.8f);
                yield return _s.Tutorial.Check();
            }
            _s.Hud.Pulse(HudControl.None);
            _s.Tutorial.Hide();
            _s.Tutorial.SkipPressed -= SkipStep;
        }

        private static HudControl TutorialControl(TutorialStep step) => step switch
        {
            TutorialStep.Move => HudControl.Stick,
            TutorialStep.Look => HudControl.Look,
            TutorialStep.Punch => HudControl.Attack,
            TutorialStep.Block => HudControl.Block,
            TutorialStep.Dodge => HudControl.Dodge,
            TutorialStep.Potion => HudControl.Potion,
            _ => HudControl.None
        };

        private void SkipStep() => _skipStep = true;

        private Vector3 PlayerFloor()
        {
            var p = PlayerTarget.Position(_s.Camera);
            return new Vector3(p.x, _hall.FloorY, p.z);
        }

        private Vector3 PlayerFacing()
        {
            var f = Vector3.ProjectOnPlane(_s.Camera.transform.forward, Vector3.up);
            if (f.sqrMagnitude < 0.001f) f = _hall.transform.forward;
            return f.normalized;
        }

        /// <summary>Walk to a glowing marker 4 m ahead.</summary>
        private IEnumerator TutMove(TutorialMachine m)
        {
            var spot = _hall.Slide(PlayerFloor(), PlayerFloor() + _hall.transform.forward * 4f, 0.5f);
            var marker = FloorMarker("MoveMarker", spot, 0.7f, TutorialBlue, true);
            while (m.Step == TutorialStep.Move && !_skipStep)
            {
                if (Flat(PlayerFloor() - spot).magnitude < 0.9f) m.Report(TutorialStep.Move);
                yield return null;
            }
            Destroy(marker);
        }

        /// <summary>Drag the screen (or the mouse) a good way around.</summary>
        private IEnumerator TutLook(TutorialMachine m)
        {
            float turned = 0f;
            var last = PlayerFacing();
            while (m.Step == TutorialStep.Look && !_skipStep)
            {
                var f = PlayerFacing();
                turned += Vector3.Angle(last, f);
                last = f;
                if (turned >= 120f) m.Report(TutorialStep.Look);
                yield return null;
            }
        }

        /// <summary>Punch a training crystal three times.</summary>
        private IEnumerator TutPunch(TutorialMachine m)
        {
            var pos = _hall.Slide(PlayerFloor(), PlayerFloor() + PlayerFacing() * 1.6f, 0.5f);
            var dummy = TrainingDummy.Create(_hall.MonsterRoot, pos, PlayerFloor() - pos, _s.Content.materials, TutorialBlue);
            int seen = 0;
            _s.Tutorial.SetProgress(0, TutorialMachine.Needed(TutorialStep.Punch));
            while (m.Step == TutorialStep.Punch && !_skipStep)
            {
                while (seen < dummy.Hits)
                {
                    seen++;
                    m.Report(TutorialStep.Punch);
                    _s.Tutorial.SetProgress(m.Step == TutorialStep.Punch ? m.Count : 3, 3);
                }
                yield return null;
            }
            yield return new WaitForSeconds(0.3f);
            Destroy(dummy.gameObject);
        }

        /// <summary>A crystal throws a slow shard at you: be holding block when it arrives. No damage either way.</summary>
        private IEnumerator TutBlock(TutorialMachine m)
        {
            var from = _hall.Slide(PlayerFloor(), PlayerFloor() + PlayerFacing() * 4f, 0.5f);
            var thrower = TrainingDummy.Create(_hall.MonsterRoot, from, PlayerFloor() - from, _s.Content.materials, TutorialBlue);
            var shardMat = new Material(_s.Content.materials.monsterGlow);
            MaterialLibrary.SetColor(shardMat, TutorialBlue);
            MaterialLibrary.SetEmission(shardMat, TutorialBlue);
            while (m.Step == TutorialStep.Block && !_skipStep)
            {
                yield return new WaitForSeconds(1f);
                var shard = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(shard.GetComponent<Collider>());
                shard.GetComponent<Renderer>().sharedMaterial = shardMat;
                shard.transform.localScale = new Vector3(0.12f, 0.12f, 0.35f);
                shard.transform.position = thrower.transform.position + Vector3.up * 1.4f;
                _s.Audio.Play(Sfx.Telegraph, 0.6f);
                bool warned = false;
                while (!_skipStep)
                {
                    var target = _s.Camera.transform.position - Vector3.up * 0.25f;
                    var to = target - shard.transform.position;
                    if (to.magnitude < 0.35f) break;
                    if (!warned && to.magnitude < 2f)
                    {
                        warned = true;
                        EventBus.Publish(new CenterFlashEvent("HOLD BLOCK!", new Color(0.5f, 0.85f, 1f)));
                    }
                    shard.transform.rotation = Quaternion.LookRotation(to);
                    shard.transform.position += to.normalized * Mathf.Min(to.magnitude, 1.8f * Time.deltaTime);
                    yield return null;
                }
                Destroy(shard);
                if (_skipStep) break;
                if (_s.Player.IsBlocking)
                {
                    _s.Audio.Play(Sfx.Block);
                    EventBus.Publish(new CenterFlashEvent("BLOCKED!", new Color(0.5f, 0.85f, 1f)));
                    m.Report(TutorialStep.Block);
                }
                else EventBus.Publish(new CenterFlashEvent("TRY AGAIN: HOLD BLOCK", Color.white));
            }
            Destroy(thrower.gameObject);
            Destroy(shardMat);
        }

        /// <summary>A red circle appears under you; a slow slam follows. Be out of it when it lands (DODGE, or walk). No damage.</summary>
        private IEnumerator TutDodge(TutorialMachine m)
        {
            const float radius = 1.0f, warn = 2.5f;
            while (m.Step == TutorialStep.Dodge && !_skipStep)
            {
                yield return new WaitForSeconds(0.8f);
                var centre = PlayerFloor();
                var marker = FloorMarker("SlamMarker", centre, radius, TutorialRed, false);
                var r = marker.GetComponent<Renderer>();
                EventBus.Publish(new CenterFlashEvent("DODGE!", new Color(1f, 0.5f, 0.3f)));
                _s.Audio.Play(Sfx.Telegraph, 0.8f);
                float t = 0f;
                while (t < warn && !_skipStep)
                {
                    t += Time.deltaTime;
                    if (r) MaterialLibrary.SetColor(r.sharedMaterial, new Color(1f, 0.2f, 0.12f, 0.25f + 0.5f * t / warn));
                    yield return null;
                }
                Destroy(marker);
                if (_skipStep) break;
                _s.Audio.Play(Sfx.Slam);
                bool safe = Flat(PlayerFloor() - centre).magnitude > radius;
                HitMarker.Spawn(centre + Vector3.up * 0.1f, new Color(1f, 0.4f, 0.2f, 0.7f), 0.4f, radius * 2.2f, 0.4f);
                if (safe)
                {
                    _s.Player.NotifyDodged();
                    m.Report(TutorialStep.Dodge);
                }
                else EventBus.Publish(new CenterFlashEvent("TRY AGAIN: DODGE", Color.white));
            }
        }

        /// <summary>A scratch, then the POTION button (throbbing) until it is pressed. Unlocks potions and skill points.</summary>
        private IEnumerator TutPotion(TutorialMachine m)
        {
            if (_s.Progression.UnlockPotionsAndSkillPoints())
            {
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "Potions" });
                EventBus.Publish(new FeatureUnlockedEvent { Feature = "SkillPoints" });
            }
            int potionsNeeded = 1 + _s.Content.player.potionsGrantedOnUnlock; // one to drink now, the usual stock to keep
            int have = _s.Inventory.Count(_s.Content.potion.id);
            if (have < potionsNeeded) _s.Inventory.Add(_s.Content.potion.id, potionsNeeded - have);
            _s.Player.SetHpFraction(0.6f);
            RefreshHud();
            bool drank = false;
            void OnDrank() => drank = true;
            _s.Player.PotionUsed += OnDrank;
            while (!drank && !_skipStep) yield return null;
            _s.Player.PotionUsed -= OnDrank;
            if (drank) m.Report(TutorialStep.Potion);
            _s.Player.RecalculateStats(true);
            RefreshHud();
        }

        /// <summary>The plan: train on the hall's monsters and collect their weapons. Done after a few steps or seconds.</summary>
        private IEnumerator TutGoal(TutorialMachine m)
        {
            TrainQuest();
            var start = PlayerFloor();
            float until = Time.time + 6f;
            while (m.Step == TutorialStep.Goal && !_skipStep)
            {
                if (Time.time > until || Flat(PlayerFloor() - start).magnitude > 3f) m.Report(TutorialStep.Goal);
                yield return null;
            }
        }

        /// <summary>A flat glowing disc on the hall floor (optionally with a light so it is easy to find).</summary>
        private GameObject FloorMarker(string name, Vector3 floorPos, float radius, Color color, bool light)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_hall.MonsterRoot, false);
            go.transform.position = floorPos + Vector3.up * 0.02f;
            go.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
            var mesh = ProceduralMeshes.Disc(radius, 40);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            var mat = MaterialLibrary.CreateTransparent("MX_" + name, new Color(color.r, color.g, color.b, 0.55f));
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            var owner = go.AddComponent<DestroyMaterialOnDestroy>();
            owner.Material = mat;
            owner.Mesh = mesh;
            if (light)
            {
                var l = new GameObject("Light").AddComponent<Light>();
                l.transform.SetParent(go.transform, false);
                l.transform.position = floorPos + Vector3.up * 1.5f;
                l.type = LightType.Point;
                l.color = new Color(0.5f, 0.85f, 1f);
                l.range = 4f;
                l.intensity = 2f;
                l.shadows = LightShadows.None;
            }
            return go;
        }

        private static Vector3 Flat(Vector3 v)
        {
            v.y = 0f;
            return v;
        }
    }

    /// <summary>Destroys a runtime material and mesh together with the object that uses them.</summary>
    public class DestroyMaterialOnDestroy : MonoBehaviour
    {
        public Material Material;
        public Mesh Mesh;
        private void OnDestroy()
        {
            if (Material) Destroy(Material);
            if (Mesh) Destroy(Mesh);
        }
    }
}
