using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Souls-style Gate boss: emerges and roars, stalks at 1.6–2.2 m, picks attacks by range (weighted, no immediate
    /// repeats), stops turning shortly before each hit (Combatant runs the attack). Punches drain poise; at 0 it staggers.
    /// Phase 2 below 50% HP: roar, faster, more attacks. Stays inside the arena.
    /// </summary>
    public class BossController : Combatant
    {
        private enum State { Emerging, Roar, Stalk, Attack, Stagger, Dead }

        public static BossController Current { get; private set; }

        private float _arenaLimit; // boss root stays within this distance of the arena centre
        private const float EmergeSeconds = 1.2f;

        private BossDefinition _def;
        private Vector3 _center;
        private State _state;
        private float _stalkTime;
        private float _circleDir = 1f;
        private float _nextCircleFlip;
        private bool _phase2, _phase2Pending;

        public bool Paused { get; set; }
        public override bool IsAlive => _state != State.Dead;
        public override bool IsStaggered => _state == State.Stagger;

        private float SpeedMult => _phase2 ? _def.phase2Speed : 1f;

        protected override bool Armored => _state == State.Roar || _state == State.Emerging ||
                                           (_state == State.Attack && Attacks[AttackIndex].HyperArmorAt(T));

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => Current = null;

        public static BossController Spawn(BossDefinition def, GateRankDefinition gate, ArtLibrary art, MaterialLibrary mats,
            PlayerCombat player, Camera cam, AudioHub audio, Vector3 arenaCenter, Vector3 position, Quaternion rotation, float arenaLimit = 1.9f)
        {
            var root = new GameObject("Boss_" + def.displayName);
            root.transform.SetPositionAndRotation(position, rotation);
            var b = root.AddComponent<BossController>();
            b._def = def;
            b._center = arenaCenter;
            b._arenaLimit = arenaLimit;
            b.DisplayName = def.displayName;
            b.Defense = def.defense;
            b.TurnSpeed = def.turnSpeed;
            b.Attacks = def.attacks;
            b.MaxHp = b.Hp = Mathf.Max(1, Mathf.RoundToInt(def.maxHp * gate.hpMultiplier));
            b.AttackPower = def.attack * gate.attackMultiplier;
            b.XpReward = XpMath.MonsterXp(def.xpReward, gate.xpMultiplier);
            b.Poise = new PoiseMeter(def.poise, def.poiseRegenPerSecond, def.poiseRegenDelay);
            b.BuildBody(art ? art.BossPrefab(def.modelName) : null, mats, player, cam, audio, def.crackColor, def.height);
            b.TintBody(def.bodyTint);

            Current = b;
            b.Enter(State.Emerging);
            b.Model.localPosition = new Vector3(0f, -def.height, 0f);
            b.Play(BossClips.Idle);
            b.PublishVitals(true);
            return b;
        }

        private void Enter(State s)
        {
            _state = s;
            T = PrevT = 0f;
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            if (_state == State.Dead)
            {
                TickDeath(dt, _def.deathSeconds);
                return;
            }
            if (Paused)
            {
                SetVisualSpeed(0f);
                return;
            }

            float speed = _state == State.Attack || _state == State.Stalk ? SpeedMult : 1f;
            SetVisualSpeed(speed);
            HitFlash = Mathf.Max(0f, HitFlash - dt * 4f);
            if (_state != State.Stagger) Poise.Tick(dt);
            PrevT = T;
            T += dt * speed;

            switch (_state)
            {
                case State.Emerging:
                {
                    float k = Mathf.SmoothStep(0f, 1f, T / EmergeSeconds);
                    Model.localPosition = new Vector3(0f, Mathf.Lerp(-_def.height, 0f, k), 0f);
                    Glow(1f + 2f * k);
                    if (T >= EmergeSeconds) StartRoar();
                    break;
                }
                case State.Roar:
                    Face(ToPlayer(), dt);
                    Glow(2.5f);
                    if (T >= (_phase2Roar ? BossClips.RoarSeconds : _def.introSeconds)) StartStalk();
                    break;
                case State.Stalk:
                    TickStalk(dt * speed);
                    break;
                case State.Attack:
                    if (TickAttack(dt * speed))
                    {
                        if (_phase2Pending) StartRoar();
                        else StartStalk();
                    }
                    break;
                case State.Stagger:
                    Glow(0.35f);
                    if (T >= _def.staggerSeconds)
                    {
                        Poise.Refill();
                        if (_phase2Pending) StartRoar();
                        else StartStalk();
                    }
                    break;
            }
        }

        // ---------------- states ----------------

        private bool _phase2Roar;

        private void StartRoar()
        {
            Enter(State.Roar);
            Model.localPosition = Vector3.zero;
            HideDecal();
            _phase2Roar = _phase2Pending;
            Play(_phase2Roar ? BossClips.Roar : _def.introClip, true);
            if (Audio) Audio.Play(Sfx.Roar);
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
            AttackIndex = -1;
            HideDecal();
            _stalkTime = Mathf.Lerp(_def.stalkMin, _def.stalkMax, (float)Rng.NextDouble()) * (_phase2 ? 0.6f : 1f);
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
                _circleDir = Rng.NextDouble() < 0.5 ? -1f : 1f;
                _nextCircleFlip = Time.time + 2f + (float)Rng.NextDouble() * 2f;
            }
            var move = Vector3.zero;
            if (dist > _def.preferredMax) move = dir;
            else if (dist < _def.preferredMin) move = -dir * 0.6f;
            else move = Vector3.Cross(Vector3.up, dir) * (_circleDir * 0.55f);
            transform.position = Constrain(transform.position, transform.position + move * (_def.moveSpeed * dt));
            Play(move.sqrMagnitude > 0.01f ? BossClips.Stalk : BossClips.Idle);
            Glow(1f);

            if (Player == null || Player.IsDead || T < _stalkTime) return;
            int pick = BossAi.PickAttack(Attacks, dist, _phase2, LastAttack, Rng.NextDouble(), allowRepeat: T > _stalkTime + 2.5f);
            if (pick >= 0)
            {
                Enter(State.Attack);
                StartAttack(pick);
            }
        }

        protected override void StartStagger()
        {
            Enter(State.Stagger);
            HideDecal();
            Play(_def.staggerClip, true);
            if (Audio) Audio.Play(Sfx.Stagger);
            EventBus.Publish(new BossStaggeredEvent());
            EventBus.Publish(new CenterFlashEvent("STAGGERED", new Color(1f, 0.85f, 0.3f)));
        }

        protected override void Die()
        {
            Enter(State.Dead);
            HideDecal();
            Play(BossClips.Death, true);
            SetVisualSpeed(1f);
            if (Audio) Audio.Play(Sfx.Roar, 0.6f);
            PublishVitals(false);
        }

        protected override void OnPunched()
        {
            if (!_phase2 && Hp > 0 && Hp <= MaxHp * _def.phase2Threshold) _phase2Pending = true;
        }

        protected override Vector3 Constrain(Vector3 from, Vector3 to)
        {
            var off = Flat(to - _center);
            if (off.magnitude > _arenaLimit) off = off.normalized * _arenaLimit;
            return new Vector3(_center.x + off.x, FloorY, _center.z + off.z);
        }

        protected override void OnDestroy()
        {
            if (Current == this)
            {
                Current = null;
                PublishVitals(false);
            }
            base.OnDestroy();
        }
    }
}
