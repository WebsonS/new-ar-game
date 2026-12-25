using System.Collections.Generic;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Souls-style boss: emerges and roars, stalks at 1.6–2.2 m, picks attacks by range (weighted, no immediate
    /// repeats), stops turning shortly before each hit, then checks the player's body against the hit zone during
    /// the active frames. Punches drain poise; at 0 it staggers. Phase 2 below 50% HP: roar, faster, more attacks.
    /// Visuals: the imported Shardmaw prefab driven by its Animator (state names = clip names, CrossFade from code,
    /// no root motion), or ProceduralShardmaw with the same timings when the art is missing.
    /// </summary>
    public class BossController : MonoBehaviour
    {
        private enum State { Emerging, Roar, Stalk, Attack, Stagger, Dead }

        public static BossController Current { get; private set; }

        private const float ArenaLimit = 1.9f;     // boss root stays within this distance of the arena centre
        private const float EmergeSeconds = 1.2f;
        private const float TelegraphShow = 0.9f;  // hit-zone marker and glow ramp start this long before a hit
        private const float SinkSeconds = 1.5f;

        private BossDefinition _def;
        private PlayerCombat _player;
        private Camera _cam;
        private AudioHub _audio;
        private Vector3 _center;
        private float _floorY;
        private Transform _model;
        private Animator _anim;
        private ProceduralShardmaw _proc;
        private readonly List<Material> _glowMats = new List<Material>();
        private Light _light;
        private MeshRenderer _decal;
        private MeshFilter _decalFilter;
        private Material _decalMat;
        private readonly Dictionary<int, Mesh> _decalMeshes = new Dictionary<int, Mesh>();
        private readonly System.Random _rng = new System.Random();

        private PoiseMeter _poise;
        private State _state;
        private float _t, _prevT;
        private int _hp, _maxHp;
        private float _attackPower;
        private int _attack = -1, _lastAttack = -1;
        private float _stalkTime;
        private float _circleDir = 1f;
        private float _nextCircleFlip;
        private bool _phase2, _phase2Pending;
        private bool[] _locked, _done, _insideAtLock;
        private Vector3[] _origin, _forward;
        private float _hitFlash;
        private string _clip;

        public bool Paused { get; set; }
        public bool IsAlive => _state != State.Dead;
        public bool IsStaggered => _state == State.Stagger;
        public bool DeathFinished { get; private set; }
        public int Defense => _def.defense;
        public string DisplayName => _def.displayName;
        public int XpReward { get; private set; }

        private float SpeedMult => _phase2 ? _def.phase2Speed : 1f;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => Current = null;

        public static BossController Spawn(BossDefinition def, GateRankDefinition gate, ArtLibrary art, MaterialLibrary mats,
            PlayerCombat player, Camera cam, AudioHub audio, Vector3 arenaCenter, Vector3 position, Quaternion rotation)
        {
            var root = new GameObject("Boss_" + def.displayName);
            root.transform.SetPositionAndRotation(position, rotation);
            var b = root.AddComponent<BossController>();
            b._def = def;
            b._player = player;
            b._cam = cam;
            b._audio = audio;
            b._center = arenaCenter;
            b._floorY = position.y;
            b._maxHp = Mathf.Max(1, Mathf.RoundToInt(def.maxHp * gate.hpMultiplier));
            b._hp = b._maxHp;
            b._attackPower = def.attack * gate.attackMultiplier;
            b.XpReward = XpMath.MonsterXp(def.xpReward, gate.xpMultiplier);
            b._poise = new PoiseMeter(def.poise, def.poiseRegenPerSecond, def.poiseRegenDelay);

            b._model = new GameObject("Model").transform;
            b._model.SetParent(root.transform, false);
            if (art && art.shardmawPrefab)
            {
                var inst = Instantiate(art.shardmawPrefab, b._model, false);
                b._anim = inst.GetComponentInChildren<Animator>();
                if (b._anim)
                {
                    b._anim.applyRootMotion = false; // code moves the root
                    b._anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                }
                NormaliseHeight(inst.transform, def.height);
                foreach (var r in inst.GetComponentsInChildren<Renderer>())
                foreach (var m in r.materials) // instances, so the crack colour and telegraph glow are per boss
                    if (m.HasProperty("_EmissionColor")) b._glowMats.Add(m);
            }
            else
            {
                var glow = new Material(mats.monsterGlow);
                MaterialLibrary.SetColor(glow, def.crackColor);
                b._glowMats.Add(glow);
                b._proc = ProceduralShardmaw.Build(b._model, mats.monsterBody, glow, def.height);
            }

            var lightGo = new GameObject("CrackLight");
            lightGo.transform.SetParent(root.transform, false);
            lightGo.transform.localPosition = new Vector3(0f, def.height * 0.55f, 0.6f);
            b._light = lightGo.AddComponent<Light>();
            b._light.type = LightType.Point;
            b._light.range = 3f;
            b._light.shadows = LightShadows.None;
            b._light.color = Normalised(def.crackColor);

            var decalGo = new GameObject("HitZoneMarker");
            b._decalFilter = decalGo.AddComponent<MeshFilter>();
            b._decal = decalGo.AddComponent<MeshRenderer>();
            b._decalMat = new Material(mats.planeFill);
            b._decal.sharedMaterial = b._decalMat;
            b._decal.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            b._decal.enabled = false;

            Current = b;
            b.Enter(State.Emerging);
            b._model.localPosition = new Vector3(0f, -def.height, 0f);
            b.Play(BossClips.Idle);
            b.PublishVitals(true);
            return b;
        }

        private static void NormaliseHeight(Transform t, float height)
        {
            var renderers = t.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return;
            var b = renderers[0].bounds;
            foreach (var r in renderers) b.Encapsulate(r.bounds);
            if (b.size.y > 0.05f) t.localScale *= height / b.size.y;
        }

        private static Color Normalised(Color c)
        {
            float m = Mathf.Max(0.01f, c.maxColorComponent);
            return new Color(c.r / m, c.g / m, c.b / m);
        }

        private void Enter(State s)
        {
            _state = s;
            _t = _prevT = 0f;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (_state == State.Dead)
            {
                TickDeath(dt);
                return;
            }
            if (Paused)
            {
                SetVisualSpeed(0f);
                return;
            }

            float speed = _state == State.Attack || _state == State.Stalk ? SpeedMult : 1f;
            SetVisualSpeed(speed);
            _hitFlash = Mathf.Max(0f, _hitFlash - dt * 4f);
            if (_state != State.Stagger) _poise.Tick(dt);
            _prevT = _t;
            _t += dt * speed;

            switch (_state)
            {
                case State.Emerging:
                {
                    float k = Mathf.SmoothStep(0f, 1f, _t / EmergeSeconds);
                    _model.localPosition = new Vector3(0f, Mathf.Lerp(-_def.height, 0f, k), 0f);
                    Glow(1f + 2f * k);
                    if (_t >= EmergeSeconds) StartRoar();
                    break;
                }
                case State.Roar:
                    Face(ToPlayer(), dt);
                    Glow(2.5f);
                    if (_t >= BossClips.RoarSeconds) StartStalk();
                    break;
                case State.Stalk:
                    TickStalk(dt * speed);
                    break;
                case State.Attack:
                    TickAttack(dt * speed);
                    break;
                case State.Stagger:
                    Glow(0.35f);
                    if (_t >= _def.staggerSeconds)
                    {
                        _poise.Refill();
                        if (_phase2Pending) StartRoar();
                        else StartStalk();
                    }
                    break;
            }
        }

        // ---------------- states ----------------

        private void StartRoar()
        {
            Enter(State.Roar);
            _model.localPosition = Vector3.zero;
            HideDecal();
            Play(BossClips.Roar, true);
            if (_audio) _audio.Play(Sfx.Roar);
            if (_phase2Pending)
            {
                _phase2 = true;
                _phase2Pending = false;
                EventBus.Publish(new BossPhaseEvent { Phase = 2 });
            }
        }

        private void StartStalk()
        {
            Enter(State.Stalk);
            _attack = -1;
            HideDecal();
            _stalkTime = Mathf.Lerp(_def.stalkMin, _def.stalkMax, (float)_rng.NextDouble()) * (_phase2 ? 0.6f : 1f);
        }

        private void TickStalk(float dt)
        {
            if (_phase2Pending)
            {
                StartRoar();
                return;
            }
            var to = ToPlayer();
            float dist = to.magnitude;
            var dir = dist > 0.001f ? to / dist : transform.forward;
            Face(to, dt);

            if (Time.time >= _nextCircleFlip)
            {
                _circleDir = _rng.NextDouble() < 0.5 ? -1f : 1f;
                _nextCircleFlip = Time.time + 2f + (float)_rng.NextDouble() * 2f;
            }
            var move = Vector3.zero;
            if (dist > _def.preferredMax) move = dir;
            else if (dist < _def.preferredMin) move = -dir * 0.6f;
            else move = Vector3.Cross(Vector3.up, dir) * (_circleDir * 0.55f);
            transform.position = ClampToArena(transform.position + move * (_def.moveSpeed * dt));
            Play(move.sqrMagnitude > 0.01f ? BossClips.Stalk : BossClips.Idle);
            Glow(1f);

            if (_player == null || _player.IsDead || _t < _stalkTime) return;
            int pick = BossAi.PickAttack(_def.attacks, dist, _phase2, _lastAttack, _rng.NextDouble(),
                allowRepeat: _t > _stalkTime + 2.5f);
            if (pick >= 0) StartAttack(pick);
        }

        private void StartAttack(int index)
        {
            Enter(State.Attack);
            _attack = _lastAttack = index;
            var a = _def.attacks[index];
            int n = a.hits.Length;
            _locked = new bool[n];
            _done = new bool[n];
            _insideAtLock = new bool[n];
            _origin = new Vector3[n];
            _forward = new Vector3[n];
            Play(a.clip, true);
            if (_audio) _audio.Play(Sfx.Telegraph, 0.7f);
            EventBus.Publish(new BossTelegraphEvent { Attack = a.clip, MustBlock = a.AnyFullyBlockable, Position = transform.position });
        }

        private void TickAttack(float dt)
        {
            var a = _def.attacks[_attack];
            float at = _t;
            float lead = a.trackLead + (_player ? _player.TelegraphBonus : 0f); // Perception: it commits earlier
            int next = -1;
            for (int w = 0; w < a.hits.Length; w++)
                if (at < a.hits[w].end) { next = w; break; }
            if (next < 0 || at < a.hits[next].start - lead) Face(ToPlayer(), dt);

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
                if (w == 0 && a.lungeDistance > 0f && at >= h.start && _prevT <= h.end)
                    Lunge(a.lungeDistance * dt / Mathf.Max(0.05f, h.end - h.start));
                if (_done[w] || !_locked[w] || at < h.start) continue;

                bool windowSeen = at <= h.end || _prevT < h.start; // a long frame may skip a whole window: still check once
                if (windowSeen && InZone(h, w))
                {
                    _done[w] = true;
                    HitPlayer(h);
                }
                else if (at > h.end)
                {
                    _done[w] = true;
                    if (_insideAtLock[w] && _player && !_player.IsDead) _player.NotifyDodged();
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

            if (at >= a.duration)
            {
                if (_phase2Pending) StartRoar();
                else StartStalk();
            }
        }

        private void StartStagger()
        {
            Enter(State.Stagger);
            HideDecal();
            Play(BossClips.Stagger, true);
            if (_audio) _audio.Play(Sfx.Stagger);
            EventBus.Publish(new BossStaggeredEvent());
            EventBus.Publish(new CenterFlashEvent("STAGGERED", new Color(1f, 0.85f, 0.3f)));
        }

        private void Die()
        {
            Enter(State.Dead);
            HideDecal();
            Play(BossClips.Death, true);
            SetVisualSpeed(1f);
            if (_audio) _audio.Play(Sfx.Roar, 0.6f);
            PublishVitals(false);
        }

        private void TickDeath(float dt)
        {
            _t += dt;
            Glow(Mathf.Lerp(3f, 0f, _t / BossClips.DeathSeconds));
            if (_t < BossClips.DeathSeconds) return;
            float k = Mathf.Clamp01((_t - BossClips.DeathSeconds) / SinkSeconds);
            _model.localPosition = new Vector3(0f, -_def.height * 0.6f * k * k, 0f); // crumbles into the floor
            _model.localScale = Vector3.one * (1f - 0.3f * k);
            if (k >= 1f) DeathFinished = true;
        }

        // ---------------- combat ----------------

        /// <summary>A punch landed. Damage is already final; poise damage is applied unless it is staggered or dead.</summary>
        public void TakeHit(int damage, bool crit, float poiseDamage)
        {
            if (!IsAlive) return;
            _hp = Mathf.Max(0, _hp - damage);
            _hitFlash = 1f;
            PublishVitals(true);
            if (_hp <= 0)
            {
                Die();
                return;
            }
            if (!_phase2 && _hp <= _maxHp * _def.phase2Threshold) _phase2Pending = true;
            if (_state == State.Stagger) return;
            bool armored = _state == State.Roar || _state == State.Emerging ||
                           (_state == State.Attack && _def.attacks[_attack].HyperArmorAt(_t));
            if (_poise.Damage(poiseDamage, armored)) StartStagger();
        }

        private bool InZone(HitWindow h, int w)
        {
            if (_player == null || _player.IsDead) return false;
            var body = PlayerTarget.Position(_cam);
            HitZone.ToLocal(_origin[w].x, _origin[w].z, _forward[w].x, _forward[w].z, body.x, body.z, out var x, out var z);
            return h.zone.Contains(x, z);
        }

        private void HitPlayer(HitWindow h)
        {
            if (_audio && (h.zone.shape == HitShape.Box || h.zone.shape == HitShape.Radial)) _audio.Play(Sfx.Slam);
            _player.ReceiveBossHit(_attackPower * h.damageMultiplier, h.fullyBlockable);
        }

        private void Lunge(float step)
        {
            var fwd = Flat(transform.forward).normalized;
            var to = ToPlayer();
            float along = Vector3.Dot(to, fwd);
            float side = Vector3.Cross(fwd, to).magnitude;
            if (side < 0.6f && along > 0f) step = Mathf.Min(step, Mathf.Max(0f, along - 0.7f)); // stop in front of the player, never through
            transform.position = ClampToArena(transform.position + fwd * step);
        }

        // ---------------- helpers ----------------

        private Vector3 ToPlayer()
        {
            if (!_cam) return transform.forward;
            return Flat(PlayerTarget.Position(_cam) - transform.position);
        }

        private static Vector3 Flat(Vector3 v)
        {
            v.y = 0f;
            return v;
        }

        private void Face(Vector3 dir, float dt)
        {
            dir.y = 0f;
            if (dir.sqrMagnitude < 0.0001f) return;
            var target = Quaternion.LookRotation(dir.normalized, Vector3.up);
            transform.rotation = Quaternion.RotateTowards(transform.rotation, target, _def.turnSpeed * dt);
        }

        private Vector3 ClampToArena(Vector3 p)
        {
            var off = Flat(p - _center);
            if (off.magnitude > ArenaLimit) off = off.normalized * ArenaLimit;
            return new Vector3(_center.x + off.x, _floorY, _center.z + off.z);
        }

        private void Play(string state, bool restart = false)
        {
            if (!restart && _clip == state) return;
            bool same = _clip == state;
            _clip = state;
            if (_anim)
            {
                int hash = Animator.StringToHash(state);
                if (!_anim.HasState(0, hash))
                {
                    Debug.LogWarning($"[MonarkX] Shardmaw Animator has no state '{state}'. Run MonarkX → Import Boss and Arena Art.");
                    return;
                }
                if (same) _anim.Play(hash, 0, 0f);
                else _anim.CrossFadeInFixedTime(hash, 0.12f, 0, 0f);
            }
            else if (_proc) _proc.Play(state);
        }

        private void SetVisualSpeed(float s)
        {
            if (_anim) _anim.speed = s;
            if (_proc) _proc.Speed = s;
        }

        private void Glow(float intensity)
        {
            var c = _def.crackColor * (intensity * (1f + _hitFlash * 1.5f));
            foreach (var m in _glowMats) MaterialLibrary.SetEmission(m, c);
            if (_light) _light.intensity = 0.4f + intensity * 0.5f;
        }

        private void ShowDecal(int window, HitWindow h, float k)
        {
            int key = _attack * 16 + window;
            if (!_decalMeshes.TryGetValue(key, out var mesh)) _decalMeshes[key] = mesh = BuildZoneMesh(h.zone);
            _decalFilter.sharedMesh = mesh;
            var origin = _locked != null && _locked[window] ? _origin[window] : transform.position;
            var fwd = _locked != null && _locked[window] ? _forward[window] : transform.forward;
            _decal.transform.SetPositionAndRotation(new Vector3(origin.x, _floorY + 0.015f, origin.z),
                Quaternion.LookRotation(Flat(fwd).sqrMagnitude > 0.0001f ? Flat(fwd) : Vector3.forward, Vector3.up));
            var col = h.fullyBlockable ? new Color(0.4f, 0.75f, 1f) : new Color(1f, 0.2f, 0.12f);
            col.a = 0.08f + 0.3f * k;
            MaterialLibrary.SetColor(_decalMat, col);
            _decal.enabled = true;
        }

        private void HideDecal()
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

        private void PublishVitals(bool visible) => EventBus.Publish(new BossVitalsEvent
        {
            Name = _def.displayName, Hp = _hp, MaxHp = _maxHp, Visible = visible
        });

        private void OnDestroy()
        {
            if (Current == this)
            {
                Current = null;
                PublishVitals(false);
            }
            foreach (var m in _glowMats)
                if (m) Destroy(m);
            foreach (var m in _decalMeshes.Values)
                if (m) Destroy(m);
            if (_decalMat) Destroy(_decalMat);
            if (_decal) Destroy(_decal.gameObject);
        }
    }
}
