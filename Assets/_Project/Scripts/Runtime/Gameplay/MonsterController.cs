using System;
using System.Collections.Generic;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Simple melee AI: emerge → approach to attackRange of the camera → telegraph (wind-up) → strike → recover.
    /// Dodge rule: the player's camera position is recorded when the wind-up starts; if it has moved more than
    /// PlayerCombat.DodgeDistance (horizontal) by the strike, or the player is out of reach, the attack misses.
    /// </summary>
    public class MonsterController : MonoBehaviour
    {
        private enum Phase { Emerging, Approach, Windup, Strike, Recover, Dying }

        public static readonly List<MonsterController> Active = new List<MonsterController>();

        private MonsterDefinition _def;
        private GateRankDefinition _rank;
        private PlayerCombat _player;
        private Camera _cam;
        private float _floorY;
        private Transform _model;
        private Material _glow;
        private Color _glowColor;
        private Transform _bar;
        private Transform _barFill;
        private Material[] _ownedMaterials;

        private Phase _phase;
        private float _timer;
        private float _phaseDuration;
        private Vector3 _windupCamPos;
        private int _hp;
        private int _maxHp;
        private int _attack;
        private float _hitFlash;
        private Vector3 _emergeFrom;
        private Vector3 _emergeTo;

        public event Action<MonsterController> Died;

        public MonsterDefinition Definition => _def;
        public bool IsAlive => _phase != Phase.Dying && _hp > 0;
        public int Defense => _def.defense;
        public Vector3 AimPoint => transform.position + Vector3.up * 0.45f * _def.scale;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => Active.Clear();

        public void Init(MonsterDefinition def, GateRankDefinition rank, PlayerCombat player, Camera cam, float floorY,
            Transform model, Material glow, Transform bar, Transform barFill)
        {
            _def = def;
            _rank = rank;
            _player = player;
            _cam = cam;
            _floorY = floorY;
            _model = model;
            _glow = glow;
            _glowColor = rank.portalColor;
            _bar = bar;
            _barFill = barFill;
            _maxHp = Mathf.Max(1, Mathf.RoundToInt(def.maxHp * rank.hpMultiplier));
            _hp = _maxHp;
            _attack = Mathf.Max(1, Mathf.RoundToInt(def.attack * rank.attackMultiplier));

            var owned = new List<Material> { glow };
            foreach (var r in bar.GetComponentsInChildren<Renderer>()) owned.Add(r.sharedMaterial);
            _ownedMaterials = owned.ToArray();

            _emergeFrom = transform.position;
            _emergeTo = transform.position + transform.forward * 0.35f;
            _model.localScale = Vector3.zero;
            Enter(Phase.Emerging, 0.7f);
            Active.Add(this);
            UpdateBar();
        }

        private void Enter(Phase phase, float duration)
        {
            _phase = phase;
            _timer = 0f;
            _phaseDuration = duration;
        }

        private void Update()
        {
            if (_phase == Phase.Dying)
            {
                TickDying();
                return;
            }

            float dt = Time.deltaTime;
            _timer += dt;
            _hitFlash = Mathf.Max(0f, _hitFlash - dt * 4f);
            BillboardBar();

            switch (_phase)
            {
                case Phase.Emerging:
                {
                    float k = Mathf.Clamp01(_timer / _phaseDuration);
                    _model.localScale = Vector3.one * (_def.scale * Mathf.SmoothStep(0f, 1f, k));
                    transform.position = Vector3.Lerp(_emergeFrom, _emergeTo, k);
                    if (k >= 1f) Enter(Phase.Approach, 0f);
                    SetGlow(1f);
                    break;
                }
                case Phase.Approach:
                {
                    if (_player == null || _player.IsDead) { SetGlow(1f); break; }
                    var target = FlatCameraPos();
                    var to = target - transform.position;
                    float dist = to.magnitude;
                    Face(to, dt);
                    if (dist > _def.attackRange)
                    {
                        float step = Mathf.Min(_def.moveSpeed * dt, dist - _def.attackRange);
                        transform.position += to.normalized * step;
                        _model.localPosition = new Vector3(0f, Mathf.Abs(Mathf.Sin(Time.time * 9f)) * 0.03f, 0f);
                    }
                    else if (_timer > 0.4f)
                    {
                        float windup = _def.windupSeconds + (_player ? _player.TelegraphBonus : 0f);
                        _windupCamPos = PlayerTarget.Position(_cam);
                        Enter(Phase.Windup, windup);
                        EventBus.Publish(new MonsterTelegraphEvent { Position = transform.position });
                    }
                    SetGlow(1f);
                    break;
                }
                case Phase.Windup:
                {
                    float k = Mathf.Clamp01(_timer / _phaseDuration);
                    Face(FlatCameraPos() - transform.position, dt * 0.5f);
                    // pull back + swell + glow ramps up and pulses faster (readable telegraph)
                    _model.localPosition = new Vector3(0f, 0f, -0.15f * k);
                    _model.localScale = Vector3.one * (_def.scale * (1f + 0.12f * k));
                    float pulse = 0.5f + 0.5f * Mathf.Sin(Time.time * Mathf.Lerp(6f, 18f, k));
                    SetGlow(1f + 3f * k * pulse, Color.Lerp(_glowColor, new Color(4f, 1.2f, 1.2f), k));
                    if (k >= 1f) Enter(Phase.Strike, 0.18f);
                    break;
                }
                case Phase.Strike:
                {
                    float k = Mathf.Clamp01(_timer / _phaseDuration);
                    _model.localPosition = new Vector3(0f, 0f, Mathf.Lerp(-0.15f, 0.35f, k));
                    if (k >= 1f)
                    {
                        ResolveStrike();
                        Enter(Phase.Recover, _def.recoverSeconds);
                    }
                    SetGlow(4f, new Color(4f, 1.2f, 1.2f));
                    break;
                }
                case Phase.Recover:
                {
                    float k = Mathf.Clamp01(_timer / _phaseDuration);
                    _model.localPosition = Vector3.Lerp(new Vector3(0f, 0f, 0.35f), Vector3.zero, Mathf.SmoothStep(0f, 1f, k * 2f));
                    _model.localScale = Vector3.one * _def.scale;
                    SetGlow(0.6f);
                    if (k >= 1f) Enter(Phase.Approach, 0f);
                    break;
                }
            }
        }

        private void ResolveStrike()
        {
            if (_player == null || _player.IsDead) return;
            var camNow = PlayerTarget.Position(_cam);
            var moved = camNow - _windupCamPos;
            moved.y = 0f;
            var toCam = camNow - transform.position;
            toCam.y = 0f;
            bool dodged = moved.magnitude >= _player.DodgeDistance || toCam.magnitude > _def.attackRange + 0.7f;
            if (dodged) _player.NotifyDodged();
            else _player.ReceiveAttack(_attack);
        }

        public void TakeHit(int damage, bool crit)
        {
            if (!IsAlive) return;
            _hp = Mathf.Max(0, _hp - damage);
            _hitFlash = 1f;
            var away = transform.position - FlatCameraPos();
            away.y = 0f;
            if (away.sqrMagnitude > 0.0001f) transform.position += away.normalized * 0.06f;
            UpdateBar();
            EventBus.Publish(new MonsterHitEvent { Damage = damage, Crit = crit, Position = AimPoint });

            // A critical hit during the wind-up staggers the monster and cancels its attack.
            if (crit && _phase == Phase.Windup)
            {
                Enter(Phase.Recover, _def.recoverSeconds);
                EventBus.Publish(new CenterFlashEvent("STAGGER!", new Color(1f, 0.85f, 0.3f)));
            }

            if (_hp <= 0) Die();
        }

        private void Die()
        {
            Enter(Phase.Dying, 0.6f);
            Active.Remove(this);
            if (_bar) _bar.gameObject.SetActive(false);
            var col = GetComponent<Collider>();
            if (col) col.enabled = false;
            EventBus.Publish(new MonsterKilledEvent
            {
                MonsterId = _def.id,
                DisplayName = _def.displayName,
                Xp = XpMath.MonsterXp(_def.xpReward, _rank.xpMultiplier)
            });
            Died?.Invoke(this);
        }

        /// <summary>Placeholder death: flare + spin + shrink. (Shader Graph dissolve replaces this later.)</summary>
        private void TickDying()
        {
            _timer += Time.deltaTime;
            float k = Mathf.Clamp01(_timer / _phaseDuration);
            _model.localScale = Vector3.one * (_def.scale * (1f - k * k));
            _model.Rotate(0f, 540f * Time.deltaTime, 0f, Space.Self);
            SetGlow(Mathf.Lerp(6f, 0f, k), Color.white);
            if (k >= 1f) Destroy(gameObject);
        }

        /// <summary>Removes the monster instantly (gate reset / player death).</summary>
        public void Despawn()
        {
            Active.Remove(this);
            Destroy(gameObject);
        }

        private Vector3 FlatCameraPos()
        {
            var p = PlayerTarget.Position(_cam);
            p.y = _floorY;
            return p;
        }

        private void Face(Vector3 dir, float dt)
        {
            dir.y = 0f;
            if (dir.sqrMagnitude < 0.0001f) return;
            var target = Quaternion.LookRotation(dir.normalized, Vector3.up);
            transform.rotation = Quaternion.Slerp(transform.rotation, target, Mathf.Clamp01(dt * 6f));
        }

        private void SetGlow(float intensity, Color? overrideColor = null)
        {
            if (!_glow) return;
            var c = overrideColor ?? _glowColor;
            float flash = 1f + _hitFlash * 3f;
            MaterialLibrary.SetEmission(_glow, c * intensity * flash);
        }

        private void BillboardBar()
        {
            if (!_bar || !_cam) return;
            _bar.rotation = Quaternion.LookRotation(_bar.position - _cam.transform.position, Vector3.up);
        }

        private void UpdateBar()
        {
            if (!_barFill) return;
            float pct = _maxHp > 0 ? _hp / (float)_maxHp : 0f;
            const float width = 0.48f;
            var s = _barFill.localScale;
            _barFill.localScale = new Vector3(width * pct, s.y, s.z);
            _barFill.localPosition = new Vector3(-(1f - pct) * width * 0.5f, 0f, -0.002f);
        }

        private void OnDestroy()
        {
            Active.Remove(this);
            if (_ownedMaterials == null) return;
            foreach (var m in _ownedMaterials)
                if (m) Destroy(m);
        }
    }
}
