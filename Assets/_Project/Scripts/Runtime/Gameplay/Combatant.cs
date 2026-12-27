using System.Collections.Generic;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Souls-rules body shared by the Gate boss and the hall monsters: HP, poise and stagger, attack execution
    /// against the player's body (stops turning trackLead s before each hit, zone locked where it stood, hit during
    /// the active window, "DODGED" if you were inside at lock-on and got out), cracks that brighten and a floor marker
    /// as telegraph, model + Animator (state names = clip names) or the procedural Shardmaw. Subclasses are the brains.
    /// Punches land on a hurt box: the model's footprint (measured once at spawn) with its full height, so aiming
    /// anywhere at the body from head to feet counts.
    /// </summary>
    public abstract class Combatant : MonoBehaviour
    {
        /// <summary>Every live combatant, for punch targeting.</summary>
        public static readonly List<Combatant> All = new List<Combatant>();

        private const float TelegraphShow = 0.9f; // hit-zone marker and glow ramp start this long before a hit
        private const float SinkSeconds = 1.5f;
        private const float ModelGlow = 0.3f; // the imported emission maps are bright: at full strength bloom turns the whole body white

        protected PlayerCombat Player;
        protected Camera Cam;
        protected AudioHub Audio;
        protected Transform Model;
        private Transform _lift;
        private int _settleFrames;
        private float _base; // standing-pose offset that puts the feet on the floor
        private float _slack; // how far the renderer's loose bounds reach below the real mesh (0.25 m on the Shardmaw)
        private static Mesh _baked;
        private static readonly System.Collections.Generic.List<Vector3> _verts = new System.Collections.Generic.List<Vector3>();

        /// <summary>World height of the lowest real vertex in this frame's pose (slow: standing pose and death only).</summary>
        private float ExactMin()
        {
            if (!_baked) _baked = new Mesh { name = "FloorProbe" };
            float min = float.MaxValue;
            foreach (var sk in _skins)
            {
                if (!sk || !sk.enabled) continue;
                sk.BakeMesh(_baked, true);
                _baked.GetVertices(_verts);
                var m = sk.transform.localToWorldMatrix;
                for (int i = 0; i < _verts.Count; i++) min = Mathf.Min(min, m.MultiplyPoint3x4(_verts[i]).y);
            }
            return min;
        }
        private SkinnedMeshRenderer[] _skins;

        /// <summary>Some clips (Stagger, Death, Lunge) dip limbs below the floor: lift the body just enough to keep them above it.
        /// Runs after the Animator, so the skinned bounds match this frame's pose. Skipped while the body sinks on death.</summary>
        /// <summary>Darkens the imported base colour (instanced materials, so only this combatant).</summary>
        public void TintBody(float k)
        {
            if (!_lift) return; // procedural body already uses the dark library material
            foreach (var r in _lift.GetComponentsInChildren<Renderer>())
            foreach (var m in r.materials)
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", m.GetColor("_BaseColor") * new Color(k, k, k, 1f));
        }

        protected virtual void LateUpdate()
        {
            if (!_lift || _skins == null || _skins.Length == 0) return;
            // Read the bounds before moving the lift: they include the current lift, so take it off exactly once.
            float min = float.MaxValue;
            foreach (var sk in _skins)
                if (sk && sk.enabled) min = Mathf.Min(min, sk.bounds.min.y);
            min -= _lift.localPosition.y;
            if (min > 1e5f) return;
            // Once the animator has posed it (a few frames in), seat the lowest point of its standing pose on the floor, up OR
            // down: a pivot above the feet left the Shardmaw hovering, and the old lift only ever pushed up.
            bool onPurpose = Model.localPosition.y < -0.01f; // emerging from or sinking into the floor
            if (!IsAlive)
            {
                // the fall: follow the real mesh, or the loose bounds push the body up to 0.65 m in the air
                if (onPurpose || Time.frameCount % 2 != 0) return;
                float y = _lift.localPosition.y, want = y + FloorY - ExactMin();
                _lift.localPosition = new Vector3(0f, Mathf.Clamp(Mathf.MoveTowards(y, want, 4f * Time.deltaTime), -2f, 2f), 0f);
                return;
            }
            if (_settleFrames < 3 && !onPurpose)
            {
                _settleFrames++;
                float exact = ExactMin() - _lift.localPosition.y;
                _slack = exact - min;
                _base = FloorY - exact;
            }
            float effMin = min + _slack + _base;
            float extra = !onPurpose && effMin < FloorY - 0.02f ? Mathf.Min(FloorY - effMin, 2f) : 0f; // a pose dips a limb under
            _lift.localPosition = new Vector3(0f, Mathf.Clamp(_base, -2f, 2f) + extra, 0f);
        }
        protected Animator Anim;
        protected ProceduralShardmaw Proc;
        protected Color CrackColor;
        protected float Height;
        protected float TurnSpeed = 150f;
        protected float FloorY;
        protected BossAttack[] Attacks;
        protected PoiseMeter Poise;
        protected int Hp, MaxHp;
        protected float AttackPower;
        protected float T, PrevT;
        protected int AttackIndex = -1, LastAttack = -1;
        protected float HitFlash;
        protected readonly System.Random Rng = new System.Random();

        private readonly List<Material> _glowMats = new List<Material>();
        private readonly HashSet<string> _missingStates = new HashSet<string>();
        private Light _light;
        private MeshRenderer _decal;
        private MeshFilter _decalFilter;
        private Material _decalMat;
        private readonly Dictionary<int, Mesh> _decalMeshes = new Dictionary<int, Mesh>();
        private bool[] _locked, _done, _insideAtLock;
        private float _hurtMinX = -0.4f, _hurtMaxX = 0.4f, _hurtMinZ = -0.4f, _hurtMaxZ = 0.4f;
        private Vector3[] _origin, _forward;
        private string _clip;

        public int Defense { get; protected set; }
        public string DisplayName { get; protected set; }
        public int XpReward { get; protected set; }
        public bool DeathFinished { get; protected set; }
        /// <summary>Top of the body above its floor (the hurt box height).</summary>
        public float BodyTop => Height;
        public abstract bool IsAlive { get; }
        public abstract bool IsStaggered { get; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetAll() => All.Clear();

        protected virtual void OnEnable()
        {
            All.Add(this);
            _clip = null; // a re-enabled Animator starts over in its default state: let the next Play go through
        }
        protected virtual void OnDisable() => All.Remove(this);

        /// <summary>Model (imported prefab normalised to height, or the procedural Shardmaw), crack light and floor marker.</summary>
        protected void BuildBody(GameObject prefab, MaterialLibrary mats, PlayerCombat player, Camera cam, AudioHub audio,
            Color crackColor, float height)
        {
            Player = player;
            Cam = cam;
            Audio = audio;
            CrackColor = crackColor;
            Height = height;
            FloorY = transform.position.y;

            Model = new GameObject("Model").transform;
            Model.SetParent(transform, false);
            if (prefab)
            {
                _lift = new GameObject("FloorLift").transform; // raised only when a pose would sink limbs under the floor
                _lift.SetParent(Model, false);
                var inst = Instantiate(prefab, _lift, false);
                Anim = inst.GetComponentInChildren<Animator>();
                if (Anim)
                {
                    Anim.applyRootMotion = false; // code moves the root
                    Anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                }
                NormaliseHeight(inst.transform, height);
                _skins = inst.GetComponentsInChildren<SkinnedMeshRenderer>();
                foreach (var sk in _skins) sk.updateWhenOffscreen = true; // bounds follow the pose every frame
                foreach (var r in inst.GetComponentsInChildren<Renderer>())
                foreach (var m in r.materials) // instances, so crack colour and telegraph glow are per combatant
                    if (m.HasProperty("_EmissionColor") && m.HasProperty("_EmissionMap") && m.GetTexture("_EmissionMap")) _glowMats.Add(m); // fur has no map: glowing it lit the whole coat
            }
            else
            {
                var glow = new Material(mats.monsterGlow);
                MaterialLibrary.SetColor(glow, crackColor);
                _glowMats.Add(glow);
                Proc = ProceduralShardmaw.Build(Model, mats.monsterBody, glow, height);
            }
            MeasureHurtBox();

            var lightGo = new GameObject("CrackLight");
            lightGo.transform.SetParent(transform, false);
            lightGo.transform.localPosition = new Vector3(0f, height * 0.4f, 0.6f * height); // further out: at 0.25 it bleached Skrag's chest
            _light = lightGo.AddComponent<Light>();
            _light.type = LightType.Point;
            _light.range = Mathf.Max(1.5f, height * 1.2f);
            _light.shadows = LightShadows.None;
            _light.color = Normalised(crackColor);
            _light.cullingMask = ~(1 << FirstPersonHands.Layer); // it hangs where the player's hands are and bleached them white

            var decalGo = new GameObject("HitZoneMarker");
            decalGo.transform.SetParent(transform.parent, false); // world-placed; parented beside us so it hides with the hall
            _decalFilter = decalGo.AddComponent<MeshFilter>();
            _decal = decalGo.AddComponent<MeshRenderer>();
            _decalMat = new Material(mats.planeFill);
            _decal.sharedMaterial = _decalMat;
            _decal.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            _decal.enabled = false;
        }

        private static void NormaliseHeight(Transform t, float height)
        {
            var renderers = t.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return;
            var b = renderers[0].bounds;
            foreach (var r in renderers) b.Encapsulate(r.bounds);
            if (b.size.y > 0.05f) t.localScale *= height / b.size.y;
        }

        /// <summary>The footprint of the model in root space (measured facing +Z so the box is tight), padded a little.</summary>
        private void MeasureHurtBox()
        {
            var renderers = Model.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return;
            var rot = transform.rotation;
            transform.rotation = Quaternion.identity;
            var b = renderers[0].bounds;
            foreach (var r in renderers) b.Encapsulate(r.bounds);
            transform.rotation = rot;
            var c = b.center - transform.position;
            const float pad = 0.1f;
            SetHurtBox(c.x - b.extents.x - pad, c.x + b.extents.x + pad, c.z - b.extents.z - pad, c.z + b.extents.z + pad);
        }

        /// <summary>Moves a floor point out of every living body, so the camera never looks out from inside one.</summary>
        public static Vector3 KeepOutside(Vector3 p)
        {
            foreach (var c in All)
            {
                if (!c || !c.IsAlive) continue;
                var l = c.transform.InverseTransformPoint(new Vector3(p.x, c.transform.position.y, p.z));
                float x0 = c._hurtMinX * 0.6f, x1 = c._hurtMaxX * 0.6f, z0 = c._hurtMinZ * 0.9f, z1 = c._hurtMaxZ * 0.9f; // arms and spikes may brush past
                if (l.x <= x0 || l.x >= x1 || l.z <= z0 || l.z >= z1) continue;
                float dx = Mathf.Min(l.x - x0, x1 - l.x), dz = Mathf.Min(l.z - z0, z1 - l.z);
                if (dx < dz) l.x = l.x - x0 < x1 - l.x ? x0 : x1;
                else l.z = l.z - z0 < z1 - l.z ? z0 : z1;
                var w = c.transform.TransformPoint(l);
                p = new Vector3(w.x, p.y, w.z);
            }
            return p;
        }

        /// <summary>Footprint in root space (x right, z forward) that punches can land on.</summary>
        protected void SetHurtBox(float minX, float maxX, float minZ, float maxZ)
        {
            _hurtMinX = Mathf.Min(minX, -0.25f);
            _hurtMaxX = Mathf.Max(maxX, 0.25f);
            _hurtMinZ = Mathf.Min(minZ, -0.25f);
            _hurtMaxZ = Mathf.Max(maxZ, 0.25f);
        }

        /// <summary>How far the front of the body reaches ahead of its root.</summary>
        protected float FrontReach => _hurtMaxZ;

        /// <summary>Flat distance from a point to the body's hurt box, and the closest point on it (world, on the floor).</summary>
        public float SurfaceDistance(Vector3 point, out Vector3 closest)
        {
            var local = transform.InverseTransformPoint(point);
            float d = PunchMath.DistanceToRect(local.x, local.z, _hurtMinX, _hurtMaxX, _hurtMinZ, _hurtMaxZ, out var cx, out var cz);
            closest = transform.TransformPoint(new Vector3(cx, 0f, cz));
            closest.y = FloorY;
            return d;
        }

        protected static Color Normalised(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m);
        }

        // ---------------- hooks ----------------

        /// <summary>Hyper-armour right now: punches deal damage but cannot break poise.</summary>
        protected abstract bool Armored { get; }
        protected abstract void StartStagger();
        protected abstract void Die();
        /// <summary>Called for every landed punch before death / poise are resolved (aggro, phase change…).</summary>
        protected virtual void OnPunched() { }
        /// <summary>Where a lunge may move the root (arena clamp or hall collision).</summary>
        protected abstract Vector3 Constrain(Vector3 from, Vector3 to);
        /// <summary>Whether this combatant's vitals drive the top HP bar.</summary>
        protected virtual bool ShowsBar => true;

        // ---------------- combat ----------------

        /// <summary>A punch landed. Damage is already final; poise damage is applied unless it is staggered or dead.</summary>
        public void TakeHit(int damage, bool crit, float poiseDamage)
        {
            if (!IsAlive) return;
            Hp = Mathf.Max(0, Hp - damage);
            HitFlash = 1f;
            OnPunched();
            PublishVitals(true);
            if (Hp <= 0)
            {
                Die();
                return;
            }
            if (IsStaggered) return;
            if (Poise.Damage(poiseDamage, Armored)) StartStagger();
        }

        protected void StartAttack(int index)
        {
            AttackIndex = LastAttack = index;
            T = PrevT = 0f;
            var a = Attacks[index];
            int n = a.hits.Length;
            _locked = new bool[n];
            _done = new bool[n];
            _insideAtLock = new bool[n];
            _origin = new Vector3[n];
            _forward = new Vector3[n];
            Play(a.clip, true);
            if (Audio) Audio.Play(Sfx.Telegraph, 0.7f);
            EventBus.Publish(new BossTelegraphEvent { Attack = a.clip, MustBlock = a.AnyFullyBlockable, Position = transform.position });
            EventBus.Publish(new AttackStartedEvent { Position = transform.position, ChestY = FloorY + Height * 0.6f });
        }

        /// <summary>Runs the current attack at time T. Returns true when its clip has finished.</summary>
        protected bool TickAttack(float dt)
        {
            var a = Attacks[AttackIndex];
            float at = T;
            float lead = a.trackLead + (Player ? Player.TelegraphBonus : 0f); // Perception: it commits earlier
            int next = -1;
            for (int w = 0; w < a.hits.Length; w++)
                if (at < a.hits[w].end) { next = w; break; }
            if (next < 0 || at < a.hits[next].start - lead) Face(ToPlayer(), dt);

            bool curve = a.rootMotion != null && a.rootMotion.Length > 1;
            if (curve) Lunge(a.RootMotionAt(at) - a.RootMotionAt(PrevT)); // follow the clip's own travel, frame by frame

            for (int w = 0; w < a.hits.Length; w++)
            {
                var h = a.hits[w];
                if (!_locked[w] && at >= h.start - lead)
                {
                    _locked[w] = true;
                    _origin[w] = transform.position;
                    _forward[w] = transform.forward;
                    _insideAtLock[w] = InZone(h, w);
                }
                if (!curve && w == 0 && a.lungeDistance > 0f && at >= h.start && PrevT <= h.end)
                    Lunge(a.lungeDistance * dt / Mathf.Max(0.05f, h.end - h.start));
                if (_done[w] || !_locked[w] || at < h.start) continue;

                bool windowSeen = at <= h.end || PrevT < h.start; // a long frame may skip a whole window: still check once
                // the player's position is judged now, at hit time; a dodge's i-frames let the window pass through
                if (windowSeen && InZone(h, w) && !Player.IsInvulnerable)
                {
                    _done[w] = true;
                    HitPlayer(h);
                }
                else if (at > h.end)
                {
                    _done[w] = true;
                    if (_insideAtLock[w] && Player && !Player.IsDead) Player.NotifyDodged();
                }
            }

            // Telegraph: cracks brighten and the ground marker fades in as the next hit approaches (no flashing).
            float glow = 1f;
            if (next >= 0)
            {
                var h = a.hits[next];
                float k = 1f - Mathf.Clamp01((h.start - at) / TelegraphShow);
                glow = at >= h.start ? 4f : 1f + 3f * k;
                if (k > 0f) ShowDecal(next, h, k);
                else HideDecal();
            }
            else HideDecal();
            Glow(glow);
            return at >= a.duration;
        }

        private bool InZone(HitWindow h, int w)
        {
            if (Player == null || Player.IsDead) return false;
            var body = PlayerTarget.Position(Cam);
            HitZone.ToLocal(_origin[w].x, _origin[w].z, _forward[w].x, _forward[w].z, body.x, body.z, out var x, out var z);
            return h.zone.Contains(x, z);
        }

        private void HitPlayer(HitWindow h)
        {
            if (Audio && (h.zone.shape == HitShape.Box || h.zone.shape == HitShape.Radial)) Audio.Play(Sfx.Slam);
            Player.ReceiveBossHit(AttackPower * h.damageMultiplier, h.fullyBlockable);
            EventBus.Publish(new AttackStartedEvent { Position = transform.position, ChestY = FloorY + Height * 0.6f, Landed = true });
        }

        private void Lunge(float step)
        {
            var fwd = Flat(transform.forward).normalized;
            var to = ToPlayer();
            float along = Vector3.Dot(to, fwd);
            float side = Vector3.Cross(fwd, to).magnitude;
            if (side < 0.6f && along > 0f) step = Mathf.Min(step, Mathf.Max(0f, along - FrontReach - 0.3f)); // stop in front of the player, never through
            transform.position = Constrain(transform.position, transform.position + fwd * step);
        }

        /// <summary>Death clip, then crumble into the floor. Sets DeathFinished at the end.</summary>
        /// <summary>Death: the glow fades over the clip, or holds full and goes out between <paramref name="fadeFrom"/> and
        /// <paramref name="fadeTo"/> seconds when the clip has its own last breath (the remade Shardmaw: 2.3 → 2.9 s).</summary>
        /// <summary>An extra point light on the body (no shadows, skips the player's hands).</summary>
        protected void AddBodyLight(Vector3 local, float intensity, float range, Color color)
        {
            var go = new GameObject("BodyLight");
            go.transform.SetParent(transform, false);
            go.transform.localPosition = local;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.intensity = intensity;
            l.range = range;
            l.color = color;
            l.shadows = LightShadows.None;
            l.cullingMask = ~(1 << FirstPersonHands.Layer);
        }

        protected void TickDeath(float dt, float deathSeconds, float fadeFrom = -1f, float fadeTo = -1f)
        {
            T += dt;
            Glow(fadeTo > fadeFrom && fadeFrom >= 0f ? Mathf.Lerp(1f, 0f, Mathf.InverseLerp(fadeFrom, fadeTo, T))
                                                    : Mathf.Lerp(3f, 0f, T / deathSeconds));
            if (T < deathSeconds) return;
            float k = Mathf.Clamp01((T - deathSeconds) / SinkSeconds);
            Model.localPosition = new Vector3(0f, -Height * 0.6f * k * k, 0f);
            Model.localScale = Vector3.one * (1f - 0.3f * k);
            if (k >= 1f) DeathFinished = true;
        }

        // ---------------- helpers ----------------

        protected Vector3 ToPlayer()
        {
            if (!Cam) return transform.forward;
            return Flat(PlayerTarget.Position(Cam) - transform.position);
        }

        protected static Vector3 Flat(Vector3 v)
        {
            v.y = 0f;
            return v;
        }

        /// <summary>
        /// Walks toward a floor point the way a body does: turns (limited by TurnSpeed) and only steps forward once it
        /// roughly faces the target, so it never slides sideways or orbits. False when it has arrived or is stuck.
        /// </summary>
        protected bool Walk(Vector3 target, float speed, float dt, string clip, string turnClip, float arrive = 0.3f)
        {
            var to = Flat(target - transform.position);
            if (to.magnitude < arrive) return false;
            Face(to, dt);
            float angle = Vector3.Angle(Flat(transform.forward), to);
            if (angle > 40f)
            {
                Play(turnClip); // turn on the spot first
                return true;
            }
            var before = transform.position;
            float step = speed * dt * Mathf.Cos(angle * Mathf.Deg2Rad);
            transform.position = Constrain(before, before + Flat(transform.forward).normalized * step);
            Play(clip);
            return (transform.position - before).sqrMagnitude > step * step * 0.04f;
        }

        /// <summary>A few steps straight back, still facing the player.</summary>
        protected void StepBack(float speed, float dt)
        {
            var before = transform.position;
            transform.position = Constrain(before, before - Flat(transform.forward).normalized * (speed * dt));
        }

        protected void Face(Vector3 dir, float dt)
        {
            dir.y = 0f;
            if (dir.sqrMagnitude < 0.0001f) return;
            var target = Quaternion.LookRotation(dir.normalized, Vector3.up);
            transform.rotation = Quaternion.RotateTowards(transform.rotation, target, TurnSpeed * dt);
        }

        /// <summary>Plays an Animator state by name (cross-fade), or the procedural clip. Empty name = keep the current one.</summary>
        protected void Play(string state, bool restart = false)
        {
            if (string.IsNullOrEmpty(state) || (!restart && _clip == state)) return;
            bool same = _clip == state;
            _clip = state;
            if (Anim)
            {
                int hash = Animator.StringToHash(state);
                if (!Anim.HasState(0, hash))
                {
                    if (_missingStates.Add(state))
                        Debug.LogWarning($"[MonarkX] {DisplayName}: Animator has no state '{state}'. Run MonarkX → Import Boss and Arena Art.");
                    return;
                }
                if (same) Anim.Play(hash, 0, 0f);
                else Anim.CrossFadeInFixedTime(hash, 0.12f, 0, 0f);
            }
            else if (Proc) Proc.Play(state);
        }

        protected void SetVisualSpeed(float s)
        {
            if (Anim) Anim.speed = s;
            if (Proc) Proc.Speed = s;
        }

        protected void Glow(float intensity)
        {
            var c = CrackColor * (ModelGlow * intensity * (1f + HitFlash * 1.5f));
            foreach (var m in _glowMats) MaterialLibrary.SetEmission(m, c);
            if (_light) _light.intensity = 0.25f + intensity * 0.3f; // softer: close up it bleached the body
        }

        private void ShowDecal(int window, HitWindow h, float k)
        {
            int key = AttackIndex * 16 + window;
            if (!_decalMeshes.TryGetValue(key, out var mesh)) _decalMeshes[key] = mesh = BuildZoneMesh(h.zone);
            _decalFilter.sharedMesh = mesh;
            var origin = _locked != null && _locked[window] ? _origin[window] : transform.position;
            var fwd = _locked != null && _locked[window] ? _forward[window] : transform.forward;
            _decal.transform.SetPositionAndRotation(new Vector3(origin.x, FloorY + 0.015f, origin.z),
                Quaternion.LookRotation(Flat(fwd).sqrMagnitude > 0.0001f ? Flat(fwd) : Vector3.forward, Vector3.up));
            var col = h.fullyBlockable ? new Color(0.4f, 0.75f, 1f) : new Color(1f, 0.2f, 0.12f);
            col.a = 0.08f + 0.3f * k;
            MaterialLibrary.SetColor(_decalMat, col);
            _decal.enabled = true;
        }

        protected void HideDecal()
        {
            if (_decal) _decal.enabled = false;
        }

        /// <summary>Flat mesh of a hit zone on the floor (local x right, z forward), single sided facing up.</summary>
        private static Mesh BuildZoneMesh(HitZone z)
        {
            var verts = new List<Vector3>();
            var tris = new List<int>();
            if (z.shape == HitShape.Box || z.shape == HitShape.Line)
            {
                float w = z.width * 0.5f;
                verts.AddRange(new[] { new Vector3(-w, 0, 0), new Vector3(-w, 0, z.range), new Vector3(w, 0, z.range), new Vector3(w, 0, 0) });
                tris.AddRange(new[] { 0, 1, 2, 0, 2, 3 });
            }
            else
            {
                float from = z.shape == HitShape.Radial ? -180f : z.arcFrom;
                float to = z.shape == HitShape.Radial ? 180f : z.arcTo;
                int seg = Mathf.Max(6, Mathf.CeilToInt((to - from) / 6f));
                verts.Add(Vector3.zero);
                for (int i = 0; i <= seg; i++)
                {
                    float a = Mathf.Deg2Rad * Mathf.Lerp(from, to, i / (float)seg);
                    verts.Add(new Vector3(Mathf.Sin(a), 0f, Mathf.Cos(a)) * z.range);
                }
                for (int i = 1; i <= seg; i++) tris.AddRange(new[] { 0, i, i + 1 });
            }
            var mesh = new Mesh { name = "HitZone" };
            mesh.SetVertices(verts);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }

        protected void PublishVitals(bool visible)
        {
            if (!ShowsBar && visible) return;
            EventBus.Publish(new BossVitalsEvent { Name = DisplayName, Hp = Hp, MaxHp = MaxHp, Visible = visible });
        }

        protected virtual void OnDestroy()
        {
            foreach (var m in _glowMats)
                if (m) Destroy(m);
            foreach (var m in _decalMeshes.Values)
                if (m) Destroy(m);
            if (_decalMat) Destroy(_decalMat);
            if (_decal) Destroy(_decal.gameObject);
        }

        /// <summary>
        /// The combatant a punch from <paramref name="body"/> facing <paramref name="facing"/> lands on: the nearest live one
        /// whose hurt box is within <paramref name="reach"/> (flat) and that the player faces (any part of it within
        /// <paramref name="maxAngle"/>°). Height never matters. tooFar = something was aimed at but out of reach.
        /// <paramref name="contact"/> = the closest point of its body, at the player's chest height.
        /// </summary>
        public static Combatant FindPunchTarget(Vector3 body, Vector3 facing, float reach, float maxAngle, out bool tooFar, out Vector3 contact)
        {
            tooFar = false;
            contact = default;
            Combatant best = null;
            float bestDist = float.MaxValue;
            facing.y = 0f;
            if (facing.sqrMagnitude < 0.0001f) return null;
            foreach (var c in All)
            {
                if (!c || !c.IsAlive || !c.isActiveAndEnabled) continue;
                float d = c.SurfaceDistance(body, out var closest);
                var toClosest = Flat(closest - body);
                float aClosest = toClosest.sqrMagnitude > 0.0001f ? Vector3.Angle(facing, toClosest) : 0f;
                float aCentre = Vector3.Angle(facing, Flat(c.transform.position - body));
                if (!PunchMath.Aimed(d, aClosest, aCentre, maxAngle)) continue;
                if (d > reach)
                {
                    if (d < reach + 3f) tooFar = true;
                    continue;
                }
                if (d >= bestDist) continue;
                bestDist = d;
                best = c;
                contact = closest;
                contact.y = Mathf.Clamp(body.y - 0.2f, c.FloorY + 0.3f, c.FloorY + c.BodyTop * 0.9f);
            }
            if (best) tooFar = false;
            return best;
        }
    }
}
