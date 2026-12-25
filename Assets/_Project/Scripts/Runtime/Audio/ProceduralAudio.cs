using UnityEngine;

namespace MonarkX.Audio
{
    /// <summary>Tiny synthesized placeholder sounds so the slice has feedback without audio assets.</summary>
    public static class ProceduralAudio
    {
        private const int Rate = 44100;

        public static AudioClip Tone(string name, float freq, float seconds, float volume = 0.3f, float freqEnd = -1f)
        {
            int n = Mathf.CeilToInt(seconds * Rate);
            var data = new float[n];
            double phase = 0;
            if (freqEnd <= 0) freqEnd = freq;
            for (int i = 0; i < n; i++)
            {
                float t = i / (float)n;
                float f = Mathf.Lerp(freq, freqEnd, t);
                phase += 2 * Mathf.PI * f / Rate;
                float env = Mathf.Min(1f, t * 40f) * (1f - t);
                data[i] = Mathf.Sin((float)phase) * env * volume;
            }
            return Make(name, data);
        }

        public static AudioClip NoiseBurst(string name, float seconds, float volume = 0.4f, float smoothing = 0.6f)
        {
            int n = Mathf.CeilToInt(seconds * Rate);
            var data = new float[n];
            var rng = new System.Random(name.GetHashCode());
            float prev = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = i / (float)n;
                float white = (float)(rng.NextDouble() * 2 - 1);
                prev = Mathf.Lerp(white, prev, smoothing);
                float env = Mathf.Min(1f, t * 60f) * Mathf.Pow(1f - t, 2f);
                data[i] = prev * env * volume;
            }
            return Make(name, data);
        }

        /// <summary>Slow inhale/exhale cycle built from heavily low-passed noise. Loopable.</summary>
        public static AudioClip Breathing(float cycleSeconds = 3.6f, float volume = 0.5f)
        {
            int n = Mathf.CeilToInt(cycleSeconds * Rate);
            var data = new float[n];
            var rng = new System.Random(1234);
            float lp1 = 0f, lp2 = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = i / (float)n;
                // inhale 0–0.4, pause, exhale 0.5–0.95
                float env = 0f;
                if (t < 0.4f) env = Mathf.Sin(t / 0.4f * Mathf.PI) * 0.7f;
                else if (t > 0.5f && t < 0.95f) env = Mathf.Sin((t - 0.5f) / 0.45f * Mathf.PI);
                float white = (float)(rng.NextDouble() * 2 - 1);
                lp1 = Mathf.Lerp(lp1, white, 0.08f);
                lp2 = Mathf.Lerp(lp2, lp1, 0.15f);
                data[i] = lp2 * env * volume * 6f;
            }
            return Make("Breathing", data);
        }

        /// <summary>Rising rush of air (portal crossing): noise that opens up and swells, then cuts.</summary>
        public static AudioClip Swell(string name, float seconds, float volume = 0.5f)
        {
            int n = Mathf.CeilToInt(seconds * Rate);
            var data = new float[n];
            var rng = new System.Random(77);
            float lp = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = i / (float)n;
                float white = (float)(rng.NextDouble() * 2 - 1);
                lp = Mathf.Lerp(lp, white, Mathf.Lerp(0.02f, 0.5f, t * t)); // brighter as it swells
                float env = Mathf.Pow(t, 1.5f) * Mathf.Min(1f, (1f - t) * 12f);
                data[i] = lp * env * volume * 2.5f;
            }
            return Make(name, data);
        }

        /// <summary>Low growl: a falling sub tone roughened by slow noise modulation.</summary>
        public static AudioClip Growl(string name, float seconds, float volume = 0.6f)
        {
            int n = Mathf.CeilToInt(seconds * Rate);
            var data = new float[n];
            var rng = new System.Random(91);
            double phase = 0;
            float lp = 0f;
            for (int i = 0; i < n; i++)
            {
                float t = i / (float)n;
                float f = Mathf.Lerp(95f, 55f, t);
                phase += 2 * Mathf.PI * f / Rate;
                lp = Mathf.Lerp(lp, (float)(rng.NextDouble() * 2 - 1), 0.05f);
                float env = Mathf.Min(1f, t * 8f) * Mathf.Min(1f, (1f - t) * 4f);
                float saw = (float)(phase / (2 * Mathf.PI) % 1.0) * 2f - 1f;
                data[i] = (saw * 0.6f + lp * 3f) * (0.6f + 0.4f * Mathf.Sin(t * 60f)) * env * volume * 0.5f;
            }
            return Make(name, data);
        }

        /// <summary>One loopable lub-dub at about 70 bpm.</summary>
        public static AudioClip Heartbeat(float seconds = 0.86f, float volume = 0.8f)
        {
            int n = Mathf.CeilToInt(seconds * Rate);
            var data = new float[n];
            void Thump(float at, float amp)
            {
                int s0 = Mathf.FloorToInt(at * Rate);
                for (int i = s0; i < n && i < s0 + Rate / 6; i++)
                {
                    float tt = (i - s0) / (float)Rate;
                    data[i] += Mathf.Sin(2 * Mathf.PI * 52f * tt) * Mathf.Exp(-tt * 28f) * amp;
                }
            }
            Thump(0f, volume);
            Thump(0.28f, volume * 0.7f);
            return Make("Heartbeat", data);
        }

        private static AudioClip Make(string name, float[] data)
        {
            var clip = AudioClip.Create(name, data.Length, 1, Rate, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
