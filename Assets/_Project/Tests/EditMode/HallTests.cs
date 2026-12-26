using System.Linq;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    public class HallTests
    {
        // ---------- aggro token ----------

        [Test]
        public void AggroToken_OnlyOneHolder()
        {
            var t = new AggroToken();
            Assert.IsTrue(t.IsFree);
            Assert.IsTrue(t.TryAcquire(1));
            Assert.IsTrue(t.TryAcquire(1));  // re-acquire by the holder is fine
            Assert.IsFalse(t.TryAcquire(2)); // others are refused while it is held
            t.Release(2);                    // only the holder can release
            Assert.IsTrue(t.IsHeldBy(1));
            t.Release(1);
            Assert.IsTrue(t.IsFree);
            Assert.IsTrue(t.TryAcquire(2));
        }

        [Test]
        public void ShouldAggro_ProximityOrPunch_OnlyWithToken()
        {
            Assert.IsTrue(MonsterRules.ShouldAggro(3.9f, false, true));
            Assert.IsFalse(MonsterRules.ShouldAggro(4.1f, false, true));
            Assert.IsTrue(MonsterRules.ShouldAggro(9f, true, true));   // punched from anywhere
            Assert.IsFalse(MonsterRules.ShouldAggro(1f, true, false)); // another monster holds the token
            Assert.IsTrue(MonsterRules.ShouldAggro(5.5f, false, true, 6f));
            Assert.IsFalse(MonsterRules.ShouldAggro(3f, false, true, 4f, inFront: false));  // behind it: unseen
            Assert.IsTrue(MonsterRules.ShouldAggro(1.5f, false, true, 4f, inFront: false)); // close enough to hear you
            Assert.IsFalse(MonsterRules.ShouldAggro(1f, false, true, 4f, true, calm: true)); // just out of a portal
            Assert.IsTrue(MonsterRules.ShouldAggro(1f, true, true, 4f, true, calm: true));   // a punch always wakes it
        }

        [Test]
        public void ShouldLeash_TooFarFromLairOrPlayer()
        {
            Assert.IsFalse(MonsterRules.ShouldLeash(9.9f, 2f));
            Assert.IsTrue(MonsterRules.ShouldLeash(10.1f, 2f));
            Assert.IsTrue(MonsterRules.ShouldLeash(3f, 10.5f));
            Assert.IsFalse(MonsterRules.ShouldLeash(10f, 10f)); // exactly at the edge still fights
        }

        // ---------- tier scaling ----------

        [Test]
        public void TierMultiplier_Is135PerClear()
        {
            Assert.AreEqual(1f, MonsterRules.TierMultiplier(0), 1e-5f);
            Assert.AreEqual(1.35f, MonsterRules.TierMultiplier(1), 1e-5f);
            Assert.AreEqual(1.8225f, MonsterRules.TierMultiplier(2), 1e-4f);
            Assert.AreEqual(1f, MonsterRules.TierMultiplier(-3), 1e-5f);
            Assert.AreEqual("I", MonsterRules.TierLabel(0));
            Assert.AreEqual("III", MonsterRules.TierLabel(2));
        }

        // ---------- move stick ----------

        [Test]
        public void Stick_DeadZoneAndRescale()
        {
            StickMath.Map(10f, 0f, 100f, 0.2f, out var x, out var y);
            Assert.AreEqual(0f, x);
            Assert.AreEqual(0f, y);

            StickMath.Map(60f, 0f, 100f, 0.2f, out x, out y); // halfway between dead zone and rim
            Assert.AreEqual(0.5f, x, 1e-5f);
            Assert.AreEqual(0f, y, 1e-5f);

            StickMath.Map(0f, 250f, 100f, 0.2f, out x, out y); // beyond the rim clamps to 1
            Assert.AreEqual(1f, y, 1e-5f);

            StickMath.Map(-30f, -40f, 50f, 0f, out x, out y); // direction kept, length 1
            Assert.AreEqual(-0.6f, x, 1e-5f);
            Assert.AreEqual(-0.8f, y, 1e-5f);
        }

        // ---------- loot ----------

        [Test]
        public void Loot_RollsChanceAndCount()
        {
            var table = new[]
            {
                new LootEntry { itemId = "a", chance = 1f, min = 1, max = 2 },
                new LootEntry { itemId = "b", chance = 0.1f },
            };
            var rolls = new[] { 0.99, 0.99, 0.5 }.GetEnumerator();
            var drops = LootTable.Roll(table, () => { rolls.MoveNext(); return (double)rolls.Current; });
            Assert.AreEqual(1, drops.Count);          // b's 0.5 roll misses its 10%
            Assert.AreEqual("a", drops[0].entry.itemId);
            Assert.AreEqual(2, drops[0].count);        // 0.99 → the top of 1..2
        }

        // ---------- data files from the art team ----------

        [Test]
        public void MiniJson_ParsesNestedData()
        {
            var o = MiniJson.Parse("{\"a\":[1, 2.5, -3e1], \"b\":{\"c\":\"x\\\"y\", \"d\":true, \"e\":null}}");
            Assert.IsNotNull(o);
            var a = MiniJson.Arr(o, "a");
            Assert.AreEqual(-30.0, (double)a[2], 1e-9);
            Assert.AreEqual("x\"y", MiniJson.Str(MiniJson.Obj(o, "b"), "c"));
            Assert.IsTrue(MiniJson.Bool(MiniJson.Obj(o, "b"), "d", false));
            Assert.IsNull(MiniJson.Parse("{\"a\":"));
            Assert.IsNull(MiniJson.Parse("{} trailing"));
        }

        [Test]
        public void AttackTimings_OverrideAndAddClips()
        {
            var table = new[]
            {
                new BossAttack { clip = "Bite", duration = 1f, maxRange = 1.2f, hits = new[] { new HitWindow(0.4f, 0.5f, 1.3f, HitZone.Arc(1.2f, -30f, 30f)) } },
            };
            const string json = "{\"clips\":{\"Idle\":{\"length\":2,\"loop\":true}," +
                                "\"Bite\":{\"length\":1.4,\"hits\":[[0.6,0.75]],\"range\":1.6}," +
                                "\"Howl\":{\"length\":2.2,\"hits\":[[1.0,1.3]],\"zone\":\"radial\",\"range\":2.5,\"blockOnly\":true}}}";
            var result = AttackTimings.Apply(table, json);

            Assert.AreEqual(2, result.Length); // Idle has no hits: not an attack
            var bite = result.First(a => a.clip == "Bite");
            Assert.AreEqual(1.4f, bite.duration, 1e-5f);
            Assert.AreEqual(0.6f, bite.hits[0].start, 1e-5f);
            Assert.AreEqual(1.3f, bite.hits[0].damageMultiplier, 1e-5f); // kept from the table
            Assert.AreEqual(HitShape.Arc, bite.hits[0].zone.shape);
            Assert.AreEqual(-30f, bite.hits[0].zone.arcFrom, 1e-5f);    // arc angles kept, radius from the file
            Assert.AreEqual(1.6f, bite.hits[0].zone.range, 1e-5f);
            Assert.AreEqual(0.4f, table[0].hits[0].start, 1e-5f);       // the source table is not modified

            var howl = result.First(a => a.clip == "Howl");
            Assert.AreEqual(HitShape.Radial, howl.hits[0].zone.shape);
            Assert.IsTrue(howl.hits[0].fullyBlockable);
            Assert.AreEqual(2.25f, howl.maxRange, 1e-5f);
        }

        [Test]
        public void HallLayout_ParsesCommonShapes_AndKeepsDefaults()
        {
            var l = HallLayout.Parse("{\"portal\":{\"position\":[0,0,5]},\"lairs\":[{\"center\":[-8,0,14]},[9,0,20]]," +
                                     "\"bounds\":{\"min\":[-12,0,-4],\"max\":[12,6,32]}}");
            Assert.AreEqual(new Vector3(0, 0, 5), l.Portal);
            Assert.AreEqual(2, l.Lairs.Count);
            Assert.AreEqual(new Vector3(9, 0, 20), l.Lairs[1]);
            Assert.AreEqual(new Vector3(12, 6, 32), l.BoundsMax);

            var d = HallLayout.Parse("not json");
            Assert.AreEqual(new Vector3(0, 0, 4.5f), d.Portal);
            Assert.AreEqual(3, d.Lairs.Count);
        }
    }
}
