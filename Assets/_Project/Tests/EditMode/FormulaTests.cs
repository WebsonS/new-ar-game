using MonarkX.Logic;
using NUnit.Framework;

namespace MonarkX.Tests
{
    public class DerivedStatsTests
    {
        [Test]
        public void StartingStats_MatchGddValues()
        {
            var d = DerivedStats.Compute(StatBlock.Uniform(5), 1);
            Assert.AreEqual(100, d.MaxHp);
            Assert.AreEqual(60, d.MaxMana);
            Assert.AreEqual(14, d.PhysicalPower);
            Assert.AreEqual(5, d.Defense);
            Assert.AreEqual(0.70f, d.AttackCooldown, 1e-4f);
            Assert.AreEqual(0.095f, d.CritChance, 1e-4f);
            Assert.AreEqual(1.55f, d.CritMultiplier, 1e-4f);
            Assert.AreEqual(0.45f, d.BlockReduction, 1e-4f);
            Assert.AreEqual(0.525f, d.DodgeDistance, 1e-4f);
            Assert.AreEqual(0.10f, d.TelegraphBonus, 1e-4f);
        }

        [Test]
        public void Level_AddsFiveHpPerLevel()
        {
            var d = DerivedStats.Compute(StatBlock.Uniform(5), 3);
            Assert.AreEqual(110, d.MaxHp);
        }

        [Test]
        public void Caps_AreRespected()
        {
            var d = DerivedStats.Compute(StatBlock.Uniform(200), 1);
            Assert.AreEqual(0.25f, d.AttackCooldown, 1e-4f);
            Assert.AreEqual(0.60f, d.CritChance, 1e-4f);
            Assert.AreEqual(0.80f, d.BlockReduction, 1e-4f);
            Assert.AreEqual(0.30f, d.DodgeDistance, 1e-4f);
            Assert.AreEqual(0.30f, d.TelegraphBonus, 1e-4f);
        }

        [Test]
        public void StatBlock_AddAndGet()
        {
            var s = StatBlock.Uniform(5).Add(StatType.Perception, 3);
            Assert.AreEqual(8, s.Get(StatType.Perception));
            Assert.AreEqual(28, s.Total);
        }
    }

    public class CombatMathTests
    {
        [Test]
        public void Mitigation_FollowsFormula()
        {
            Assert.AreEqual(1f, CombatMath.Mitigation(0), 1e-5f);
            Assert.AreEqual(0.5f, CombatMath.Mitigation(100), 1e-5f);
            Assert.AreEqual(1f, CombatMath.Mitigation(-10), 1e-5f);
        }

        [Test]
        public void Punch_AgainstShardling_Is14()
        {
            var input = DamageInput.Basic(14, 2);
            Assert.AreEqual(14, CombatMath.ComputeDamage(input)); // 14 * 100/102 = 13.73 → 14
        }

        [Test]
        public void Crit_And_Block_Apply()
        {
            var crit = DamageInput.Basic(20, 0);
            crit.IsCrit = true;
            crit.CritMultiplier = 1.5f;
            Assert.AreEqual(30, CombatMath.ComputeDamage(crit));

            var blocked = DamageInput.Basic(8, 5);
            blocked.Blocked = true;
            blocked.BlockReduction = 0.45f;
            Assert.AreEqual(4, CombatMath.ComputeDamage(blocked)); // 8 * 0.952 * 0.55 = 4.19 → 4
        }

        [Test]
        public void Damage_IsAtLeastOne()
        {
            var tiny = DamageInput.Basic(1, 10000);
            Assert.AreEqual(1, CombatMath.ComputeDamage(tiny));
        }

        [Test]
        public void Variance_MapsToRange()
        {
            Assert.AreEqual(0.9f, CombatMath.VarianceFromRoll(0), 1e-5f);
            Assert.AreEqual(1.1f, CombatMath.VarianceFromRoll(1), 1e-5f);
        }
    }

    public class XpMathTests
    {
        [TestCase(1, 100)]
        [TestCase(2, 266)]
        [TestCase(5, 994)]
        [TestCase(10, 2730)]
        [TestCase(20, 7555)]
        public void XpToNext_MatchesTable(int level, int expected)
        {
            Assert.AreEqual(expected, XpMath.XpToNext(level));
        }

        [Test]
        public void Cumulative_MatchesTable()
        {
            Assert.AreEqual(0, XpMath.CumulativeXpForLevel(1));
            Assert.AreEqual(9784, XpMath.CumulativeXpForLevel(10));
            Assert.AreEqual(57510, XpMath.CumulativeXpForLevel(20));
        }
    }
}
