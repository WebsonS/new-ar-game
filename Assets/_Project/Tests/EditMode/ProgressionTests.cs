using System.IO;
using MonarkX.Core;
using MonarkX.Logic;
using NUnit.Framework;

namespace MonarkX.Tests
{
    public class ProgressionTests
    {
        private static PlayerProgression NewPlayer() =>
            new PlayerProgression(StatBlock.Uniform(5), ProgressionRules.Default);

        [Test]
        public void SliceFlow_ThreeKills_UnlockOnSecond_LevelOnThird()
        {
            var p = NewPlayer();
            var k1 = p.RegisterKill();
            Assert.IsFalse(k1.UnlockedPotionsAndSkillPoints);
            Assert.AreEqual(0, p.AddXp(40));

            var k2 = p.RegisterKill();
            Assert.IsTrue(k2.UnlockedPotionsAndSkillPoints);
            Assert.IsTrue(p.PotionsUnlocked);
            Assert.AreEqual(1, p.SkillPoints);
            Assert.AreEqual(0, p.AddXp(40));

            var k3 = p.RegisterKill();
            Assert.IsFalse(k3.UnlockedPotionsAndSkillPoints);
            Assert.AreEqual(1, p.AddXp(40));
            Assert.AreEqual(2, p.Level);
            Assert.AreEqual(20, p.Xp);
            Assert.AreEqual(3, p.UnspentStatPoints);
            Assert.AreEqual(2, p.SkillPoints); // +1 per level after unlock
        }

        [Test]
        public void AddXp_CanGainMultipleLevels()
        {
            var p = NewPlayer();
            Assert.AreEqual(2, p.AddXp(100 + 266));
            Assert.AreEqual(3, p.Level);
            Assert.AreEqual(6, p.UnspentStatPoints);
        }

        [Test]
        public void ApplyAllocation_SpendsPoints_AndRejectsOverspend()
        {
            var p = NewPlayer();
            p.AddXp(100);
            Assert.IsFalse(p.ApplyAllocation(new StatBlock(4, 0, 0, 0, 0)));
            Assert.IsTrue(p.ApplyAllocation(new StatBlock(2, 0, 1, 0, 0)));
            Assert.AreEqual(7, p.Stats.strength);
            Assert.AreEqual(6, p.Stats.vitality);
            Assert.AreEqual(0, p.UnspentStatPoints);
            Assert.IsFalse(p.ApplyAllocation(new StatBlock(-1, 0, 0, 0, 0)));
        }

        [Test]
        public void StateMachine_FollowsSliceOrder()
        {
            var fsm = new GameStateMachine();
            Assert.IsFalse(fsm.TryTransition(GameState.Combat));
            foreach (var s in new[] { GameState.Intro, GameState.PlaneScan, GameState.Safety, GameState.PortalOpen,
                         GameState.Combat, GameState.LevelUp, GameState.Results, GameState.PortalOpen })
                Assert.IsTrue(fsm.TryTransition(s), $"→ {s}");
            Assert.IsFalse(fsm.TryTransition(GameState.Intro));
        }

        [Test]
        public void Save_RoundTrip()
        {
            string dir = Path.Combine(Path.GetTempPath(), "monarkx_test_" + System.Guid.NewGuid().ToString("N"));
            var save = new SaveService(dir);
            try
            {
                var p = NewPlayer();
                var inv = new Inventory();
                p.RegisterKill();
                p.RegisterKill();
                p.AddXp(150);
                inv.Add("potion_recovery", 2);
                save.Save(SaveData.FromRuntime(p, inv, true, 0));

                var loaded = save.Load();
                Assert.IsNotNull(loaded);
                Assert.AreEqual(SaveService.CurrentVersion, loaded.version);

                var p2 = NewPlayer();
                var inv2 = new Inventory();
                loaded.ApplyTo(p2, inv2);
                Assert.AreEqual(2, p2.Level);
                Assert.AreEqual(50, p2.Xp);
                Assert.IsTrue(p2.PotionsUnlocked);
                Assert.AreEqual(2, inv2.Count("potion_recovery"));
                Assert.IsTrue(loaded.introSeen);
            }
            finally
            {
                save.Delete();
                Directory.Delete(dir, true);
            }
        }
    }
}
