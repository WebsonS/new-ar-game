using System.Collections.Generic;
using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Fallback Shardmaw when Art/Shardmaw/Shardmaw.fbx is not imported: a hunched primitive giant (~2.5 m)
    /// whose pose is keyframed per clip with the same timings as the real animations, so the fight reads the same.
    /// </summary>
    public class ProceduralShardmaw : MonoBehaviour
    {
        private struct Pose
        {
            public float hipY, lean, twist, head, rP, rR, rE, lP, lR, lE, shards;

            public static Pose Lerp(Pose a, Pose b, float t) => new Pose
            {
                hipY = Mathf.Lerp(a.hipY, b.hipY, t), lean = Mathf.Lerp(a.lean, b.lean, t),
                twist = Mathf.Lerp(a.twist, b.twist, t), head = Mathf.Lerp(a.head, b.head, t),
                rP = Mathf.Lerp(a.rP, b.rP, t), rR = Mathf.Lerp(a.rR, b.rR, t), rE = Mathf.Lerp(a.rE, b.rE, t),
                lP = Mathf.Lerp(a.lP, b.lP, t), lR = Mathf.Lerp(a.lR, b.lR, t), lE = Mathf.Lerp(a.lE, b.lE, t),
                shards = Mathf.Lerp(a.shards, b.shards, t)
            };

            /// <summary>Same pose done with the other arm.</summary>
            public Pose Mirror() => new Pose
            {
                hipY = hipY, lean = lean, twist = -twist, head = head, shards = shards,
                rP = lP, rR = -lR, rE = lE, lP = rP, lR = -rR, lE = rE
            };
        }

        private static readonly Pose Rest = new Pose
            { lean = 20, head = -12, rP = 8, rR = 8, rE = -20, lP = 8, lR = -8, lE = -20, shards = 1 };

        private static Pose P(float hipY, float lean, float twist, float head, float rP, float rR, float rE,
            float lP, float lR, float lE, float shards = 1f) =>
            new Pose { hipY = hipY, lean = lean, twist = twist, head = head, rP = rP, rR = rR, rE = rE, lP = lP, lR = lR, lE = lE, shards = shards };

        // Right-hand swipe: raise up and out to the right, then sweep across the front to the left.
        private static readonly Pose SwipeWind = P(0, 10, 32, -15, -110, 60, -30, 10, -10, -20);
        private static readonly Pose SwipeHold = P(-0.05f, 8, 40, -15, -128, 72, -25, 12, -12, -20);
        private static readonly Pose SwipeMid = P(-0.05f, 30, 0, -10, -80, 0, -10, 12, -12, -20);
        private static readonly Pose SwipeEnd = P(-0.08f, 36, -38, -8, -40, -50, -10, 14, -12, -20);
        private static readonly Pose ArmsUp = P(0, -10, 0, -25, -150, 20, -15, -150, -20, -15);
        private static readonly Pose ArmsUpHigh = P(0.03f, -15, 0, -28, -168, 18, -10, -168, -18, -10);
        private static readonly Pose Smash = P(-0.2f, 60, 0, 10, 35, 10, 0, 35, -10, 0);

        private static readonly Dictionary<string, (float t, Pose p)[]> Clips = new Dictionary<string, (float, Pose)[]>
        {
            ["SwipeR"] = new[] { (0f, Rest), (0.6f, SwipeWind), (0.9f, SwipeHold), (1.0f, SwipeMid), (1.1f, SwipeEnd), (1.4f, SwipeEnd), (1.8f, Rest) },
            ["SwipeL"] = new[] { (0f, Rest), (0.6f, SwipeWind.Mirror()), (0.9f, SwipeHold.Mirror()), (1.0f, SwipeMid.Mirror()), (1.1f, SwipeEnd.Mirror()), (1.4f, SwipeEnd.Mirror()), (1.8f, Rest) },
            ["Combo3"] = new[]
            {
                (0f, Rest), (0.5f, SwipeWind.Mirror()), (0.75f, SwipeHold.Mirror()), (0.82f, SwipeMid.Mirror()), (0.9f, SwipeEnd.Mirror()),
                (1.05f, SwipeWind), (1.3f, SwipeHold), (1.37f, SwipeMid), (1.45f, SwipeEnd),
                (1.9f, ArmsUp), (2.3f, ArmsUpHigh), (2.4f, Smash), (2.5f, Smash), (3.0f, P(-0.1f, 40, 0, 0, 20, 10, -10, 20, -10, -10)), (3.4f, Rest)
            },
            ["Slam"] = new[] { (0f, Rest), (1.2f, ArmsUp), (1.6f, ArmsUpHigh), (1.7f, Smash), (1.8f, Smash), (2.4f, P(-0.1f, 40, 0, 0, 20, 10, -10, 20, -10, -10)), (3.0f, Rest) },
            ["Lunge"] = new[]
            {
                (0f, Rest), (0.6f, P(-0.25f, 40, 0, -30, 50, 15, -30, 50, -15, -30)), (0.8f, P(-0.3f, 45, 0, -32, 60, 15, -30, 60, -15, -30)),
                (0.95f, P(-0.05f, 65, 0, -40, -90, 10, 0, -90, -10, 0)), (1.1f, P(-0.05f, 65, 0, -40, -90, 10, 0, -90, -10, 0)),
                (1.5f, P(0, 35, 0, -15, -10, 10, -20, -10, -10, -20)), (2.0f, Rest)
            },
            ["ShardBurst"] = new[]
            {
                (0f, Rest), (0.9f, P(-0.3f, 55, 0, 10, -40, -40, -60, -40, 40, -60, 0.6f)), (1.2f, P(-0.35f, 60, 0, 15, -45, -45, -70, -45, 45, -70, 0.45f)),
                (1.3f, P(0.05f, -20, 0, -40, -60, 90, 0, -60, -90, 0, 1.9f)), (1.5f, P(0.05f, -20, 0, -40, -60, 90, 0, -60, -90, 0, 1.9f)),
                (2.0f, P(0, 10, 0, -15, -10, 30, -15, -10, -30, -15, 1.2f)), (2.4f, Rest)
            },
            ["Roar"] = new[] { (0f, Rest), (0.5f, P(0.05f, -15, 0, -45, -30, 70, -20, -30, -70, -20, 1.3f)), (2.0f, P(0.05f, -15, 0, -45, -30, 70, -20, -30, -70, -20, 1.3f)), (2.5f, Rest) },
            ["Stagger"] = new[] { (0f, Rest), (0.2f, P(-0.1f, -22, 10, 25, 30, 35, -10, 30, -35, -10)), (0.9f, P(-0.15f, -10, -5, 15, 20, 25, -15, 20, -25, -15)), (1.5f, Rest) },
            ["Death"] = new[] { (0f, Rest), (0.5f, P(0, -25, 0, 25, 30, 40, -10, 30, -40, -10)), (1.4f, P(-0.55f, 45, 10, 10, 20, 15, -20, 20, -15, -20)), (2.4f, P(-0.9f, 80, 15, 20, 10, 10, -10, 10, -10, -10, 0.5f)), (3.0f, P(-0.95f, 85, 15, 20, 10, 10, -10, 10, -10, -10, 0.3f)) },
        };

        private Transform _hips, _torso, _head, _armR, _elbowR, _armL, _elbowL, _legR, _legL, _shards;
        private string _clip = BossClips.Idle;
        private float _t;
        private float _rootHeight = 1f;

        public float Speed { get; set; } = 1f;

        public static ProceduralShardmaw Build(Transform parent, Material body, Material glow, float height)
        {
            var root = new GameObject("ShardmawPlaceholder").transform;
            root.SetParent(parent, false);
            var s = root.gameObject.AddComponent<ProceduralShardmaw>();

            s._legR = Pivot("LegR", root, new Vector3(0.3f, 1f, 0f));
            s._legL = Pivot("LegL", root, new Vector3(-0.3f, 1f, 0f));
            foreach (var leg in new[] { s._legR, s._legL })
            {
                Part(PrimitiveType.Cube, leg, new Vector3(0f, -0.3f, 0f), new Vector3(8, 0, 0), new Vector3(0.36f, 0.62f, 0.4f), body);
                Part(PrimitiveType.Cube, leg, new Vector3(0f, -0.78f, 0.05f), new Vector3(-6, 0, 0), new Vector3(0.3f, 0.5f, 0.34f), body);
                Part(PrimitiveType.Cube, leg, new Vector3(0f, -0.97f, 0.14f), Vector3.zero, new Vector3(0.36f, 0.08f, 0.5f), body); // foot
            }

            s._hips = Pivot("Hips", root, new Vector3(0f, 1f, 0f));
            Part(PrimitiveType.Cube, s._hips, Vector3.zero, new Vector3(0, 45, 0), new Vector3(0.6f, 0.35f, 0.6f), body);
            s._torso = Pivot("Torso", s._hips, new Vector3(0f, 0.1f, 0f));
            Part(PrimitiveType.Cube, s._torso, new Vector3(0f, 0.15f, 0f), Vector3.zero, new Vector3(0.75f, 0.5f, 0.55f), body);       // belly
            Part(PrimitiveType.Cube, s._torso, new Vector3(0f, 0.6f, 0.05f), new Vector3(-6, 0, 0), new Vector3(1.05f, 0.75f, 0.72f), body); // chest
            Part(PrimitiveType.Cube, s._torso, new Vector3(0.58f, 0.92f, 0f), new Vector3(0, 0, -28), new Vector3(0.5f, 0.22f, 0.6f), body); // shoulder plates
            Part(PrimitiveType.Cube, s._torso, new Vector3(-0.58f, 0.92f, 0f), new Vector3(0, 0, 28), new Vector3(0.5f, 0.22f, 0.6f), body);
            Part(PrimitiveType.Cube, s._torso, new Vector3(0.1f, 0.62f, 0.42f), new Vector3(0, 0, 25), new Vector3(0.04f, 0.5f, 0.02f), glow); // chest cracks
            Part(PrimitiveType.Cube, s._torso, new Vector3(-0.16f, 0.5f, 0.42f), new Vector3(0, 0, -35), new Vector3(0.03f, 0.35f, 0.02f), glow);
            Part(PrimitiveType.Cube, s._torso, new Vector3(0.02f, 0.25f, 0.3f), new Vector3(0, 0, 70), new Vector3(0.03f, 0.3f, 0.02f), glow);

            s._shards = Pivot("BackShards", s._torso, new Vector3(0f, 0.75f, -0.35f));
            for (int i = 0; i < 7; i++)
            {
                float x = (i - 3) * 0.14f;
                float h = 0.35f + 0.25f * (1f - Mathf.Abs(i - 3) / 3f);
                Part(PrimitiveType.Cube, s._shards, new Vector3(x, h * 0.4f, -0.05f * (3 - Mathf.Abs(i - 3))),
                    new Vector3(-35, x * 40f, 45), new Vector3(0.08f, h, 0.08f), glow);
            }

            s._head = Pivot("Head", s._torso, new Vector3(0f, 1.0f, 0.3f));
            Part(PrimitiveType.Cube, s._head, new Vector3(0f, 0.12f, 0.15f), new Vector3(8, 0, 0), new Vector3(0.46f, 0.36f, 0.52f), body);   // skull
            Part(PrimitiveType.Cube, s._head, new Vector3(0f, -0.06f, 0.42f), new Vector3(14, 0, 0), new Vector3(0.38f, 0.16f, 0.36f), body); // jaw
            Part(PrimitiveType.Cube, s._head, new Vector3(0f, 0.02f, 0.5f), Vector3.zero, new Vector3(0.3f, 0.02f, 0.2f), glow);              // mouth glow
            Part(PrimitiveType.Cube, s._head, new Vector3(0.2f, 0.34f, -0.02f), new Vector3(-40, 0, -20), new Vector3(0.1f, 0.42f, 0.12f), body); // horns
            Part(PrimitiveType.Cube, s._head, new Vector3(-0.2f, 0.34f, -0.02f), new Vector3(-40, 0, 20), new Vector3(0.1f, 0.42f, 0.12f), body);
            Part(PrimitiveType.Cube, s._head, new Vector3(0.12f, 0.17f, 0.42f), new Vector3(0, 0, -12), new Vector3(0.11f, 0.035f, 0.02f), glow); // slit eyes
            Part(PrimitiveType.Cube, s._head, new Vector3(-0.12f, 0.17f, 0.42f), new Vector3(0, 0, 12), new Vector3(0.11f, 0.035f, 0.02f), glow);

            (s._armR, s._elbowR) = BuildArm("R", s._torso, 1f, body, glow);
            (s._armL, s._elbowL) = BuildArm("L", s._torso, -1f, body, glow);

            // Normalise to the requested height (the build above stands about 2.45 m).
            root.localScale = Vector3.one * (height / 2.45f);
            s.Apply(Rest);
            return s;
        }

        private static (Transform shoulder, Transform elbow) BuildArm(string side, Transform torso, float sign, Material body, Material glow)
        {
            var shoulder = Pivot("Shoulder" + side, torso, new Vector3(0.66f * sign, 0.85f, 0f));
            Part(PrimitiveType.Cube, shoulder, new Vector3(0f, -0.35f, 0f), Vector3.zero, new Vector3(0.3f, 0.75f, 0.3f), body);
            var elbow = Pivot("Elbow" + side, shoulder, new Vector3(0f, -0.72f, 0f));
            Part(PrimitiveType.Cube, elbow, new Vector3(0f, -0.35f, 0.02f), Vector3.zero, new Vector3(0.34f, 0.75f, 0.34f), body);
            Part(PrimitiveType.Cube, elbow, new Vector3(0.12f * sign, -0.3f, 0.1f), new Vector3(0, 0, 10 * sign), new Vector3(0.03f, 0.45f, 0.02f), glow);
            for (int i = 0; i < 3; i++)
                Part(PrimitiveType.Cube, elbow, new Vector3((i - 1) * 0.1f, -0.85f, 0.08f), new Vector3(-20, 0, (i - 1) * 12f),
                    new Vector3(0.06f, 0.36f, 0.06f), glow); // claws
            return (shoulder, elbow);
        }

        /// <summary>Starts a clip from its first frame (also when it is already playing).</summary>
        public void Play(string clip)
        {
            _clip = clip;
            _t = 0f;
        }

        private void Update()
        {
            _t += Time.deltaTime * Speed;
            Pose pose;
            if (Clips.TryGetValue(_clip, out var keys))
            {
                pose = Sample(keys, _t);
                _legR.localRotation = _legL.localRotation = Quaternion.identity;
            }
            else
            {
                // Idle / Stalk loops
                pose = Rest;
                bool stalk = _clip == BossClips.Stalk;
                float breathe = Mathf.Sin(_t * (stalk ? 7.85f : 3.14f));
                pose.lean += breathe * (stalk ? 3f : 2f);
                pose.hipY = stalk ? -0.06f * Mathf.Abs(breathe) : 0.01f * breathe;
                pose.rP += breathe * (stalk ? 18f : 3f);
                pose.lP -= breathe * (stalk ? 18f : 3f);
                float legs = stalk ? breathe * 22f : 0f;
                _legR.localRotation = Quaternion.Euler(legs, 0, 0);
                _legL.localRotation = Quaternion.Euler(-legs, 0, 0);
            }
            if (_clip == BossClips.Roar && _t > 0.5f && _t < 2f) pose.head += Mathf.Sin(_t * 40f) * 3f; // jaw tremor
            Apply(pose);
        }

        private static Pose Sample((float t, Pose p)[] keys, float t)
        {
            if (t <= keys[0].t) return keys[0].p;
            for (int i = 1; i < keys.Length; i++)
            {
                if (t > keys[i].t) continue;
                float k = Mathf.InverseLerp(keys[i - 1].t, keys[i].t, t);
                return Pose.Lerp(keys[i - 1].p, keys[i].p, Mathf.SmoothStep(0f, 1f, k));
            }
            return keys[keys.Length - 1].p;
        }

        private void Apply(Pose p)
        {
            _hips.localPosition = new Vector3(0f, _rootHeight + p.hipY, 0f);
            float legScale = Mathf.Clamp(1f + p.hipY, 0.15f, 1.1f); // crude knee bend: legs shorten when crouching
            _legR.localScale = _legL.localScale = new Vector3(1f, legScale, 1f);
            _legR.localPosition = new Vector3(0.3f, _rootHeight + p.hipY * 0.2f, 0f);
            _legL.localPosition = new Vector3(-0.3f, _rootHeight + p.hipY * 0.2f, 0f);
            _torso.localRotation = Quaternion.Euler(p.lean, p.twist, 0f);
            _head.localRotation = Quaternion.Euler(p.head, -p.twist * 0.4f, 0f);
            _armR.localRotation = Quaternion.Euler(p.rP, 0f, p.rR);
            _elbowR.localRotation = Quaternion.Euler(p.rE, 0f, 0f);
            _armL.localRotation = Quaternion.Euler(p.lP, 0f, p.lR);
            _elbowL.localRotation = Quaternion.Euler(p.lE, 0f, 0f);
            _shards.localScale = Vector3.one * p.shards;
        }

        private static Transform Pivot(string name, Transform parent, Vector3 pos)
        {
            var t = new GameObject(name).transform;
            t.SetParent(parent, false);
            t.localPosition = pos;
            return t;
        }

        private static void Part(PrimitiveType type, Transform parent, Vector3 pos, Vector3 euler, Vector3 scale, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            var c = go.GetComponent<Collider>();
            if (c) Destroy(c);
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localRotation = Quaternion.Euler(euler);
            go.transform.localScale = scale;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }
    }
}
