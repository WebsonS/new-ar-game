using System;
using System.Collections.Generic;

namespace MonarkX.Logic
{
    public enum HitShape { Arc, Box, Line, Radial }

    /// <summary>
    /// Ground area an attack covers, in the boss's local floor space at the moment the attack locks on:
    /// x = boss right, z = boss forward, origin = boss root. Angles are degrees from forward, + toward the boss's right.
    /// </summary>
    [Serializable]
    public struct HitZone
    {
        public HitShape shape;
        public float range;   // arc/radial radius, box/line length
        public float width;   // box/line full width
        public float arcFrom; // arc start angle (deg)
        public float arcTo;   // arc end angle (deg)

        public static HitZone Arc(float radius, float from, float to) =>
            new HitZone { shape = HitShape.Arc, range = radius, arcFrom = from, arcTo = to };
        public static HitZone Box(float length, float width) =>
            new HitZone { shape = HitShape.Box, range = length, width = width };
        public static HitZone Line(float length, float width) =>
            new HitZone { shape = HitShape.Line, range = length, width = width };
        public static HitZone Radial(float radius) =>
            new HitZone { shape = HitShape.Radial, range = radius };

        public bool Contains(float x, float z)
        {
            switch (shape)
            {
                case HitShape.Radial:
                    return x * x + z * z <= range * range;
                case HitShape.Arc:
                {
                    if (x * x + z * z > range * range) return false;
                    double angle = Math.Atan2(x, z) * 180.0 / Math.PI;
                    return angle >= arcFrom && angle <= arcTo;
                }
                default: // Box and Line: a rectangle starting at the boss and reaching forward
                    return z >= 0f && z <= range && Math.Abs(x) <= width * 0.5f;
            }
        }

        /// <summary>World floor point → local (x right, z forward) of an origin facing (fx, fz). Forward need not be normalised.</summary>
        public static void ToLocal(float originX, float originZ, float forwardX, float forwardZ, float px, float pz,
            out float x, out float z)
        {
            float len = (float)Math.Sqrt(forwardX * forwardX + forwardZ * forwardZ);
            if (len < 1e-5f) { forwardX = 0f; forwardZ = 1f; len = 1f; }
            float fx = forwardX / len, fz = forwardZ / len;
            float dx = px - originX, dz = pz - originZ;
            z = dx * fx + dz * fz;
            x = dx * fz - dz * fx; // right = (fz, -fx)
        }
    }

    /// <summary>One active frame range of an attack.</summary>
    [Serializable]
    public class HitWindow
    {
        public float start;
        public float end;
        public float damageMultiplier = 1f;
        public HitZone zone;
        public bool fullyBlockable;

        public HitWindow() { }

        public HitWindow(float start, float end, float damageMultiplier, HitZone zone, bool fullyBlockable = false)
        {
            this.start = start;
            this.end = end;
            this.damageMultiplier = damageMultiplier;
            this.zone = zone;
            this.fullyBlockable = fullyBlockable;
        }
    }

    /// <summary>One row of a boss's or monster's attack table. Times are seconds from the start of the clip at 1× speed.</summary>
    [Serializable]
    public class BossAttack
    {
        public string clip = "SwipeR";
        public float duration = 1.8f;
        public float minRange;
        public float maxRange = 2f;
        public float weight = 1f;
        public bool phase2Only;
        public float trackLead = 0.35f;      // the boss stops turning this long before each hit window
        public float hyperArmorFrom = -1f;   // punches can't stagger it from here to the last hit (-1 = never)
        public float lungeDistance;          // root slides forward this far during the first hit window
        [UnityEngine.Tooltip("Optional per-frame forward travel (metres, cumulative) of an in-place clip. Replaces lungeDistance so feet don't slide.")]
        public float[] rootMotion;
        public float rootMotionFps = 30f;

        /// <summary>Cumulative forward travel at time t (linear between frames).</summary>
        public float RootMotionAt(float t)
        {
            if (rootMotion == null || rootMotion.Length == 0) return 0f;
            float f = UnityEngine.Mathf.Clamp(t * rootMotionFps, 0f, rootMotion.Length - 1);
            int i = (int)f;
            int j = UnityEngine.Mathf.Min(i + 1, rootMotion.Length - 1);
            return UnityEngine.Mathf.Lerp(rootMotion[i], rootMotion[j], f - i);
        }
        public HitWindow[] hits = new HitWindow[0];

        public bool AnyFullyBlockable
        {
            get
            {
                foreach (var h in hits)
                    if (h != null && h.fullyBlockable) return true;
                return false;
            }
        }

        /// <summary>Field-by-field copy; hits still shared (AttackTimings.Clone copies them).</summary>
        public BossAttack ShallowCopy() => (BossAttack)MemberwiseClone();

