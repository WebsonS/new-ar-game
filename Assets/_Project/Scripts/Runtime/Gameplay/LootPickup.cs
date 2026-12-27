using System;
using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>A glowing shard that floats over the floor where a monster fell. Walk near it and it flies to you.</summary>
    public class LootPickup : MonoBehaviour
    {
        private const float PickupRadius = 0.75f;
        private const float MagnetRadius = 3.5f; // close by, it floats to the player: no hunting for drops on the floor
        private const float MagnetSpeed = 3f;

        private Camera _cam;
        private Transform _gem;
        private Material _mat;
        private Action _onPickup;
        private float _phase;
        private float _armedAt;

        public static LootPickup Create(Transform parent, Vector3 floorPos, Color color, MaterialLibrary mats, Camera cam, Action onPickup)
        {
            var go = new GameObject("Loot");
            go.transform.SetParent(parent, false);
            go.transform.position = floorPos;
            var p = go.AddComponent<LootPickup>();
            p._cam = cam;
            p._onPickup = onPickup;
            p._phase = UnityEngine.Random.value * 6f;
            p._armedAt = Time.time + 0.6f; // let it pop out before it can be collected

            p._mat = new Material(mats.monsterGlow);
            MaterialLibrary.SetColor(p._mat, color);
            MaterialLibrary.SetEmission(p._mat, color * 2.5f);
            var gem = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(gem.GetComponent<Collider>());
            gem.name = "Shard";
            gem.transform.SetParent(go.transform, false);
            gem.transform.localScale = new Vector3(0.09f, 0.2f, 0.09f);
            var r = gem.GetComponent<Renderer>();
            r.sharedMaterial = p._mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            p._gem = gem.transform;

            var light = new GameObject("Glow").AddComponent<Light>();
            light.transform.SetParent(go.transform, false);
            light.transform.localPosition = new Vector3(0f, 0.4f, 0f);
            light.type = LightType.Point;
            light.color = new Color(color.r, color.g, color.b) / Mathf.Max(0.01f, color.maxColorComponent);
            light.intensity = 1.2f;
            light.range = 1.6f;
            light.shadows = LightShadows.None;
            return p;
        }

        private void Update()
        {
            float t = Time.time + _phase;
            _gem.localPosition = new Vector3(0f, 0.45f + 0.06f * Mathf.Sin(t * 2f), 0f);
            _gem.localRotation = Quaternion.Euler(45f, t * 90f, 45f);
            if (Time.time < _armedAt || !_cam) return;
            var d = PlayerTarget.Position(_cam) - transform.position;
            d.y = 0f;
            if (d.sqrMagnitude > MagnetRadius * MagnetRadius) return;
            if (d.sqrMagnitude > PickupRadius * PickupRadius)
            {
                transform.position += Vector3.ClampMagnitude(d, MagnetSpeed * Time.deltaTime);
                return;
            }
            _onPickup?.Invoke();
            Destroy(gameObject);
        }

        private void OnDestroy()
        {
            if (_mat) Destroy(_mat);
        }
    }
}
