using System.Collections.Generic;
using MonarkX.Data;
using MonarkX.Logic;
using NUnit.Framework;
using UnityEngine;

namespace MonarkX.Tests
{
    /// <summary>The dungeon map's maths (MapMath, FogGrid): GTA-style radar, rim blips, GPS route, fog of war.</summary>
    public class MapTests
    {
        private static void Near(Vector2 want, Vector2 got) =>
            Assert.Less((want - got).magnitude, 1e-3f, $"want {want}, got {got}");

        [Test]
        public void HeadingUp_WhatIsAheadIsUp()
        {
            Near(new Vector2(0f, 10f), MapMath.HeadingUp(new Vector2(0f, 10f), 0f));   // facing +Z: +Z is up
            Near(new Vector2(0f, 10f), MapMath.HeadingUp(new Vector2(10f, 0f), 90f));  // facing +X: +X is up
            Near(new Vector2(10f, 0f), MapMath.HeadingUp(new Vector2(0f, -10f), 90f)); // facing +X: -Z is on the right
            Near(new Vector2(0f, -10f), MapMath.HeadingUp(new Vector2(0f, 10f), 180f));
            Assert.AreEqual(90f, MapMath.YawOf(new Vector2(1f, 0f)), 1e-3f);
            Assert.AreEqual(0f, MapMath.YawOf(new Vector2(0f, 1f)), 1e-3f);
        }

        [Test]
        public void ToUv_CornersAndCentre()
        {
            var min = new Vector2(-10f, 0f);
            var max = new Vector2(10f, 40f);
            Near(Vector2.zero, MapMath.ToUv(min, min, max));
            Near(Vector2.one, MapMath.ToUv(max, min, max));
            Near(new Vector2(0.5f, 0.25f), MapMath.ToUv(new Vector2(0f, 10f), min, max));
        }

        [Test]
        public void ClampToRim_FarBlipSitsOnTheRimSameWay()
        {
            Near(new Vector2(3f, 4f), MapMath.ClampToRim(new Vector2(3f, 4f), 10f, out bool inside));
            Assert.IsFalse(inside);
            var v = MapMath.ClampToRim(new Vector2(300f, 400f), 10f, out bool rim);
            Assert.IsTrue(rim);
            Near(new Vector2(6f, 8f), v);
        }

        [Test]
        public void Route_JoinsThePathAtItsNearestPointThenFollowsItToTheGoal()
        {
            var path = new List<Vector2> { new Vector2(0f, 0f), new Vector2(0f, 10f), new Vector2(20f, 10f), new Vector2(20f, 30f) };
            var route = new List<Vector2>();
            MapMath.Route(new Vector2(5f, 12f), path, new Vector2(20f, 30f), route);
            Near(new Vector2(5f, 12f), route[0]);
            Near(new Vector2(5f, 10f), route[1]);                // onto segment 2
            Near(new Vector2(20f, 10f), route[2]);
            Near(new Vector2(20f, 30f), route[route.Count - 1]); // ends on the goal, not past it
            Assert.AreEqual(4, route.Count);

            MapMath.Route(new Vector2(0f, -8f), path, new Vector2(22f, 31f), route); // in the hall, behind the door
            Near(Vector2.zero, route[1]);
            Near(new Vector2(22f, 31f), route[route.Count - 1]); // the goal is added after the path's end

            MapMath.Route(Vector2.zero, null, new Vector2(3f, 4f), route); // boss realm: straight line
            Assert.AreEqual(2, route.Count);
        }

        [Test]
        public void Route_FromTheRealCavern_EndsAtTheGate()
        {
            var plan = CavernPlan.Generate(31.5f);
            var path = new List<Vector2>();
            foreach (var p in plan.Path) path.Add(new Vector2(p.x, p.z));
            var gate = new Vector2(plan.Gate.x, plan.Gate.z);
            var route = new List<Vector2>();
            MapMath.Route(Vector2.zero, path, gate, route);
            Near(gate, route[route.Count - 1]);
            Assert.Greater(route.Count, 5);
        }

        [Test]
        public void Fog_RevealsWithinRadius_AndSurvivesSaving()
        {
            var fog = new FogGrid(Vector2.zero, new Vector2(100f, 200f));
            Assert.AreEqual(25, fog.W);
            Assert.AreEqual(50, fog.H);
            Assert.IsTrue(fog.Reveal(new Vector2(50f, 50f)));
            Assert.IsFalse(fog.Reveal(new Vector2(50f, 50f)), "nothing new the second time");
            Assert.IsTrue(fog.Seen(12, 12));                     // the cell under the player
            Assert.IsFalse(fog.Seen(12, 12 + 6));                // centre 24 m away
            Assert.IsFalse(fog.Seen(-1, 0));

            var copy = new FogGrid(Vector2.zero, new Vector2(100f, 200f));
            copy.Load(fog.Save());
            for (int y = 0; y < fog.H; y++)
            for (int x = 0; x < fog.W; x++)
                Assert.AreEqual(fog.Seen(x, y), copy.Seen(x, y));

            var other = new FogGrid(Vector2.zero, new Vector2(40f, 40f));
            other.Load(fog.Save());   // another map size: ignored
            other.Load("not base64!"); // garbage: ignored
            Assert.IsFalse(other.Seen(0, 0));
        }

        [Test]
        public void HallBounds_KeptForTheMapWhenTheCavernJoins()
        {
            var l = new HallLayout();
            var hallMax = l.BoundsMax;
            l.AddCavern(CavernPlan.Generate(l.BoundsMax.z));
            Assert.AreEqual(hallMax, l.HallMax);
            Assert.Greater(l.BoundsMax.z, l.HallMax.z);
        }
    }
}
