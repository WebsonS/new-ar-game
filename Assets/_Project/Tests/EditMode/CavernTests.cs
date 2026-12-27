using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    public class CavernTests
    {
        private const float DoorZ = 31.5f; // the hall model's far wall

        [Test]
        public void Plan_SameSeed_SameCavern()
        {
            var a = CavernPlan.Generate(DoorZ);
            var b = CavernPlan.Generate(DoorZ);
            Assert.AreEqual(a.Gate, b.Gate);
            Assert.AreEqual(a.Pieces.Count, b.Pieces.Count);
            for (int i = 0; i < a.Pieces.Count; i++) Assert.AreEqual(a.Pieces[i].Position, b.Pieces[i].Position);
            CollectionAssert.AreEqual(a.Lairs, b.Lairs);
            Assert.AreNotEqual(a.Gate, CavernPlan.Generate(DoorZ, 99).Gate);
        }

        [Test]
        public void Plan_HundredTimesTheHall_GateAtTheFarEnd()
        {
            var p = CavernPlan.Generate(DoorZ);
            float area = (p.Max.x - p.Min.x) * (p.Max.z - p.Min.z);
            Assert.That(area, Is.InRange(25f * 37f * 90f, 25f * 37f * 110f));
            Assert.Greater(p.Gate.z, p.Max.z - 40f);
            Assert.IsTrue(p.Contains(p.Gate, 10f));
            Assert.Greater(CavernPlan.PathLength(p.Path), CavernPlan.Length); // it winds
        }

        [Test]
        public void Plan_LairsInside_ClearOfGateAndEachOther()
        {
            var p = CavernPlan.Generate(DoorZ);
            Assert.AreEqual(CavernPlan.DefaultLairs, p.Lairs.Count);
            foreach (var l in p.Lairs)
            {
                Assert.IsTrue(p.Contains(l, 9f), $"lair {l} too close to the wall");
                Assert.Greater(CavernPlan.Flat(l - p.Gate), CavernPlan.GateClear);
            }
            for (int i = 0; i < p.Lairs.Count; i++)
            for (int j = i + 1; j < p.Lairs.Count; j++)
                Assert.Greater(CavernPlan.Flat(p.Lairs[i] - p.Lairs[j]), 6f);
        }

        [Test]
        public void Plan_SolidPiecesNeverBlockPathSpursOrPockets()
        {
            var p = CavernPlan.Generate(DoorZ);
            Assert.Greater(p.Pieces.Count, 300); // an exploration space, not an empty plane
            foreach (var piece in p.Pieces)
            {
                if (!piece.Solid || piece.Kind == CavernPlan.Kind.Pillar && !p.Contains(piece.Position, 6f)) continue; // the outer wall
                Assert.IsFalse(p.Blocks(piece.Position, piece.Radius * 0.8f), $"{piece.Kind} at {piece.Position} blocks the way");
            }
        }

        [Test]
        public void Layout_AddCavern_GrowsBoundsAndMovesGate()
        {
            var l = new HallLayout();
            int hallLairs = l.Lairs.Count;
            var p = CavernPlan.Generate(l.BoundsMax.z);
            l.AddCavern(p);
            Assert.AreEqual(hallLairs + p.Lairs.Count, l.Lairs.Count);
            Assert.AreEqual(p.Gate, l.FarEnd);
            Assert.AreEqual(p.Max.z, l.BoundsMax.z);
            Assert.AreEqual(p.Gate, l.Clamp(p.Gate, 2f)); // the Gate spot survives the bounds clamp
            Assert.AreEqual(0f, l.Clamp(new Vector3(0f, 0f, -100f), 0f).z - l.BoundsMin.z, 1e-4f);
        }

        [Test]
        public void Cull_Hysteresis()
        {
            Assert.IsTrue(CullRules.MonsterActive(44f, false));
            Assert.IsFalse(CullRules.MonsterActive(47f, false));
            Assert.IsTrue(CullRules.MonsterActive(47f, true));  // no flicker at the edge
            Assert.IsFalse(CullRules.MonsterActive(51f, true));
            Assert.IsTrue(CullRules.CellActive(80f, false));
            Assert.IsFalse(CullRules.CellActive(100f, true));
            Assert.AreEqual((0, 0), CullRules.CellOf(new Vector3(-125f, 0f, 31.5f), new Vector3(-125f, 0f, 31.5f)));
            Assert.AreEqual((2, 1), CullRules.CellOf(new Vector3(-40f, 0f, 75f), new Vector3(-125f, 0f, 31.5f)));
        }

        [Test]
        public void Face_YawDelta_ShortestWay()
        {
            Assert.AreEqual(90f, FaceRules.YawDelta(0f, 1f, 0f), 1e-3f);    // +X is to the right
            Assert.AreEqual(-90f, FaceRules.YawDelta(0f, -1f, 0f), 1e-3f);
            Assert.AreEqual(180f, Mathf.Abs(FaceRules.YawDelta(0f, 0f, -1f)), 1e-3f);
            Assert.AreEqual(20f, FaceRules.YawDelta(350f, Mathf.Sin(10f * Mathf.Deg2Rad), Mathf.Cos(10f * Mathf.Deg2Rad)), 1e-3f); // across 0°
            Assert.AreEqual(-20f, FaceRules.YawDelta(-710f, Mathf.Sin(-10f * Mathf.Deg2Rad), Mathf.Cos(-10f * Mathf.Deg2Rad)), 1e-3f);
        }

        [Test]
        public void Face_TurnsOnlyPast30_AndNotWhileDragging()
        {
            Assert.IsFalse(FaceRules.ShouldTurn(25f, false));
            Assert.IsTrue(FaceRules.ShouldTurn(-31f, false));
            Assert.IsTrue(FaceRules.ShouldTurn(170f, false));
            Assert.IsFalse(FaceRules.ShouldTurn(170f, true));
            Assert.AreEqual(0f, FaceRules.Progress(0f));
            Assert.AreEqual(0.5f, FaceRules.Progress(FaceRules.TurnSeconds * 0.5f), 1e-4f);
            Assert.AreEqual(1f, FaceRules.Progress(1f));
            Assert.AreEqual(0f, FaceRules.PitchTo(1.65f, 1.65f, 3f), 1e-4f);
            Assert.Greater(FaceRules.PitchTo(1.65f, 0.9f, 2f), 0f);   // a low chest: look down (+)
            Assert.AreEqual(LookMath.MaxPitch, FaceRules.PitchTo(1.65f, -50f, 0f), 1e-4f);
        }
    }
}
