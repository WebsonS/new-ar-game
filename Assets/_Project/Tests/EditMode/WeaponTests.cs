using System.IO;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    public class WeaponTests
    {
        [Test]
        public void Key_RoundTrips_AndRejectsOtherItems()
        {
            var key = MergeRules.Key("hounds_fang", 2);
            Assert.IsTrue(MergeRules.TryParse(key, out var id, out int tier));
            Assert.AreEqual("hounds_fang", id);
            Assert.AreEqual(2, tier);
            Assert.IsFalse(MergeRules.TryParse("potion_recovery", out _, out _));
            Assert.IsFalse(MergeRules.TryParse("weapon:x:9", out _, out _)); // past MaxTier
            Assert.IsFalse(MergeRules.TryParse("weapon::1", out _, out _));
        }

        [Test]
        public void Bag_StacksPerWeaponAndTier()
        {
            var inv = new Inventory();
            inv.Add(MergeRules.Key("wickhook", 0));
            inv.Add(MergeRules.Key("wickhook", 0));
            inv.Add(MergeRules.Key("wickhook", 1));
            inv.Add(MergeRules.Key("hounds_fang", 0));
            inv.Add("potion_recovery", 3);
            var stacks = MergeRules.Stacks(inv);
            Assert.AreEqual(3, stacks.Count); // potions are not weapons
            Assert.AreEqual(MergeRules.Key("wickhook", 1), stacks[0]); // best first
            Assert.AreEqual(2, inv.Count(MergeRules.Key("wickhook", 0)));
        }

        [Test]
        public void Merge_FiveMakeOneOfTheNextTier_StopsAtMax()
        {
            var inv = new Inventory();
            var k0 = MergeRules.Key("anvil_knuckles", 0);
            inv.Add(k0, MergeRules.MergeCount - 1);
            Assert.IsFalse(MergeRules.CanMerge(inv, k0));
            Assert.IsNull(MergeRules.Merge(inv, k0));
            inv.Add(k0, 2);
            var up = MergeRules.Merge(inv, k0);
            Assert.AreEqual(MergeRules.Key("anvil_knuckles", 1), up);
            Assert.AreEqual(1, inv.Count(k0));
            Assert.AreEqual(1, inv.Count(up));

            var top = MergeRules.Key("anvil_knuckles", MergeRules.MaxTier);
            inv.Add(top, MergeRules.MergeCount);
            Assert.IsFalse(MergeRules.CanMerge(inv, top));
        }

        [Test]
        public void Bonus_GrowsPerTier()
        {
            Assert.AreEqual(4f, MergeRules.Bonus(4f, 0), 1e-5f);
            Assert.AreEqual(4f * (1f + MergeRules.BonusPerTier), MergeRules.Bonus(4f, 1), 1e-5f);
            Assert.Greater(MergeRules.Bonus(4f, MergeRules.MaxTier), MergeRules.Bonus(4f, MergeRules.MaxTier - 1));
        }

        [Test]
        public void Defaults_OneWeaponPerMonster()
        {
            foreach (var monster in new[] { "vesk", "skrag", "whelp", "shardling" })
            {
                var w = System.Array.Find(WeaponDefinition.Defaults(), d => d.monster == monster);
                Assert.IsNotNull(w, monster);
                Assert.Greater(w.baseDamageBonus, 0f);
                Assert.AreEqual(1f, w.dropChance);
            }
        }

        [Test]
        public void Save_RoundTrip_KeepsBagAndHeldWeapon_OldSavesLoad()
        {
            string dir = Path.Combine(Path.GetTempPath(), "monarkx_test_" + System.Guid.NewGuid().ToString("N"));
            var save = new SaveService(dir);
            try
            {
                var p = new PlayerProgression(StatBlock.Uniform(5), ProgressionRules.Default);
                var inv = new Inventory();
                var held = MergeRules.Key("hounds_fang", 1);
                inv.Add(MergeRules.Key("hounds_fang", 0), 3);
                inv.Add(held);
                save.Save(SaveData.FromRuntime(p, inv, true, -1, 0, null, held));

                var loaded = save.Load();
                Assert.AreEqual(held, loaded.equippedWeapon);
                var inv2 = new Inventory();
                loaded.ApplyTo(new PlayerProgression(StatBlock.Uniform(5), ProgressionRules.Default), inv2);
                Assert.AreEqual(3, inv2.Count(MergeRules.Key("hounds_fang", 0)));
                Assert.AreEqual(1, inv2.Count(held));

                var old = JsonUtility.FromJson<SaveData>("{\"version\":1,\"level\":3,\"inventory\":[{\"itemId\":\"potion_recovery\",\"count\":2}]}");
                Assert.IsTrue(string.IsNullOrEmpty(old.equippedWeapon)); // a save from before weapons: bare fists
                Assert.AreEqual(0, MergeRules.Stacks(InventoryOf(old)).Count);
            }
            finally
            {
                save.Delete();
                Directory.Delete(dir, true);
            }
        }

        private static Inventory InventoryOf(SaveData d)
        {
            var inv = new Inventory();
            d.ApplyTo(new PlayerProgression(StatBlock.Uniform(5), ProgressionRules.Default), inv);
            return inv;
        }

        [Test]
        public void Respawn_AfterTheTimer_OnlyWhenThePlayerIsFar()
        {
            Assert.IsFalse(MonsterRules.ShouldRespawn(MonsterRules.RespawnSeconds - 1f, 30f));
            Assert.IsFalse(MonsterRules.ShouldRespawn(MonsterRules.RespawnSeconds + 60f, MonsterRules.RespawnMinDistance - 1f));
            Assert.IsTrue(MonsterRules.ShouldRespawn(MonsterRules.RespawnSeconds, MonsterRules.RespawnMinDistance + 0.5f));
        }

        [TestCase(true)]
        [TestCase(false)]
        public void LootToast_CoversNoHud(bool portrait)
        {
            var c = portrait ? new Vector2(1080f, 1920f) : new Vector2(1920f, 1080f);
            var toast = ScreenLayout.LootToast(c);
            Assert.IsTrue(toast.xMin >= 0f && toast.yMin >= 0f && toast.xMax <= c.x && toast.yMax <= c.y);
            foreach (var r in new[]
                     {
                         ScreenLayout.StatusBlock(c), ScreenLayout.StatusButton(c), ScreenLayout.BagButton(c), ScreenLayout.Quest(c),
                         ScreenLayout.Compass(c), ScreenLayout.BossBar(c), ScreenLayout.Crosshair(c), ScreenLayout.CenterFlash(c),
                         ScreenLayout.BlockLabel(c), ScreenLayout.Hints(c), ScreenLayout.Potion(c), ScreenLayout.StickBase(c),
                         ScreenLayout.Message(c)
                     })
                Assert.IsFalse(toast.Overlaps(r), $"toast {toast} covers {r}");
            Assert.IsFalse(ScreenLayout.BagButton(c).Overlaps(ScreenLayout.StatusButton(c)));
            Assert.IsFalse(ScreenLayout.BagButton(c).Overlaps(ScreenLayout.StatusBlock(c)));
        }
    }
}
