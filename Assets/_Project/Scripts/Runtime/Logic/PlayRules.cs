using System;

namespace MonarkX.Logic
{
    /// <summary>The boss lives in a territory at the far end of its realm (docs/01_GDD.md §3.3).</summary>
    public static class TerritoryRules
    {
        public const float TerritoryRadius = 5f; // where it idles, patrols and roars while it hasn't noticed you
        public const float EngageRadius = 8f;    // come this close (or hit it) and it fights
        public const float LeashRadius = 18f;    // retreat this far from its territory and it walks home
        public const float RegenPerSecond = 0.03f; // fraction of max HP regained per second while it is not fighting

        public static bool ShouldEngage(float playerToBoss, bool wasHit, float engageRadius = EngageRadius) =>
            wasHit || playerToBoss <= engageRadius;

        public static bool ShouldLeash(float playerToTerritoryCentre, float leashRadius = LeashRadius) =>
            playerToTerritoryCentre > leashRadius;

        /// <summary>HP after <paramref name="dt"/> seconds of slow regeneration (fractional HP kept by the caller).</summary>
        public static float Regen(float hp, int maxHp, float dt, float perSecond = RegenPerSecond) =>
            Math.Min(maxHp, hp + maxHp * perSecond * dt);
    }

    /// <summary>How a fighting monster or boss moves between attacks. There is no sideways option: nothing orbits the player.</summary>
    public enum SoulsMove { Run, Walk, Hold, BackStep }

    public static class SoulsRules
    {
        /// <summary>Run when far, walk the last stretch, hold (face you, then strike) inside striking range, back off when inside its own body.</summary>
        public static SoulsMove Decide(float distance, float strikeMin, float strikeMax)
        {
            if (distance > strikeMax + 1.5f) return SoulsMove.Run;
            if (distance > strikeMax) return SoulsMove.Walk;
            if (distance < strikeMin * 0.75f) return SoulsMove.BackStep; // the player walked in: hop back so the camera stays out of the neck
            return SoulsMove.Hold;
        }
    }

    /// <summary>Models are scaled so the player never punches at the floor: heads and chests at eye level.</summary>
    public static class BodyScale
    {
        public const float MinMonsterHeight = 1.6f;
        public const float MinBossHeight = 3f, MaxBossHeight = 3.5f;

        public static float MonsterHeight(float modelHeight) => Math.Max(MinMonsterHeight, modelHeight);

        public static float BossHeight(float modelHeight) =>
            Math.Max(MinBossHeight, Math.Min(MaxBossHeight, modelHeight * 1.2f));

        /// <summary>Copies an attack table with every distance multiplied by <paramref name="k"/> (a bigger body reaches further).</summary>
        public static BossAttack[] Scale(BossAttack[] src, float k)
        {
            if (src == null) return new BossAttack[0];
            var r = new BossAttack[src.Length];
            for (int i = 0; i < src.Length; i++)
            {
                if (src[i] == null) continue;
                var a = AttackTimings.Clone(src[i]);
                a.minRange *= k;
                a.maxRange *= k;
                a.lungeDistance *= k;
                if (a.rootMotion != null)
                {
                    a.rootMotion = (float[])a.rootMotion.Clone();
                    for (int j = 0; j < a.rootMotion.Length; j++) a.rootMotion[j] *= k;
                }
                foreach (var h in a.hits)
                {
                    if (h == null) continue;
                    h.zone.range *= k;
                    h.zone.width *= k;
                }
                r[i] = a;
            }
            return r;
        }
    }

    /// <summary>Punch reach is measured to the body's footprint (a box under the model), not to its centre.</summary>
    public static class PunchMath
    {
        /// <summary>Flat distance from (px, pz) to the rectangle; (cx, cz) is its closest point (the point itself when inside).</summary>
        public static float DistanceToRect(float px, float pz, float minX, float maxX, float minZ, float maxZ, out float cx, out float cz)
        {
            cx = Math.Max(minX, Math.Min(maxX, px));
            cz = Math.Max(minZ, Math.Min(maxZ, pz));
            float dx = px - cx, dz = pz - cz;
            return (float)Math.Sqrt(dx * dx + dz * dz);
        }

        /// <summary>Lands when in reach and the player faces any part of the body (touching it always counts).</summary>
        public static bool Aimed(float distance, float angleToClosest, float angleToCentre, float maxAngle) =>
            distance < 0.35f || Math.Min(angleToClosest, angleToCentre) <= maxAngle;
    }

    /// <summary>Skill swipes must be deliberate, so taps, holds, looking around and the move stick never trigger them.</summary>
    public static class SwipeGate
    {
        public static bool IsSkillSwipe(bool fromTouch, bool stickHeld, float startX, float screenWidth, float distancePx,
            float dpi, float seconds) =>
            fromTouch && !stickHeld && startX >= screenWidth * 0.5f && distancePx >= dpi * 0.6f && seconds <= 0.45f;
    }

    /// <summary>Lets a message through at most once per interval.</summary>
    public class MessageThrottle
    {
        private readonly double _interval;
        private double _next = double.NegativeInfinity;

        public MessageThrottle(double intervalSeconds) => _interval = intervalSeconds;

        public bool TryFire(double now)
        {
            if (now < _next) return false;
            _next = now + _interval;
            return true;
        }
    }
}
