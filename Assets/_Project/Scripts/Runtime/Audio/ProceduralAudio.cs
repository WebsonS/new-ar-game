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

        private static AudioClip Make(string name, float[] data)
        {
            var clip = AudioClip.Create(name, data.Length, 1, Rate, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
