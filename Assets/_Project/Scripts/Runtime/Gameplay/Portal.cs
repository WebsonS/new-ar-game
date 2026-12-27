using System.Collections;
using MonarkX.Audio;
using MonarkX.Data;
using MonarkX.UI;
using UnityEngine;
using UnityEngine.UI;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// A Gate you walk through: jagged emissive rim, dark core with counter-rotating swirl rings, orbiting shards,
    /// inward-spiralling particles, a floor glow ring and a light. It "tears" open, brightens as you approach,
    /// and reports when the player's body crosses its plane inside the rim.
    /// </summary>
    public class Portal : MonoBehaviour
    {
        private Transform _visual, _core, _swirlA, _swirlB, _shardOrbit;
        private Material _rim, _coreMat, _inner, _particleMat;
        private Texture2D _dot;
        private ParticleSystem _motes;
        private Light _light;
        private Color _color;
        private float _radius;
        private float _k; // size relative to the standard 2.6 m Gate: jags, particles, light and label grow with it
        private bool _open;
        private bool _seenInFront;
        private float _approach;

        public float Radius => _radius;

        public static Portal Create(Pose pose, Color hdrColor, MaterialLibrary mats, float height)
        {
            var root = new GameObject("Gate");
            root.transform.SetPositionAndRotation(pose.position, pose.rotation);
            var p = root.AddComponent<Portal>();
            p._color = hdrColor;
            p._radius = height * 0.5f;
            float r = p._radius;
            float k = p._k = height / 2.6f;

            p._visual = new GameObject("Visual").transform;
            p._visual.SetParent(root.transform, false);
            p._visual.localPosition = new Vector3(0f, r, 0f);
            p._visual.localScale = new Vector3(0.03f, 0.001f, 1f);

            p._rim = new Material(mats.portalRim);
            MaterialLibrary.SetColor(p._rim, hdrColor);
            MaterialLibrary.SetEmission(p._rim, hdrColor * 1.5f);
            AddMesh(p._visual, "Rim", ProceduralMeshes.Ring(r * 0.9f, r, 72, 0.14f * k), p._rim);
            AddMesh(p._visual, "RimOuter", ProceduralMeshes.Ring(r * 1.0f, r * 1.04f, 48, 0.22f * k, 11), p._rim);

            p._coreMat = new Material(mats.portalCore);
            MaterialLibrary.SetEmission(p._coreMat, hdrColor * 0.15f);
            p._core = AddMesh(p._visual, "Core", ProceduralMeshes.Disc(r * 0.92f, 48), p._coreMat).transform;
            p._core.localPosition = new Vector3(0f, 0f, -0.01f);

            p._inner = new Material(mats.portalRim);
            MaterialLibrary.SetColor(p._inner, hdrColor);
            MaterialLibrary.SetEmission(p._inner, hdrColor * 0.6f);
            p._swirlA = new GameObject("SwirlA").transform;
            p._swirlA.SetParent(p._visual, false);
            p._swirlA.localPosition = new Vector3(0f, 0f, -0.02f);
            p._swirlB = new GameObject("SwirlB").transform;
            p._swirlB.SetParent(p._visual, false);
            p._swirlB.localPosition = new Vector3(0f, 0f, -0.03f);
            for (int i = 0; i < 4; i++)
            {
                float f = 0.25f + i * 0.17f;
                AddMesh(i % 2 == 0 ? p._swirlA : p._swirlB, "Swirl" + i,
                    ProceduralMeshes.Ring(r * f, r * (f + 0.035f), 40, 0.12f * k, 3 + i), p._inner);
            }

            p._shardOrbit = new GameObject("Shards").transform;
            p._shardOrbit.SetParent(p._visual, false);
            for (int i = 0; i < 14; i++)
            {
                var shard = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(shard.GetComponent<Collider>());
                shard.transform.SetParent(p._shardOrbit, false);
                float a = i / 14f * Mathf.PI * 2f;
                float d = r * (1.1f + 0.1f * Mathf.Sin(i * 1.7f));
                shard.transform.localPosition = new Vector3(Mathf.Cos(a) * d, Mathf.Sin(a) * d, 0f);
                shard.transform.localRotation = Quaternion.Euler(45f, 30f * i, 45f);
                shard.transform.localScale = new Vector3(0.05f, 0.18f, 0.05f) * (r / 1.1f);
                shard.GetComponent<Renderer>().sharedMaterial = p._rim;
            }

            // Floor glow under the Gate.
            var floorRing = AddMesh(root.transform, "FloorGlow", ProceduralMeshes.Ring(r * 0.5f, r * 0.62f, 48, 0.05f * k, 9), p._inner);
            floorRing.transform.localPosition = new Vector3(0f, 0.01f, 0f);
            floorRing.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            floorRing.transform.localScale = new Vector3(1f, 0.45f, 1f);

            p.BuildParticles(mats.portalParticle);

            var lightGo = new GameObject("GateLight");
            lightGo.transform.SetParent(root.transform, false);
            lightGo.transform.localPosition = new Vector3(0f, r, 0.6f * k);
            p._light = lightGo.AddComponent<Light>();
            p._light.type = LightType.Point;
            p._light.color = Normalised(hdrColor);
            p._light.range = 5f * k; // the 50× Gate lights the cavern around it
            p._light.intensity = 0f;
            p._light.shadows = LightShadows.None;
            return p;
        }

        private void BuildParticles(Material template)
        {
            var go = new GameObject("Motes");
            go.transform.SetParent(_visual, false);
            go.transform.localPosition = new Vector3(0f, 0f, -0.05f);
            _motes = go.AddComponent<ParticleSystem>();
            _motes.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);

            var main = _motes.main;
            main.playOnAwake = false;
            main.loop = true;
            main.duration = 2f;
            main.startLifetime = 1.4f;
            main.startSpeed = 0f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.025f * _k, 0.07f * _k);
            main.startColor = Normalised(_color);
            main.simulationSpace = ParticleSystemSimulationSpace.Local;
            main.maxParticles = Mathf.RoundToInt(240 * Mathf.Min(_k, 2.5f));
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;

            var emission = _motes.emission;
            emission.rateOverTime = 90f * Mathf.Min(_k, 2.5f);

            var shape = _motes.shape;
            shape.shapeType = ParticleSystemShapeType.Circle; // circle in the local XY plane = the Gate's face
            shape.radius = _radius * 1.05f;
            shape.radiusThickness = 0.1f;

            var vel = _motes.velocityOverLifetime;
            vel.enabled = true;
            vel.space = ParticleSystemSimulationSpace.Local;
            vel.radial = new ParticleSystem.MinMaxCurve(-_radius * 0.65f); // pulled into the core
            vel.orbitalZ = new ParticleSystem.MinMaxCurve(1.6f);              // while swirling

            var col = _motes.colorOverLifetime;
            col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.2f), new GradientAlphaKey(0f, 1f) });
            col.color = g;

            _dot = SoftDot(32);
            _particleMat = new Material(template);
            if (_particleMat.HasProperty("_BaseMap")) _particleMat.SetTexture("_BaseMap", _dot);
            if (_particleMat.HasProperty("_MainTex")) _particleMat.SetTexture("_MainTex", _dot);
            var pr = go.GetComponent<ParticleSystemRenderer>();
            pr.sharedMaterial = _particleMat;
            pr.renderMode = ParticleSystemRenderMode.Billboard;
            pr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private static Texture2D SoftDot(int size)
        {
            var tex = new Texture2D(size, size, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[size * size];
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float dx = (x + 0.5f) / size * 2f - 1f, dy = (y + 0.5f) / size * 2f - 1f;
                float a = Mathf.Clamp01(1f - Mathf.Sqrt(dx * dx + dy * dy));
                px[y * size + x] = new Color32(255, 255, 255, (byte)(a * a * 255));
            }
            tex.SetPixels32(px);
            tex.Apply();
            return tex;
        }

        private static MeshRenderer AddMesh(Transform parent, string name, Mesh mesh, Material mat)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return mr;
        }

        private static Color Normalised(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m);
        }

        /// <summary>World-space label above the Gate (rank and boss name).</summary>
        public void SetLabel(string text, Color color)
        {
            var go = new GameObject("Label", typeof(RectTransform), typeof(Canvas));
            go.transform.SetParent(transform, false);
            go.transform.localPosition = new Vector3(0f, _radius * 2f + 0.3f, 0f);
            go.transform.localRotation = Quaternion.Euler(0f, 180f, 0f); // the Gate's +Z faces the player; text must face them too
            go.transform.localScale = Vector3.one * (0.0025f * _k);
            go.GetComponent<Canvas>().renderMode = RenderMode.WorldSpace;
            ((RectTransform)go.transform).sizeDelta = new Vector2(600, 160);
            var t = UIFactory.Label(go.transform, "Text", text, 56, TextAnchor.MiddleCenter, Normalised(color));
            UIFactory.Stretch(t.rectTransform);
            t.fontStyle = FontStyle.Bold;
            t.gameObject.AddComponent<Shadow>().effectDistance = new Vector2(2, -2);
        }

        /// <summary>Crack appears (vertical line), then tears wide with an overshoot.</summary>
        public IEnumerator Open(AudioHub audio)
        {
            if (audio) audio.Play(Sfx.PortalTear);
            float t = 0f;
            const float crack = 0.7f;
            while (t < crack)
            {
                t += Time.deltaTime;
                float k = Mathf.SmoothStep(0f, 1f, t / crack);
                _visual.localScale = new Vector3(0.03f, k, 1f);
                _light.intensity = k;
                yield return null;
            }
            yield return new WaitForSeconds(0.25f);
            _motes.Play();
            t = 0f;
            const float tear = 1.0f;
            while (t < tear)
            {
                t += Time.deltaTime;
                float k = EaseOutBack(Mathf.Clamp01(t / tear));
                _visual.localScale = new Vector3(Mathf.LerpUnclamped(0.03f, 1f, k), 1f, 1f);
                _light.intensity = 1f + k * 1.5f;
                yield return null;
            }
            _visual.localScale = Vector3.one;
            _open = true;
        }

        /// <summary>Fully open at once (it opened while the player was unconscious).</summary>
        public void OpenInstant()
        {
            _visual.localScale = Vector3.one;
            _light.intensity = 2.5f;
            _motes.Play();
            _open = true;
        }

        public IEnumerator Close()
        {
            _open = false;
            _motes.Stop(true, ParticleSystemStopBehavior.StopEmitting);
            float t = 0f;
            const float d = 0.8f;
            var start = _visual.localScale;
            while (t < d)
            {
                t += Time.deltaTime;
                float k = Mathf.SmoothStep(0f, 1f, t / d);
                _visual.localScale = Vector3.Lerp(start, new Vector3(0.02f, 0f, 1f), k);
                _light.intensity = Mathf.Lerp(2.5f, 0f, k);
                yield return null;
            }
            Destroy(gameObject);
        }

        /// <summary>
        /// True once the body (camera, or the debug avatar) has been in front of the Gate and then passes its plane
        /// inside the rim. Call every frame.
        /// </summary>
        public bool CheckCrossing(Vector3 body)
        {
            if (!_open) return false;
            var local = transform.InverseTransformPoint(body); // +Z points out of the Gate toward where the player stood
            bool withinRim = Mathf.Abs(local.x) < _radius * 0.85f;
            _approach = Mathf.Clamp01(1f - local.z / (2f * _k)) * (withinRim ? 1f : 0.4f);
            if (local.z > 0.3f) _seenInFront = true;
            return _seenInFront && withinRim && local.z < 0.05f && local.z > -1.5f;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (_core) _core.Rotate(0f, 0f, 40f * dt, Space.Self);
            if (_swirlA) _swirlA.Rotate(0f, 0f, (70f + 90f * _approach) * dt, Space.Self);
            if (_swirlB) _swirlB.Rotate(0f, 0f, -(45f + 60f * _approach) * dt, Space.Self);
            if (_shardOrbit) _shardOrbit.Rotate(0f, 0f, -12f * dt, Space.Self);
            if (_rim)
            {
                float pulse = 1.3f + 0.3f * Mathf.Sin(Time.time * 2.2f) + 1.2f * _approach; // < 3 Hz, no strobing
                MaterialLibrary.SetEmission(_rim, _color * pulse);
            }
            if (_open && _light) _light.intensity = 2.5f + 1.5f * _approach;
        }

        private static float EaseOutBack(float x)
        {
            const float c1 = 1.70158f;
            const float c3 = c1 + 1f;
            return 1f + c3 * Mathf.Pow(x - 1f, 3f) + c1 * Mathf.Pow(x - 1f, 2f);
        }

        private void OnDestroy()
        {
            if (_rim) Destroy(_rim);
            if (_coreMat) Destroy(_coreMat);
            if (_inner) Destroy(_inner);
            if (_particleMat) Destroy(_particleMat);
            if (_dot) Destroy(_dot);
        }
    }
}
