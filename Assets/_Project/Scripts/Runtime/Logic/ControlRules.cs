using System;

namespace MonarkX.Logic
{
    /// <summary>
    /// DODGE button: a quick dash (2.2 m over 0.25 s) in the stick direction, backward when the stick is idle, with a short
    /// invulnerability window so dashing through an active hit works (Souls-style roll). Costs stamina; 0.6 s cooldown.
    /// </summary>
    public static class DashRules
    {
        public const float Distance = 2.2f;
        public const float Duration = 0.25f;
        public const float IFrames = 0.2f;
        public const float Cooldown = 0.6f;
        public const float StaminaCost = 20f;
        public const float StickIdle = 0.2f; // shorter stick input than this dashes backward

        /// <summary>Metres covered <paramref name="t"/> seconds into the dash (fast start, soft stop).</summary>
        public static float Covered(float t)
        {
            if (t <= 0f) return 0f;
            if (t >= Duration) return Distance;
            float k = 1f - t / Duration;
            return Distance * (1f - k * k);
        }

        public static bool Invulnerable(float sinceStart) => sinceStart >= 0f && sinceStart < IFrames;

        public static bool Ready(float now, float lastDashStart) => now - lastDashStart >= Cooldown;

        /// <summary>Stick (x right, y forward) → unit dash direction in the same space; backward (0, -1) when idle.</summary>
        public static void Direction(float sx, float sy, out float dx, out float dy)
        {
            float len = (float)Math.Sqrt(sx * sx + sy * sy);
            if (len < StickIdle)
            {
                dx = 0f;
                dy = -1f;
                return;
            }
            dx = sx / len;
            dy = sy / len;
        }
    }

    /// <summary>Drag-to-look on the right side of the screen: yaw and pitch from finger pixels, pitch clamped.</summary>
    public static class LookMath
    {
        public const float MaxPitch = 70f;
        public const float DefaultSensitivity = 0.15f; // degrees per pixel on a 1080p phone (~400 dpi)
        public const float ReferenceDpi = 400f;

        /// <summary>Degrees per screen pixel, so the same thumb travel in centimetres turns the same on any screen.</summary>
        public static float DegreesPerPixel(float sensitivity, float dpi) =>
            dpi > 1f ? sensitivity * ReferenceDpi / dpi : sensitivity;

        public static void Apply(ref float yaw, ref float pitch, float dxPx, float dyPx, float degreesPerPixel)
        {
            yaw = (yaw + dxPx * degreesPerPixel) % 360f;
            pitch = Math.Max(-MaxPitch, Math.Min(MaxPitch, pitch - dyPx * degreesPerPixel)); // drag up = look up
        }
    }

    /// <summary>Stick magnitude → ground speed: proportional walk, a full push runs.</summary>
    public static class MoveRules
    {
        public const float WalkSpeed = 2.2f;
        public const float RunSpeed = 4f;
        public const float RunFrom = 0.9f; // stick magnitude (after the dead zone) that counts as a full push

        public static float Speed(float magnitude)
        {
            if (magnitude <= 0f) return 0f;
            if (magnitude >= RunFrom) return RunSpeed;
            return WalkSpeed * magnitude / RunFrom;
        }
    }
}
