using System;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    /// <summary>Boss territory, Souls movement, body scale, punch reach, swipe gating, the tutorial and the HUD layout.</summary>
    public class PlayTests
    {
        // ---------- boss territory ----------

        [Test]
        public void Territory_EngagesWhenCloseOrHit_LeashesWhenFar()
        {
            Assert.IsFalse(TerritoryRules.ShouldEngage(8.1f, false));
            Assert.IsTrue(TerritoryRules.ShouldEngage(8f, false));
            Assert.IsTrue(TerritoryRules.ShouldEngage(25f, true)); // a hit from anywhere wakes it
            Assert.IsFalse(TerritoryRules.ShouldLeash(18f));
            Assert.IsTrue(TerritoryRules.ShouldLeash(18.1f));
        }

        [Test]
        public void Territory_RegenIsSlowAndCapped()
        {
            Assert.AreEqual(130f, TerritoryRules.Regen(100f, 1000, 1f), 1e-3f); // 3% per second
            Assert.AreEqual(1000f, TerritoryRules.Regen(995f, 1000, 1f), 1e-3f);
        }

        // ---------- Souls movement ----------

        [Test]
        public void Souls_RunWalkHoldBackStep_NeverSideways()
        {
            Assert.AreEqual(SoulsMove.Run, SoulsRules.Decide(6f, 1.5f, 2.5f));
            Assert.AreEqual(SoulsMove.Walk, SoulsRules.Decide(3.5f, 1.5f, 2.5f));
            Assert.AreEqual(SoulsMove.Hold, SoulsRules.Decide(2f, 1.5f, 2.5f));
            Assert.AreEqual(SoulsMove.Hold, SoulsRules.Decide(1.3f, 1.5f, 2.5f)); // a bit close still holds and strikes
            Assert.AreEqual(SoulsMove.BackStep, SoulsRules.Decide(1.0f, 1.5f, 2.5f));
            Assert.AreEqual(4, Enum.GetNames(typeof(SoulsMove)).Length); // no strafe / circle option exists
        }

        // ---------- body scale ----------

        [Test]
        public void BodyScale_MonstersAtEyeLevel_BossesThreeMetresPlus()
        {
            Assert.AreEqual(1.6f, BodyScale.MonsterHeight(0.69f), 1e-5f); // Whelp
            Assert.AreEqual(1.6f, BodyScale.MonsterHeight(0.9f), 1e-5f);  // Vesk
            Assert.AreEqual(2f, BodyScale.MonsterHeight(2f), 1e-5f);
            Assert.AreEqual(3.24f, BodyScale.BossHeight(2.7f), 1e-4f);     // Hask
            Assert.AreEqual(3.12f, BodyScale.BossHeight(2.6f), 1e-4f);     // Shardmaw
            Assert.AreEqual(3f, BodyScale.BossHeight(1f), 1e-5f);
            Assert.AreEqual(3.5f, BodyScale.BossHeight(5f), 1e-5f);
        }

        [Test]
        public void BodyScale_ScalesReachWithoutTouchingTheSource()
        {
            var src = new[]
            {
                new BossAttack { clip = "Bite", minRange = 0.5f, maxRange = 1f, lungeDistance = 0.4f, rootMotion = new[] { 0f, 0.2f },
                    hits = new[] { new HitWindow(0.4f, 0.5f, 1f, HitZone.Box(1f, 0.6f)) } },
            };
            var scaled = BodyScale.Scale(src, 2f);
            Assert.AreEqual(2f, scaled[0].maxRange, 1e-5f);
            Assert.AreEqual(1f, scaled[0].minRange, 1e-5f);
            Assert.AreEqual(0.8f, scaled[0].lungeDistance, 1e-5f);
            Assert.AreEqual(0.4f, scaled[0].rootMotion[1], 1e-5f);
            Assert.AreEqual(2f, scaled[0].hits[0].zone.range, 1e-5f);
            Assert.AreEqual(1.2f, scaled[0].hits[0].zone.width, 1e-5f);
            Assert.AreEqual(0.4f, scaled[0].hits[0].start, 1e-5f); // timings unchanged
            Assert.AreEqual(1f, src[0].maxRange, 1e-5f);           // source untouched
            Assert.AreEqual(1f, src[0].hits[0].zone.range, 1e-5f);
            Assert.AreEqual(0.2f, src[0].rootMotion[1], 1e-5f);
        }

        // ---------- punch reach ----------

        [Test]
        public void Punch_MeasuredToTheBodyNotItsCentre()
        {
            // a long body: 1 m wide, 3 m deep around its root
            float d = PunchMath.DistanceToRect(0f, 2.5f, -0.5f, 0.5f, -1.5f, 1.5f, out var cx, out var cz);
            Assert.AreEqual(1f, d, 1e-5f); // 1 m from its nose although 2.5 m from its root
            Assert.AreEqual(1.5f, cz, 1e-5f);
            Assert.AreEqual(0f, PunchMath.DistanceToRect(0.2f, 0.3f, -0.5f, 0.5f, -1.5f, 1.5f, out _, out _), 1e-5f);
            Assert.IsTrue(PunchMath.Aimed(1f, 30f, 80f, 40f));  // facing its flank counts
            Assert.IsFalse(PunchMath.Aimed(1f, 60f, 70f, 40f)); // looking away does not
            Assert.IsTrue(PunchMath.Aimed(0.2f, 120f, 120f, 40f)); // touching it always lands
        }

        // ---------- swipe gating ----------

        [Test]
        public void Swipe_OnlyDeliberateFlicksOnTheRight()
        {
            const float w = 1080f, dpi = 400f;
            Assert.IsTrue(SwipeGate.IsSkillSwipe(true, false, 800f, w, 300f, dpi, 0.2f));
            Assert.IsFalse(SwipeGate.IsSkillSwipe(true, false, 300f, w, 300f, dpi, 0.2f)); // left half: the stick side
            Assert.IsFalse(SwipeGate.IsSkillSwipe(true, true, 800f, w, 300f, dpi, 0.2f));  // thumb on the stick
            Assert.IsFalse(SwipeGate.IsSkillSwipe(true, false, 800f, w, 150f, dpi, 0.2f)); // too short (< 0.6 inch)
            Assert.IsFalse(SwipeGate.IsSkillSwipe(true, false, 800f, w, 300f, dpi, 0.8f)); // a slow drag is looking, not a skill
            Assert.IsFalse(SwipeGate.IsSkillSwipe(false, false, 800f, w, 300f, dpi, 0.2f)); // the mouse never swipes
        }

        [Test]
        public void LockedMessage_AtMostEvery30Seconds()
        {
            var t = new MessageThrottle(30.0);
            Assert.IsTrue(t.TryFire(0.0));
            Assert.IsFalse(t.TryFire(10.0));
            Assert.IsFalse(t.TryFire(29.9));
            Assert.IsTrue(t.TryFire(30.0));
        }

        // ---------- tutorial ----------

        [Test]
        public void Tutorial_OneStepAtATime_PunchNeedsThree()
        {
            var m = new TutorialMachine();
            Assert.AreEqual(TutorialStep.Move, m.Step);
            Assert.IsFalse(m.Report(TutorialStep.Punch)); // doing something else does nothing
            Assert.AreEqual(TutorialStep.Move, m.Step);
            Assert.IsTrue(m.Report(TutorialStep.Move));
            Assert.IsTrue(m.Report(TutorialStep.Look));
            Assert.IsFalse(m.Report(TutorialStep.Punch));
            Assert.IsFalse(m.Report(TutorialStep.Punch));
            Assert.AreEqual(2, m.Count);
            Assert.IsTrue(m.Report(TutorialStep.Punch));
            Assert.AreEqual(TutorialStep.Block, m.Step);
            Assert.AreEqual(0, m.Count);
            Assert.IsTrue(m.Report(TutorialStep.Block));
            Assert.IsTrue(m.Report(TutorialStep.Dodge));
            Assert.IsTrue(m.Report(TutorialStep.Potion));
            Assert.IsTrue(m.Report(TutorialStep.Goal));
            Assert.IsTrue(m.IsDone);
            Assert.IsFalse(m.Report(TutorialStep.Done));
        }

        [Test]
        public void Tutorial_AtMostSixWords()
        {
            foreach (TutorialStep s in Enum.GetValues(typeof(TutorialStep)))
            {
                if (s == TutorialStep.Done) continue;
                foreach (var touch in new[] { true, false })
                {
                    int n = TutorialMachine.WordCount(TutorialMachine.Words(s, touch));
                    Assert.That(n, Is.InRange(1, 6), $"{s} ({(touch ? "touch" : "laptop")})");
                }
            }
        }

        // ---------- HUD layout ----------

        [Test]
        public void Layout_MessagesAndCardNeverCoverTheHud([Values(true, false)] bool portrait)
        {
            var c = portrait ? new Vector2(1080f, 1920f) : new Vector2(1920f, 1080f);
            var hud = new[]
            {
                ScreenLayout.StatusBlock(c), ScreenLayout.StatusButton(c), ScreenLayout.BagButton(c), ScreenLayout.Quest(c),
                ScreenLayout.Compass(c), ScreenLayout.BossBar(c), ScreenLayout.Crosshair(c), ScreenLayout.CenterFlash(c),
                ScreenLayout.BlockLabel(c), ScreenLayout.Hints(c), ScreenLayout.Potion(c), ScreenLayout.StickBase(c),
            };
            var screen = new Rect(0f, 0f, c.x, c.y);
            var message = ScreenLayout.Message(c);
            var card = ScreenLayout.TutorialCard(c);
            foreach (var r in hud)
            {
                Assert.IsTrue(Inside(screen, r), $"{r} off screen");
                Assert.IsFalse(message.Overlaps(r), $"message {message} covers {r}");
                Assert.IsFalse(card.Overlaps(r), $"card {card} covers {r}");
            }
            Assert.IsTrue(Inside(screen, message));
            Assert.IsTrue(Inside(screen, card));
            Assert.IsFalse(message.Overlaps(card));
            Assert.GreaterOrEqual(message.height, 120f);
        }

        private static bool Inside(Rect outer, Rect r) =>
            r.xMin >= outer.xMin && r.yMin >= outer.yMin && r.xMax <= outer.xMax && r.yMax <= outer.yMax;

        // ---------- hall ----------

        [Test]
        public void Hall_GateAtTheFarEnd_NoLairOnIt()
        {
            var l = HallLayout.Parse("{\"throne\":{\"position\":[0,0.9,30.3]},\"lairs\":[{\"centre\":[-7.5,0,14]},{\"centre\":[0,0,24.5]}]," +
                                     "\"bounds\":{\"min\":[-12.5,0,-5.5],\"max\":[12.5,9.6,31.5]}}");
            Assert.AreEqual(26f, l.FarEnd.z, 1e-4f);
            Assert.AreEqual(0f, l.FarEnd.y, 1e-5f);
            l.ClearLairsAround(l.FarEnd, 4f);
            Assert.AreEqual(new Vector3(-7.5f, 0f, 14f), l.Lairs[0]); // far lairs stay
            Assert.Greater(new Vector2(l.Lairs[1].x - l.FarEnd.x, l.Lairs[1].z - l.FarEnd.z).magnitude, 4f);
            Assert.Less(l.Lairs[1].z, l.FarEnd.z); // moved toward the start, so it is passed first

            var d = HallLayout.Parse("not json"); // no throne: 6 m before the far wall
            Assert.AreEqual(d.BoundsMax.z - 6f, d.FarEnd.z, 1e-5f);
        }
    }
}
