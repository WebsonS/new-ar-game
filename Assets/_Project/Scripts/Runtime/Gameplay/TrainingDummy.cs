using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// The tutorial's training crystal: a tall glowing crystal on a stone foot that you punch. It can't be hurt or
    /// staggered, counts the punches that land, and wobbles and flashes with each one.
    /// </summary>
    public class TrainingDummy : Combatant
    {
        private Transform _crystal;
        private Material _glowMat;
        private Color _glow;
        private float _wobble;

        public int Hits { get; private set; }
        public override bool IsAlive => true;
        public override bool IsStaggered => false;
        protected override bool Armored => true;
        protected override bool ShowsBar => false;

        public static TrainingDummy Create(Transform parent, Vector3 floorPos, Vector3 facePlayer, MaterialLibrary mats, Color glow)
        {
            var root = new GameObject("TrainingCrystal");
            root.transform.SetParent(parent, false);
            facePlayer.y = 0f;
            root.transform.SetPositionAndRotation(floorPos,
                Quaternion.LookRotation(facePlayer.sqrMagnitude > 0.001f ? facePlayer.normalized : Vector3.forward, Vector3.up));
            var d = root.AddComponent<TrainingDummy>();
            d.DisplayName = "Training Crystal";
            d.Height = 1.8f;
            d.FloorY = floorPos.y;
            d.MaxHp = d.Hp = 9999;
            d.Poise = new PoiseMeter(99999f, 0f, 0f);
            d.SetHurtBox(-0.4f, 0.4f, -0.4f, 0.4f);
            d._glow = glow;
            d._glowMat = new Material(mats.monsterGlow);
            MaterialLibrary.SetColor(d._glowMat, glow * 0.16f); // glow is an HDR colour: at full strength the crystal was a white slab

            Part(root.transform, PrimitiveType.Cylinder, new Vector3(0f, 0.12f, 0f), new Vector3(0.8f, 0.12f, 0.8f), mats.monsterBody);
            d._crystal = Part(root.transform, PrimitiveType.Cube, new Vector3(0f, 0.95f, 0f), new Vector3(0.45f, 1.5f, 0.45f), d._glowMat);
            d._crystal.localRotation = Quaternion.Euler(0f, 45f, 0f);
            return d;
        }

        private static Transform Part(Transform parent, PrimitiveType type, Vector3 pos, Vector3 scale, Material mat)
        {
            var go = GameObject.CreatePrimitive(type);
            Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.localPosition = pos;
            go.transform.localScale = scale;
            go.GetComponent<Renderer>().sharedMaterial = mat;
            return go.transform;
        }

        private void Update()
        {
            HitFlash = Mathf.Max(0f, HitFlash - Time.deltaTime * 3f);
            _wobble = Mathf.Max(0f, _wobble - Time.deltaTime * 2.5f);
            _crystal.localRotation = Quaternion.Euler(Mathf.Sin(Time.time * 30f) * 12f * _wobble, 45f, 0f);
            MaterialLibrary.SetEmission(_glowMat, _glow * (0.1f + 0.5f * HitFlash));
        }

        protected override void OnPunched()
        {
            Hits++;
            Hp = MaxHp;
            _wobble = 1f;
        }

        protected override void StartStagger() { }
        protected override void Die() { }
        protected override Vector3 Constrain(Vector3 from, Vector3 to) => to;

        protected override void OnDestroy()
        {
            if (_glowMat) Destroy(_glowMat);
            base.OnDestroy();
        }
    }
}
