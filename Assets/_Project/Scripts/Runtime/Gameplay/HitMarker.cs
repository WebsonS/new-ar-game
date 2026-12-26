using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>A short-lived glowing ball that swells and fades: a spark where a punch lands, a grey puff where it whiffs.</summary>
    public class HitMarker : MonoBehaviour
    {
        private Material _mat;
        private Color _color;
        private float _from, _to, _life, _t;

        public static void Spawn(Vector3 position, Color color, float fromSize, float toSize, float life)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Destroy(go.GetComponent<Collider>());
            go.name = "HitMarker";
            go.transform.position = position;
            var m = go.AddComponent<HitMarker>();
            m._mat = MaterialLibrary.CreateTransparent("MX_HitMarker", color);
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = m._mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            m._color = color;
            m._from = fromSize;
            m._to = toSize;
            m._life = Mathf.Max(0.05f, life);
            go.transform.localScale = Vector3.one * fromSize;
        }

        private void Update()
        {
            _t += Time.deltaTime;
            float k = Mathf.Clamp01(_t / _life);
            transform.localScale = Vector3.one * Mathf.Lerp(_from, _to, 1f - (1f - k) * (1f - k));
            MaterialLibrary.SetColor(_mat, new Color(_color.r, _color.g, _color.b, _color.a * (1f - k)));
            if (k >= 1f) Destroy(gameObject);
        }

        private void OnDestroy()
        {
            if (_mat) Destroy(_mat);
        }
    }
}
