using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    public class BossCombatTests
    {
        private static BossAttack A(string clip, float min, float max, float weight = 1f, bool phase2 = false) =>
            new BossAttack { clip = clip, minRange = min, maxRange = max, weight = weight, phase2Only = phase2 };

        // ---------- attack selection ----------

        [Test]
        public void PickAttack_NeverRepeatsTheLastAttack()
        {
            var attacks = new[] { A("SwipeR", 0, 2), A("SwipeL", 0, 2), A("Slam", 0, 2) };
            for (int last = 0; last < attacks.Length; last++)
            for (int i = 0; i < 100; i++)
                Assert.AreNotEqual(last, BossAi.PickAttack(attacks, 1.5f, false, last, i / 100.0));
        }

        [Test]
        public void PickAttack_OnlyCandidateIsLast_ReturnsMinusOne_UnlessRepeatAllowed()
        {
            var attacks = new[] { A("Lunge", 1.7f, 3.2f), A("SwipeR", 0f, 2.1f) };
            Assert.AreEqual(-1, BossAi.PickAttack(attacks, 3f, false, 0, 0.5));
            Assert.AreEqual(0, BossAi.PickAttack(attacks, 3f, false, 0, 0.5, allowRepeat: true));
        }

        [Test]
        public void PickAttack_FiltersByRangeAndPhase()
        {
            var attacks = new[] { A("SwipeR", 0, 2.1f), A("Lunge", 1.7f, 3.2f), A("ShardBurst", 0, 2.4f, 1, true) };
            Assert.AreEqual(1, BossAi.PickAttack(attacks, 3.0f, true, -1, 0.0));     // only Lunge reaches 3 m
            for (int i = 0; i < 50; i++)
                Assert.AreNotEqual(2, BossAi.PickAttack(attacks, 1.0f, false, -1, i / 50.0)); // burst is phase 2 only
            Assert.AreEqual(-1, BossAi.PickAttack(attacks, 5f, true, -1, 0.3));     // nothing reaches 5 m
        }

        [Test]
        public void PickAttack_RespectsWeights()
        {
            var attacks = new[] { A("Heavy", 0, 2, 3f), A("Light", 0, 2, 1f) };
            int heavy = 0;
            for (int i = 0; i < 1000; i++)
                if (BossAi.PickAttack(attacks, 1f, false, -1, (i + 0.5) / 1000.0) == 0) heavy++;
            Assert.AreEqual(750, heavy, 2);
        }

        [Test]
        public void DefaultShardmaw_PhaseOneHasNoComboOrBurst_AndBurstMustBeBlocked()
        {
            var attacks = BossDefinition.DefaultAttacks();
            foreach (var a in attacks)
            {
                if (a.clip == "Combo3" || a.clip == "ShardBurst") Assert.IsTrue(a.phase2Only, a.clip);
                Assert.AreEqual(a.clip == "ShardBurst", a.AnyFullyBlockable, a.clip);
                foreach (var h in a.hits) Assert.Less(h.end, a.duration, a.clip);
            }
        }

        // ---------- poise / stagger ----------

        [Test]
        public void Poise_BreaksAfterFourPunchesAtStartingStrength()
        {
            var poise = new PoiseMeter(60f, 12f, 1.5f);
            float dmg = PoiseMeter.PunchPoiseDamage(14); // STR 5 → PhysicalPower 14 → 15.6 poise per punch
            Assert.IsFalse(poise.Damage(dmg, false));
            Assert.IsFalse(poise.Damage(dmg, false));
            Assert.IsFalse(poise.Damage(dmg, false));
            Assert.IsTrue(poise.Damage(dmg, false));
        }

        [Test]
        public void Poise_HyperArmourHoldsAtOne_ThenBreaksOnTheNextHit()
        {
            var poise = new PoiseMeter(30f, 12f, 1.5f);
            Assert.IsFalse(poise.Damage(100f, true));
            Assert.AreEqual(1f, poise.Current, 1e-4f);
            Assert.IsTrue(poise.Damage(5f, false));
        }

        [Test]
        public void Poise_RegeneratesOnlyAfterTheDelay()
        {
            var poise = new PoiseMeter(60f, 10f, 1.5f);
            poise.Damage(30f, false);
            poise.Tick(1.0f);
            Assert.AreEqual(30f, poise.Current, 1e-4f);
            poise.Tick(0.5f); // reaches the delay this frame and starts regenerating
            poise.Tick(1.0f);
            Assert.Greater(poise.Current, 39f);
            poise.Refill();
            Assert.AreEqual(60f, poise.Current, 1e-4f);
        }

        // ---------- stamina ----------

        [Test]
        public void Stamina_PunchesUntilEmpty_ThenBlocked()
        {
            var st = new StaminaMeter(100f, 25f, 0.6f);
            int punches = 0;
            while (st.TrySpend(12f)) punches++;
            Assert.AreEqual(9, punches); // 8 full punches, the 9th dips to 0
            Assert.IsFalse(st.CanAct);
        }

        [Test]
        public void Stamina_RegeneratesAfterDelayAt25PerSecond()
        {
            var st = new StaminaMeter(100f, 25f, 0.6f);
            st.TrySpend(50f);
            st.Tick(0.5f);
            Assert.AreEqual(50f, st.Current, 1e-4f);
            st.Tick(0.15f); // passes the 0.6 s delay: regenerates for this frame (3.75)
            st.Tick(1.0f);
            Assert.AreEqual(78.75f, st.Current, 0.01f);
        }

        [Test]
        public void Stamina_GuardBreaksWhenTheBlockCostsTooMuch()
        {
            var st = new StaminaMeter(100f, 25f, 0.6f);
            float cost = StaminaMeter.BlockCost(21f, 0.45f, 2f); // a Swipe at Vitality 5
            Assert.AreEqual(23.1f, cost, 0.01f);
            Assert.IsTrue(st.AbsorbBlock(cost));
            Assert.IsTrue(st.AbsorbBlock(cost));
            Assert.IsTrue(st.AbsorbBlock(cost));
            Assert.IsTrue(st.AbsorbBlock(cost));
            Assert.IsFalse(st.AbsorbBlock(cost)); // fifth blocked swipe breaks the guard
            Assert.AreEqual(0f, st.Current);
        }

        [Test]
        public void UnansweredHits_KillALevelOnePlayerInAboutFive()
        {
            int hp = 100; // Level 1, Vitality 5
            int hits = 0;
            while (hp > 0)
            {
                hp -= CombatMath.ComputeDamage(DamageInput.Basic(22f, 5));
                hits++;
            }
            Assert.AreEqual(5, hits);
        }

        // ---------- hit zones ----------

        [Test]
        public void SwipeR_HitsFrontAndBossRight_MissesBossLeft()
        {
            var z = BossDefinition.DefaultAttacks()[0].hits[0].zone; // SwipeR
            Assert.IsTrue(z.Contains(0f, 2.7f));    // straight ahead
            Assert.IsTrue(z.Contains(1.2f, 1.2f));  // boss's right
            Assert.IsFalse(z.Contains(-0.6f, 1.8f)); // one step to the boss's left
            Assert.IsFalse(z.Contains(0f, 3.0f));   // stepped back out of reach (the remade body is longer)
        }

        [Test]
        public void SlamBox_And_LungeLine()
        {
            var box = HitZone.Box(2.3f, 1.2f);
            Assert.IsTrue(box.Contains(0.5f, 2f));
            Assert.IsFalse(box.Contains(0.7f, 1f));
            Assert.IsFalse(box.Contains(0f, -0.2f));
            var line = HitZone.Line(3f, 0.9f);
            Assert.IsTrue(line.Contains(0.3f, 2.9f));
            Assert.IsFalse(line.Contains(0.5f, 1.5f)); // a half-metre side step clears it
        }

        [Test]
        public void ShardBurst_CannotBeSteppedOutOfInsideTheArena()
        {
            var burst = HitZone.Radial(2.8f);
            // boss within 1.9 m of the centre, player within 1.3 m (the boundary): at most 3.2 m apart, nearly always < 2.8
            Assert.IsTrue(burst.Contains(-1.5f, -2.2f));
            Assert.IsTrue(burst.Contains(2.0f, 1.5f));
            Assert.IsFalse(burst.Contains(2.5f, 2.5f));
        }

        [Test]
        public void ToLocal_RotatesIntoBossSpace()
        {
            // Boss at (1, 1) facing world +X: a point at world (1, 0) is on the boss's right, (2, 1) is in front.
            HitZone.ToLocal(1f, 1f, 1f, 0f, 1f, 0f, out var x, out var z);
            Assert.AreEqual(1f, x, 1e-4f);
            Assert.AreEqual(0f, z, 1e-4f);
            HitZone.ToLocal(1f, 1f, 2f, 0f, 2f, 1f, out x, out z); // forward need not be normalised
            Assert.AreEqual(0f, x, 1e-4f);
            Assert.AreEqual(1f, z, 1e-4f);
        }

        [Test]
        public void ToLocal_MatchesUnityTransformConvention()
        {
            var rot = Quaternion.Euler(0f, 37f, 0f);
            var fwd = rot * Vector3.forward;
            var world = new Vector3(0.4f, 0f, 1.3f);
            var expected = Quaternion.Inverse(rot) * world;
            HitZone.ToLocal(0f, 0f, fwd.x, fwd.z, world.x, world.z, out var x, out var z);
            Assert.AreEqual(expected.x, x, 1e-4f);
            Assert.AreEqual(expected.z, z, 1e-4f);
        }

        // ---------- flow ----------

        [Test]
        public void BossKill_UnlocksPotionsAtOnce_AndReachesLevelTwo()
        {
            var p = new PlayerProgression(StatBlock.Uniform(5), ProgressionRules.Default);
            p.RegisterKill();
            Assert.IsTrue(p.UnlockPotionsAndSkillPoints());
            Assert.IsFalse(p.UnlockPotionsAndSkillPoints());
            Assert.AreEqual(1, p.AddXp(XpMath.MonsterXp(100, 1f)));
            Assert.AreEqual(2, p.Level);
            Assert.AreEqual(2, p.SkillPoints); // +1 on unlock, +1 on level up
        }

        [Test]
        public void StateMachine_HallBossLoop()
        {
            var fsm = new GameStateMachine();
            foreach (var s in new[] { GameState.Safety, GameState.PlaneScan, GameState.Intro, GameState.Explore,
                         GameState.Combat, GameState.Results, GameState.Explore,                       // fell to the boss
                         GameState.Combat, GameState.LevelUp, GameState.Results, GameState.Explore,    // cleared it
                         GameState.LevelUp, GameState.Explore,                                        // monster kill level-up
                         GameState.Results, GameState.Explore, GameState.Combat })                    // fell in the hall
                Assert.IsTrue(fsm.TryTransition(s), s.ToString());
        }
    }
}
