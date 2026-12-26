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
    /// the hall's aggro token (one aggressive monster at a time). Aggressive: alert roar, then Souls rules: it closes in
    /// straight at you (run, then walk), holds at striking range facing you, telegraphs and strikes, recovers, sometimes
    /// steps back, repeats. It never circles you, and it turns slowly enough that you can get behind it.
    /// Dragged more than 10 m from its lair, or the player more than 10 m away: it gives up, walks home and heals.
    /// Scaled up so its head or chest is at the player's eye level (BodyScale); its reach scales with it.
    /// </summary>
    public class MonsterController : Combatant
    {
        private enum State { Idle, Sniff, Wander, Alert, Stalk, Attack, Recover, Stagger, Return, Dead }

        private const float MaxTurnSpeed = 120f; // degrees per second: slow enough to circle behind it

        private MonsterDefinition _def;
        private DungeonHall _hall;
        private Vector3 _lair;
        private int _id;
        private State _state;
        private float _stateSeconds;
        private Vector3 _wanderTarget;
        private bool _punched, _backStep;
        private int _pressure;
        /// <summary>Until this Time.time, hall monsters ignore the player unless punched (set on return from a portal).</summary>
        public static float CalmUntil; // punches since its last attack: 3 and it strikes back at once
        private float _held; // seconds spent holding at striking range: a brief pause before every strike
        private float _bodyRadius, _moveSpeed, _wanderSpeed, _strikeMin, _strikeMax;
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
            m.TurnSpeed = Mathf.Min(def.turnSpeed, MaxTurnSpeed);
            m.XpReward = XpMath.MonsterXp(def.xpReward, tier);
            m.Poise = new PoiseMeter(def.poise * tier, def.poiseRegenPerSecond, def.poiseRegenDelay);

            // Own model + timings once imported; until then the Shardmaw model stands in with its own clip names.
            var own = art ? art.FindMonster(def.modelName) : null;
            var attacks = own != null && own.timings ? AttackTimings.Apply(def.attacks, own.timings.text) : def.attacks;
            // the importer measured these reaches from the pivot; the timings file has them from the muzzle or claw (the Whelp's
            // ember cough reached 1.4 m instead of 5 and could never hit anyone)
            if (def.attacks != null)
                foreach (var row in attacks)
                {
                    var measured = System.Array.Find(def.attacks, x => x != null && x.clip == row.clip);
                    if (measured?.hits == null || row.hits == null) continue;
                    for (int i = 0; i < row.hits.Length && i < measured.hits.Length; i++)
                        row.hits[i].zone.range = Mathf.Max(row.hits[i].zone.range, measured.hits[i].zone.range);
                }
            float height = BodyScale.MonsterHeight(def.height);
            float k = height / Mathf.Max(0.1f, def.height);
            m.Attacks = BodyScale.Scale(attacks, k);
            m._moveSpeed = def.moveSpeed * k; // longer legs: the walk cycle covers more ground, so feet don't slide
            m._wanderSpeed = def.wanderSpeed * k;
            m._strikeMin = def.preferredMin * k;
            m._strikeMax = def.preferredMax * k;
            m._bodyRadius = def.bodyRadius * k;
            bool standIn = own == null;
            m._wanderClip = standIn ? BossClips.Stalk : def.wanderClip;
            m._chaseClip = standIn ? BossClips.Stalk : def.chaseClip;
            m._alertClip = standIn ? BossClips.Roar : def.alertClip;
            m._hitClip = standIn ? "" : def.hitClip;
            m.BuildBody(own != null ? own.prefab : art ? art.shardmawPrefab : null, mats, player, cam, audio, def.crackColor, height);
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
                    if (!Walk(_wanderTarget, _wanderSpeed, dt, _wanderClip, _def.idleClip) || T >= _stateSeconds) EnterIdle();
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
                    if (TickAttack(dt)) StartRecover();
                    break;
                case State.Recover:
                    Glow(0.9f);
                    Play(_backStep ? Or(_def.backStepClip, _wanderClip) : Or(_def.combatIdleClip, _def.idleClip));
                    if (_backStep && T < 0.6f) StepBack(_moveSpeed * 0.6f, dt);
                    if (T >= _stateSeconds) StartStalk();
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
                    if (!Walk(_lair, _moveSpeed * 0.7f, dt, _wanderClip, _def.idleClip, 0.4f))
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
            _wanderTarget = _hall.Slide(_lair, p, _bodyRadius);
            Enter(State.Wander, 8f);
        }

        private bool TryAggro(float toPlayer)
        {
            bool punched = _punched;
            _punched = false;
            if (Player == null || Player.IsDead) return false;
            bool available = _hall.Aggro.IsFree || _hall.Aggro.IsHeldBy(_id);
            // it notices you only if you're in front of it (or very close), and not just after you step out of a portal
            var to = ToPlayer();
            bool inFront = Vector3.Angle(Flat(transform.forward), Flat(to)) < 60f;
            bool calm = Time.time < CalmUntil;
            if (!MonsterRules.ShouldAggro(toPlayer, punched, available, Mathf.Min(_def.aggroRadius, MonsterRules.SightRadius), inFront, calm)
                || !_hall.Aggro.TryAcquire(_id)) return false;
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

        /// <summary>Souls approach: straight at the player, hold at striking range facing them, strike when ready. Never sideways.</summary>
        private void TickStalk(float dt, float dist)
        {
            float fromLair = Flat(transform.position - _lair).magnitude;
            if (Player == null || Player.IsDead || MonsterRules.ShouldLeash(fromLair, dist))
            {
                StartReturn();
                return;
            }
            Glow(1f);
            var move = SoulsRules.Decide(dist, _strikeMin, _strikeMax);
            _held = move == SoulsMove.Hold ? _held + dt : 0f;
            var target = transform.position + ToPlayer();
            switch (move)
            {
                case SoulsMove.Run:
                    Walk(target, _moveSpeed, dt, _chaseClip, _def.idleClip, 0f);
                    break;
                case SoulsMove.Walk:
                    Walk(target, Mathf.Max(_wanderSpeed, _moveSpeed * 0.5f), dt, _wanderClip, _def.idleClip, 0f);
                    break;
                case SoulsMove.BackStep:
                    Face(ToPlayer(), dt);
                    StepBack(_moveSpeed * 0.5f, dt);
                    Play(Or(_def.backStepClip, _wanderClip));
                    break;
                default:
                    Face(ToPlayer(), dt);
                    Play(Or(_def.combatIdleClip, _def.idleClip));
                    break;
            }

            bool answer = _pressure >= 3 && move != SoulsMove.Run;
            if (!answer && (T < _stateSeconds || move == SoulsMove.Run || (move == SoulsMove.Hold && _held < 0.15f))) return;
            int pick = BossAi.PickAttack(Attacks, dist, false, LastAttack, Rng.NextDouble(), allowRepeat: T > _stateSeconds + 2.5f);
            if (pick < 0)
            {
                if (_held <= 2f) return;
                StartRecover(); // nothing fits from here: reposition with a step back
                _backStep = true;
                return;
            }
            _pressure = 0;
            Enter(State.Attack);
            StartAttack(pick);
        }

        /// <summary>After a strike: a short recovery (the player's window), sometimes a step back.</summary>
        private void StartRecover()
        {
            Enter(State.Recover, Roll(0.5f, 0.9f));
            _backStep = Rng.NextDouble() < 0.25;
            HideDecal();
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
            _pressure++;
            if (_state == State.Idle || _state == State.Sniff || _state == State.Wander || _state == State.Return)
                TryAggro(ToPlayer().magnitude); // a punch wakes it at once (if no other monster is fighting)
            else if (_state == State.Stalk && _pressure < 3) Play(_hitClip, true); // a flinch, but it doesn't stun-lock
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

        private static string Or(string a, string b) => string.IsNullOrEmpty(a) ? b : a;
        protected override Vector3 Constrain(Vector3 from, Vector3 to) => _hall.Slide(from, to, _bodyRadius);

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
