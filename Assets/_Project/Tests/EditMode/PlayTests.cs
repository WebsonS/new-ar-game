using System;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    /// <summary>Boss territory, Souls movement, body scale, punch reach, touch controls, the tutorial and the HUD layout.</summary>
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

        // ---------- touch controls ----------

        [Test]
        public void Dash_CoversItsDistanceInItsTime_EaseOut()
        {
            Assert.AreEqual(0f, DashRules.Covered(0f), 1e-5f);
            Assert.AreEqual(DashRules.Distance, DashRules.Covered(DashRules.Duration), 1e-5f);
            Assert.AreEqual(DashRules.Distance, DashRules.Covered(5f), 1e-5f);
            Assert.Greater(DashRules.Covered(DashRules.Duration * 0.5f), DashRules.Distance * 0.5f); // fast start
            float prev = 0f;
            for (float t = 0.01f; t <= DashRules.Duration; t += 0.01f)
            {
                Assert.GreaterOrEqual(DashRules.Covered(t), prev);
                prev = DashRules.Covered(t);
            }
        }

        [Test]
        public void Dash_InvulnerableOnlyAtTheStart_ThenCooldown()
        {
            Assert.IsTrue(DashRules.Invulnerable(0f));
            Assert.IsTrue(DashRules.Invulnerable(0.19f));
            Assert.IsFalse(DashRules.Invulnerable(0.2f));
            Assert.IsFalse(DashRules.Invulnerable(-0.01f));
            Assert.IsFalse(DashRules.Invulnerable(1f));
            Assert.IsFalse(DashRules.Ready(10.5f, 10f));
            Assert.IsTrue(DashRules.Ready(10.6f, 10f));
        }

        [Test]
        public void Dash_FollowsTheStick_BackwardWhenIdle()
        {
            DashRules.Direction(0f, 0f, out var x, out var y);
            Assert.AreEqual(0f, x, 1e-5f);
            Assert.AreEqual(-1f, y, 1e-5f);
            DashRules.Direction(0.1f, 0.05f, out x, out y); // inside the idle zone
            Assert.AreEqual(-1f, y, 1e-5f);
            DashRules.Direction(0.5f, 0f, out x, out y); // half a push still dashes full length
            Assert.AreEqual(1f, x, 1e-5f);
            Assert.AreEqual(0f, y, 1e-5f);
        }

        [TestCase(0f, -1f)]  // backward
        [TestCase(-1f, 0f)]  // to the left
        [TestCase(1f, 0f)]   // to the right
        public void Dash_ClearsA2m3SwipeDuringItsTelegraph(float sx, float sy)
        {
            // The player stands 1.2 m in front of a monster whose swipe covers a 2.3 m arc across its front.
            var swipe = HitZone.Arc(2.3f, -110f, 110f);
            float px = 0f, pz = 1.2f;
            Assert.IsTrue(swipe.Contains(px, pz));
            // Facing the monster: the player's forward is -z, right is -x.
            DashRules.Direction(sx, sy, out var dx, out var dy);
            float wx = -dx, wz = -dy;
            float d = DashRules.Covered(DashRules.Duration);
            Assert.IsFalse(swipe.Contains(px + wx * d, pz + wz * d), $"still inside after dashing ({sx}, {sy})");
        }

        [Test]
        public void Look_DragTurns_PitchClamped_DpiScaled()
        {
            float yaw = 0f, pitch = 0f;
            LookMath.Apply(ref yaw, ref pitch, 100f, 0f, 0.15f);
            Assert.AreEqual(15f, yaw, 1e-4f);
            LookMath.Apply(ref yaw, ref pitch, 0f, 200f, 0.15f); // drag up = look up (negative pitch)
            Assert.AreEqual(-30f, pitch, 1e-4f);
            LookMath.Apply(ref yaw, ref pitch, 0f, 10000f, 0.15f);
            Assert.AreEqual(-LookMath.MaxPitch, pitch, 1e-4f);
            LookMath.Apply(ref yaw, ref pitch, 0f, -10000f, 0.15f);
            Assert.AreEqual(LookMath.MaxPitch, pitch, 1e-4f);
            Assert.AreEqual(0.15f, LookMath.DegreesPerPixel(0.15f, 400f), 1e-5f);
            Assert.AreEqual(0.075f, LookMath.DegreesPerPixel(0.15f, 800f), 1e-5f); // twice the pixels per cm, half per pixel
            Assert.AreEqual(0.15f, LookMath.DegreesPerPixel(0.15f, 0f), 1e-5f);    // unknown dpi
        }

        [Test]
        public void Stick_DeadZoneThenProportional_FullPushRuns()
        {
            float r = MonarkX.UI.VirtualStick.Radius, dz = MonarkX.UI.VirtualStick.DeadZone;
            StickMath.Map(r * dz * 0.9f, 0f, r, dz, out var x, out var y);
            Assert.AreEqual(0f, x, 1e-5f); // a resting thumb does not walk
            StickMath.Map(r, 0f, r, dz, out x, out y);
            Assert.AreEqual(1f, x, 1e-5f);
            Assert.AreEqual(0f, MoveRules.Speed(0f), 1e-5f);
            Assert.AreEqual(MoveRules.WalkSpeed * 0.5f, MoveRules.Speed(MoveRules.RunFrom * 0.5f), 1e-4f);
            Assert.AreEqual(MoveRules.RunSpeed, MoveRules.Speed(1f), 1e-5f);
            Assert.Greater(MoveRules.RunSpeed, MoveRules.WalkSpeed);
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

        // ---------- HUD layout (landscape) ----------

        /// <summary>Canvas sizes: 1920×1080, a 2400×1080 phone (and with a notch cut off), a 4:3 tablet.</summary>
        public static readonly Vector2[] Canvases =
        {
            new Vector2(1920f, 1080f), new Vector2(2147f, 966f), new Vector2(2060f, 966f), new Vector2(1663f, 1247f)
        };

        public static Rect[] HudRects(Vector2 c) => new[]
        {
            ScreenLayout.StatusBlock(c), ScreenLayout.StatusButton(c), ScreenLayout.BagButton(c), ScreenLayout.Quest(c),
            ScreenLayout.DebugPov(c), ScreenLayout.BossBar(c), ScreenLayout.Minimap(c), ScreenLayout.LootToast(c),
            ScreenLayout.Crosshair(c), ScreenLayout.CenterFlash(c), ScreenLayout.BlockLabel(c), ScreenLayout.StickBase(c),
            ScreenLayout.Attack(c), ScreenLayout.Block(c), ScreenLayout.Dodge(c), ScreenLayout.Potion(c),
        };

        [Test]
        public void Layout_NothingOverlaps([ValueSource(nameof(Canvases))] Vector2 c)
        {
            var hud = HudRects(c);
            var screen = new Rect(0f, 0f, c.x, c.y);
            for (int i = 0; i < hud.Length; i++)
            {
                Assert.IsTrue(Inside(screen, hud[i]), $"{hud[i]} off screen");
                for (int j = i + 1; j < hud.Length; j++)
                    Assert.IsFalse(hud[i].Overlaps(hud[j]), $"{hud[i]} overlaps {hud[j]}");
            }
            Assert.IsFalse(ScreenLayout.StickZone(c).Overlaps(ScreenLayout.Block(c)), "the stick zone reaches the buttons");
            Assert.IsFalse(ScreenLayout.StickZone(c).Overlaps(ScreenLayout.Minimap(c)), "the stick zone reaches the minimap");
            Assert.IsTrue(ScreenLayout.StickZone(c).Contains(ScreenLayout.StickBase(c).max), "the stick's rest spot is outside its zone");
            Assert.LessOrEqual(ScreenLayout.StickZone(c).xMax, c.x * 0.5f);
        }

        [Test]
        public void Layout_MessagesAndCardNeverCoverTheHud([ValueSource(nameof(Canvases))] Vector2 c)
        {
            var screen = new Rect(0f, 0f, c.x, c.y);
            var message = ScreenLayout.Message(c);
            var card = ScreenLayout.TutorialCard(c);
            var hiddenInTutorial = new[] { ScreenLayout.BossBar(c), ScreenLayout.LootToast(c) };
            foreach (var r in HudRects(c))
            {
                Assert.IsFalse(message.Overlaps(r), $"message {message} covers {r}");
                if (System.Array.IndexOf(hiddenInTutorial, r) < 0)
                    Assert.IsFalse(card.Overlaps(r), $"card {card} covers {r}");
            }
            Assert.IsTrue(Inside(screen, message));
            Assert.IsTrue(Inside(screen, card));
            Assert.IsFalse(message.Overlaps(card));
            Assert.GreaterOrEqual(message.height, 120f);
        }

        [Test]
        public void Layout_ThumbTargetsAreBig()
        {
            // ≥ 44 pt (Apple HIG) is about 7 mm: ≥ 120 canvas units on a 1080-tall phone; ATTACK is the biggest
            var c = new Vector2(2147f, 966f);
            foreach (var r in new[] { ScreenLayout.Attack(c), ScreenLayout.Block(c), ScreenLayout.Dodge(c), ScreenLayout.Potion(c) })
                Assert.GreaterOrEqual(Mathf.Min(r.width, r.height), 120f);
            Assert.Greater(ScreenLayout.Attack(c).width, ScreenLayout.Block(c).width);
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
