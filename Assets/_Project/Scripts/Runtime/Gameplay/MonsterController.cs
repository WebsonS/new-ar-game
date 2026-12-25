using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// A roaming hall monster. Passive: idles, sniffs and wanders within 4 m of its lair, ignoring the player.
    /// It turns aggressive only when the player comes within its aggro radius or punches it, and only if it can take
    /// the hall's aggro token (one aggressive monster at a time). Aggressive: alert roar, then the boss's Souls rules
    /// (stalk at its preferred distance, telegraphed attacks, poise and stagger). Dragged more than 10 m from its lair,
    /// or the player more than 10 m away: it gives up, walks home and heals.
    /// </summary>
    public class MonsterController : Combatant
    {
        private enum State { Idle, Sniff, Wander, Alert, Stalk, Attack, Stagger, Return, Dead }

        private const float BodyRadius = 0.35f;

        private MonsterDefinition _def;
        private DungeonHall _hall;
        private Vector3 _lair;
        private int _id;
        private State _state;
        private float _stateSeconds;
        private Vector3 _wanderTarget;
        private bool _punched;
        private float _circleDir = 1f, _nextCircleFlip;
        private string _wanderClip, _chaseClip, _alertClip, _hitClip;

        public MonsterDefinition Definition => _def;
        public bool IsAggressive => _hall && _hall.Aggro.IsHeldBy(_id) && IsAlive;
        public override bool IsAlive => _state != State.Dead;
        public override bool IsStaggered => _state == State.Stagger;

        protected override bool Armored => _state == State.Alert ||
                                           (_state == State.Attack && Attacks[AttackIndex].HyperArmorAt(T));
        protected override bool ShowsBar => _hall && _hall.Aggro.IsHeldBy(_id);

        public static MonsterController Spawn(MonsterDefinition def, int portalsCleared, DungeonHall hall, Vector3 lairWorld,
            int id, ArtLibrary art, MaterialLibrary mats, PlayerCombat player, Camera cam, AudioHub audio)
        {
            var root = new GameObject("Monster_" + def.displayName);
            root.transform.SetParent(hall.MonsterRoot, false);
            root.transform.SetPositionAndRotation(lairWorld, Quaternion.Euler(0f, id * 137f, 0f));
            var m = root.AddComponent<MonsterController>();
            m._def = def;
            m._hall = hall;
            m._lair = lairWorld;
            m._id = id;

            float tier = MonsterRules.TierMultiplier(portalsCleared);
            m.DisplayName = portalsCleared > 0 ? $"{def.displayName}  ·  Tier {MonsterRules.TierLabel(portalsCleared)}" : def.displayName;
            m.MaxHp = m.Hp = Mathf.Max(1, Mathf.RoundToInt(def.maxHp * tier));
            m.AttackPower = def.attack * tier;
            m.Defense = def.defense;
            m.TurnSpeed = def.turnSpeed;
            m.XpReward = XpMath.MonsterXp(def.xpReward, tier);
            m.Poise = new PoiseMeter(def.poise * tier, def.poiseRegenPerSecond, def.poiseRegenDelay);

            // Own model + timings once imported; until then the Shardmaw model stands in with its own clip names.
            var own = art ? art.FindMonster(def.modelName) : null;
            m.Attacks = own != null && own.timings ? AttackTimings.Apply(def.attacks, own.timings.text) : def.attacks;
            bool standIn = own == null;
            m._wanderClip = standIn ? BossClips.Stalk : def.wanderClip;
            m._chaseClip = standIn ? BossClips.Stalk : def.chaseClip;
            m._alertClip = standIn ? BossClips.Roar : def.alertClip;
            m._hitClip = standIn ? "" : def.hitClip;
            m.BuildBody(own != null ? own.prefab : art ? art.shardmawPrefab : null, mats, player, cam, audio, def.crackColor, def.height);
            m.EnterIdle();
            return m;
        }

        private void Enter(State s, float seconds = 0f)
        {
            _state = s;
            _stateSeconds = seconds;
            T = PrevT = 0f;
        }

        private float Roll(float a, float b) => a + (float)Rng.NextDouble() * (b - a);

        private void Update()
        {
            float dt = Time.deltaTime;
            if (_state == State.Dead)
            {
                TickDeath(dt, _def.deathSeconds);
                if (DeathFinished) Destroy(gameObject);
                return;
            }
            HitFlash = Mathf.Max(0f, HitFlash - dt * 4f);
            if (_state != State.Stagger) Poise.Tick(dt);
            PrevT = T;
            T += dt;

            float toPlayer = ToPlayer().magnitude;
            switch (_state)
            {
                case State.Idle:
                    Play(_def.idleClip);
                    Glow(0.8f);
                    if (TryAggro(toPlayer)) break;
                    if (T >= _stateSeconds) NextPassiveAction();
                    break;
                case State.Sniff:
                    Play(_def.idleClip);
                    Glow(0.8f + 0.3f * Mathf.Sin(T * 2f));
                    Model.localRotation = Quaternion.Euler(10f * Mathf.Max(0f, Mathf.Sin(T * 6f)), 0f, 0f); // nose dips to the floor
                    if (TryAggro(toPlayer)) break;
                    if (T >= _stateSeconds) EnterIdle();
                    break;
                case State.Wander:
                    Glow(0.8f);
                    if (TryAggro(toPlayer)) break;
                    if (!MoveToward(_wanderTarget, _def.wanderSpeed, dt, _wanderClip) || T >= _stateSeconds) EnterIdle();
                    break;
                case State.Alert:
                    Face(ToPlayer(), dt);
                    Glow(2f);
                    if (T >= _def.alertSeconds) StartStalk();
                    break;
                case State.Stalk:
                    TickStalk(dt, toPlayer);
                    break;
                case State.Attack:
                    if (TickAttack(dt)) StartStalk();
                    break;
                case State.Stagger:
                    Glow(0.35f);
                    if (T >= _def.staggerSeconds)
                    {
                        Poise.Refill();
                        StartStalk();
                    }
                    break;
                case State.Return:
                    Glow(0.6f);
                    if (_punched && TryAggro(toPlayer)) break;
                    _punched = false;
                    if (!MoveToward(_lair, _def.moveSpeed, dt, _chaseClip) || Flat(transform.position - _lair).magnitude < 0.4f)
                    {
                        Hp = MaxHp;
                        Poise.Refill();
                        EnterIdle();
                    }
                    break;
            }
        }

        // ---------------- passive ----------------

        private void EnterIdle()
        {
            Model.localRotation = Quaternion.identity;
            HideDecal();
            Enter(State.Idle, Roll(1.5f, 4f));
        }

        private void NextPassiveAction()
        {
            if (Rng.NextDouble() < 0.3)
            {
                Enter(State.Sniff, Roll(1.5f, 3f));
                return;
            }
            var p = _lair + Quaternion.Euler(0f, Roll(0f, 360f), 0f) * Vector3.forward * Roll(1f, MonsterRules.WanderRadius);
            _wanderTarget = _hall.Slide(_lair, p, BodyRadius);
            Enter(State.Wander, 8f);
        }

        /// <summary>Walks toward a floor point. False when it has arrived or is stuck against a wall.</summary>
        private bool MoveToward(Vector3 target, float speed, float dt, string clip)
        {
            var to = Flat(target - transform.position);
            if (to.magnitude < 0.25f) return false;
            Face(to, dt);
            var before = transform.position;
            transform.position = _hall.Slide(before, before + to.normalized * (speed * dt), BodyRadius);
            Play(clip);
            return (transform.position - before).sqrMagnitude > (speed * dt * 0.2f) * (speed * dt * 0.2f);
        }

        private bool TryAggro(float toPlayer)
        {
            bool punched = _punched;
            _punched = false;
            if (Player == null || Player.IsDead) return false;
            bool available = _hall.Aggro.IsFree || _hall.Aggro.IsHeldBy(_id);
            if (!MonsterRules.ShouldAggro(toPlayer, punched, available, _def.aggroRadius) || !_hall.Aggro.TryAcquire(_id)) return false;
            Model.localRotation = Quaternion.identity;
            Enter(State.Alert);
            Play(_alertClip, true);
            if (Audio) Audio.Play(Sfx.Roar, 0.45f);
            PublishVitals(true);
            EventBus.Publish(new MonsterAggroEvent { Name = DisplayName, Aggressive = true });
            return true;
        }

        // ---------------- aggressive ----------------

        private void StartStalk()
        {
            Enter(State.Stalk, Roll(_def.stalkMin, _def.stalkMax));
            AttackIndex = -1;
            HideDecal();
        }

        private void TickStalk(float dt, float dist)
        {
            float fromLair = Flat(transform.position - _lair).magnitude;
            if (Player == null || Player.IsDead || MonsterRules.ShouldLeash(fromLair, dist))
            {
                StartReturn();
                return;
            }
            var to = ToPlayer();
            var dir = dist > 0.001f ? to / dist : transform.forward;
            Face(to, dt);
            if (Time.time >= _nextCircleFlip)
            {
                _circleDir = Rng.NextDouble() < 0.5 ? -1f : 1f;
                _nextCircleFlip = Time.time + 1.5f + (float)Rng.NextDouble() * 2f;
            }
            Vector3 move;
            if (dist > _def.preferredMax) move = dir;
            else if (dist < _def.preferredMin) move = -dir * 0.6f;
            else move = Vector3.Cross(Vector3.up, dir) * (_circleDir * 0.5f);
            transform.position = _hall.Slide(transform.position, transform.position + move * (_def.moveSpeed * dt), BodyRadius);
            Play(dist > _def.preferredMax ? _chaseClip : move.sqrMagnitude > 0.01f ? _wanderClip : _def.idleClip);
            Glow(1f);

            if (T < _stateSeconds) return;
            int pick = BossAi.PickAttack(Attacks, dist, false, LastAttack, Rng.NextDouble(), allowRepeat: T > _stateSeconds + 2.5f);
            if (pick < 0) return;
            Enter(State.Attack);
            StartAttack(pick);
        }

        private void StartReturn()
        {
            PublishVitals(false);
            _hall.Aggro.Release(_id);
            EventBus.Publish(new MonsterAggroEvent { Name = DisplayName, Aggressive = false });
            Enter(State.Return);
            HideDecal();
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

        protected override void OnPunched()
        {
            _punched = true;
            if (_state == State.Idle || _state == State.Sniff || _state == State.Wander || _state == State.Return)
                TryAggro(ToPlayer().magnitude); // a punch wakes it at once (if no other monster is fighting)
            else if (_state == State.Stalk) Play(_hitClip, true);
        }

        protected override void Die()
        {
            bool wasAggressive = _hall.Aggro.IsHeldBy(_id);
            PublishVitals(false);
            _hall.Aggro.Release(_id);
            Enter(State.Dead);
            Model.localRotation = Quaternion.identity;
            HideDecal();
            Play(_def.deathClip, true);
            SetVisualSpeed(1f);
            if (Audio) Audio.Play(Sfx.Roar, 0.35f);
            if (wasAggressive) EventBus.Publish(new MonsterAggroEvent { Name = DisplayName, Aggressive = false });
            EventBus.Publish(new MonsterKilledEvent { MonsterId = _def.id, Name = _def.displayName, Xp = XpReward, Position = transform.position });
        }

        protected override Vector3 Constrain(Vector3 from, Vector3 to) => _hall.Slide(from, to, BodyRadius);

        protected override void OnDisable()
        {
            base.OnDisable();
            if (_hall && _state != State.Dead && _hall.Aggro.IsHeldBy(_id)) // hall hidden or reset mid-fight
            {
                _hall.Aggro.Release(_id);
                PublishVitals(false);
                Enter(State.Return);
            }
        }
    }
}