        public bool HyperArmorAt(float t) =>
            hyperArmorFrom >= 0f && t >= hyperArmorFrom && hits.Length > 0 && t <= hits[hits.Length - 1].end;
    }

    public static class BossAi
    {
        /// <summary>
        /// Weighted pick among attacks usable at this distance and phase. Never returns lastIndex unless allowRepeat.
        /// Returns -1 when nothing fits (the boss keeps stalking).
        /// </summary>
        public static int PickAttack(IReadOnlyList<BossAttack> attacks, float distance, bool phase2, int lastIndex,
            double roll01, bool allowRepeat = false)
        {
            if (attacks == null) return -1;
            float total = 0f;
            for (int i = 0; i < attacks.Count; i++)
                if (Eligible(attacks, i, distance, phase2, lastIndex, allowRepeat)) total += attacks[i].weight;
            if (total <= 0f) return -1;

            double r = Math.Max(0.0, Math.Min(0.999999, roll01)) * total;
            int lastEligible = -1;
            for (int i = 0; i < attacks.Count; i++)
            {
                if (!Eligible(attacks, i, distance, phase2, lastIndex, allowRepeat)) continue;
                lastEligible = i;
                r -= attacks[i].weight;
                if (r < 0) return i;
            }
            return lastEligible;
        }

        private static bool Eligible(IReadOnlyList<BossAttack> a, int i, float distance, bool phase2, int last, bool allowRepeat)
        {
            var x = a[i];
            return x != null && x.weight > 0f && (phase2 || !x.phase2Only) && distance >= x.minRange &&
                   distance <= x.maxRange && (allowRepeat || i != last);
        }
    }

    /// <summary>Boss poise. Punches drain it; at 0 the boss staggers. Regenerates after a delay without hits.</summary>
    public class PoiseMeter
    {
        public float Max { get; }
        public float Current { get; private set; }
        public float RegenPerSecond;
        public float RegenDelay;
        private float _sinceHit;

        public PoiseMeter(float max, float regenPerSecond, float regenDelay)
        {
            Max = Math.Max(1f, max);
            Current = Max;
            RegenPerSecond = regenPerSecond;
            RegenDelay = regenDelay;
        }

        /// <summary>Returns true when this hit breaks poise. Hyper-armour keeps it at 1 or above (it breaks on the next hit after).</summary>
        public bool Damage(float amount, bool hyperArmor)
        {
            _sinceHit = 0f;
            float floor = hyperArmor ? Math.Min(1f, Current) : 0f;
            Current = Math.Max(floor, Current - Math.Max(0f, amount));
            return !hyperArmor && Current <= 0f;
        }

        public void Tick(float dt)
        {
            _sinceHit += dt;
            if (_sinceHit >= RegenDelay) Current = Math.Min(Max, Current + RegenPerSecond * dt);
        }

        public void Refill()
        {
            Current = Max;
            _sinceHit = 0f;
        }

        /// <summary>Poise damage of one punch.</summary>
        public static float PunchPoiseDamage(int physicalPower) => 10f + 0.4f * physicalPower;
    }

    /// <summary>Player stamina: punches and blocked hits cost it, it regenerates after a short delay.</summary>
    public class StaminaMeter
    {
        public float Max { get; private set; }
        public float Current { get; private set; }
        public float RegenPerSecond;
        public float RegenDelay;
        private float _sinceUse;

        public StaminaMeter(float max, float regenPerSecond, float regenDelay)
        {
            Max = Math.Max(1f, max);
            Current = Max;
            RegenPerSecond = regenPerSecond;
            RegenDelay = regenDelay;
            _sinceUse = regenDelay;
        }

        public bool CanAct => Current >= 1f;

        /// <summary>Spends stamina for an action. Fails (spends nothing) when empty; may dip to 0 when not.</summary>
        public bool TrySpend(float cost)
        {
            if (!CanAct) return false;
            Current = Math.Max(0f, Current - cost);
            _sinceUse = 0f;
            return true;
        }

        /// <summary>Pays for a blocked hit. Returns false (guard break, stamina emptied) if there was not enough.</summary>
        public bool AbsorbBlock(float cost)
        {
            _sinceUse = 0f;
            if (Current >= cost)
            {
                Current -= cost;
                return true;
            }
            Current = 0f;
            return false;
        }

        public void Tick(float dt)
        {
            _sinceUse += dt;
            if (_sinceUse >= RegenDelay) Current = Math.Min(Max, Current + RegenPerSecond * dt);
        }

        public void Refill()
        {
            Current = Max;
            _sinceUse = RegenDelay;
        }

        /// <summary>Stamina a blocked hit costs. Higher Vitality (BlockReduction) makes blocking cheaper.</summary>
        public static float BlockCost(float rawDamage, float blockReduction, float staminaPerDamage) =>
            Math.Max(0f, rawDamage) * staminaPerDamage * Math.Max(0.2f, 1f - blockReduction);
    }
}
