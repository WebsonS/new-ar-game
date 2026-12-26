using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Souls-style Gate boss living in its own territory at the far end of its realm (like a dragon on its perch):
    /// until the player comes within 8 m or hits it, it idles, patrols its 5 m circle and roars. Then: intro roar, and
    /// Souls rules - it closes in straight at you, holds at striking range facing you, telegraphs and strikes (Combatant
    /// runs the attack), recovers, sometimes steps back. It never circles and turns slowly enough to get behind it.
    /// Punches drain poise; at 0 it staggers. Phase 2 below 50% HP: roar, faster, more attacks. If the player retreats
    /// more than 14 m from its territory it walks home and slowly regains HP. Scaled to 3–3.5 m (BodyScale).
    /// </summary>
    public class BossController : Combatant
    {
        private enum State { Idle, Patrol, Roar, Stalk, Attack, Recover, Stagger, Return, Dead }

        private const float MaxTurnSpeed = 90f; // degrees per second: a giant can be outflanked

        public static BossController Current { get; private set; }

        private BossDefinition _def;
        private DungeonHall _realm;
        private Vector3 _home;
        private State _state;
        private float _stateSeconds, _held, _hp;
        private bool _crashed;
        private float _tempo = 1f;
        private int _pressure; // punches taken since its last attack: 3 and it answers at once (no free tap-spam)
        private float _moveSpeed, _strikeMin, _strikeMax, _bodyRadius;
        private Vector3 _patrolTarget;
        private bool _engaged, _introDone, _punched, _backStep;
        private bool _phase2, _phase2Pending;

        public bool Paused { get; set; }
        /// <summary>It has noticed the player and is fighting (false while it idles in or walks back to its territory).</summary>
        public bool Engaged => _engaged && IsAlive;
        public Vector3 Home => _home;
        public override bool IsAlive => _state != State.Dead;
        public override bool IsStaggered => _state == State.Stagger;

        private float SpeedMult => _phase2 ? _def.phase2Speed : 1f;

        protected override bool Armored => _state == State.Roar ||
                                           (_state == State.Attack && Attacks[AttackIndex].HyperArmorAt(T));
        protected override bool ShowsBar => _engaged;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => Current = null;

        public static BossController Spawn(BossDefinition def, GateRankDefinition gate, ArtLibrary art, MaterialLibrary mats,
            PlayerCombat player, Camera cam, AudioHub audio, DungeonHall realm, Vector3 home, Quaternion rotation, int round = 0)
        {
            var root = new GameObject("Boss_" + def.displayName);
            root.transform.SetParent(realm.MonsterRoot, false);
            root.transform.SetPositionAndRotation(home, rotation);
            var b = root.AddComponent<BossController>();
            b._def = def;
            b._realm = realm;
            b._home = home;
            b.DisplayName = def.displayName;
            b.Defense = def.defense;
            b.TurnSpeed = Mathf.Min(def.turnSpeed, MaxTurnSpeed);
            float height = BodyScale.BossHeight(def.height);
            float k = height / Mathf.Max(0.1f, def.height);
            b.Attacks = BodyScale.Scale(def.attacks, k);
            b._moveSpeed = def.moveSpeed * k;
            b._strikeMin = def.preferredMin * k;
            b._strikeMax = def.preferredMax * k;
            b._bodyRadius = Mathf.Min(0.45f * k, 0.9f);
            // each time all portals come round again the bosses are stronger, like the hall monsters (a level 4 player tapped the first one dead in 9 s)
            b.MaxHp = b.Hp = Mathf.Max(1, Mathf.RoundToInt(def.maxHp * gate.hpMultiplier * (1f + 0.5f * round)));
            b._hp = b.Hp;
            b.AttackPower = def.attack * gate.attackMultiplier * (1f + 0.35f * round);
            b._tempo = 1f / (1f + 0.25f * round); // later rounds: shorter pauses, so tapping loses but reading and dodging still wins
            b.XpReward = XpMath.MonsterXp(def.xpReward, gate.xpMultiplier);
            b.Poise = new PoiseMeter(def.poise * (1f + 0.5f * round), def.poiseRegenPerSecond, def.poiseRegenDelay);
            b.BuildBody(art ? art.BossPrefab(def.modelName) : null, mats, player, cam, audio, def.crackColor, height);
            var cool = new Color(0.6f, 0.85f, 1f);
            if (def.modelName == "Shardmaw") // the boss thread's light rig: near-black stone needs rims on shoulders and head
            {
                b.AddBodyLight(new Vector3(2.2f, 3.6f, -2.2f), 5f, 8f, cool);
                b.AddBodyLight(new Vector3(-2.2f, 3.6f, -2.2f), 5f, 8f, cool);
                b.AddBodyLight(new Vector3(-1.2f, 3.0f, 4.7f), 2.5f, 8f, cool); // soft key: lower this first if the stone looks pale
            }
            else b.AddBodyLight(new Vector3(0f, height * 1.15f, -height * 0.45f), 1.4f, height * 1.8f, cool); // a rim so a dark body reads
            b.TintBody(def.bodyTint);

            Current = b;
            b.EnterIdle();
            return b;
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
                bool shardmaw = _def.modelName == "Shardmaw";
                if (shardmaw && !_crashed && T + dt >= 1.5f) // the body hits the floor: thud, dust, a buzz on phones
                {
                    _crashed = true;
                    if (Audio) Audio.Play(Sfx.Slam, 1f);
                    HitMarker.Spawn(transform.position + Vector3.up * 0.05f, new Color(0.45f, 0.42f, 0.4f, 0.6f), 0.5f, Height * 1.6f, 0.9f);
                    if (Application.isMobilePlatform) Handheld.Vibrate();
                }
                if (shardmaw && T < 1.5f) // the head and a foreleg fall toward the player: slide back 0.8 m as it goes down
                    transform.position -= transform.forward * (0.8f / 1.5f) * Mathf.Min(dt, 1.5f - T);
                if (shardmaw) TickDeath(dt, _def.deathSeconds, 2.3f, 2.9f);
                else TickDeath(dt, _def.deathSeconds);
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
            if (!_engaged && Hp < MaxHp) // healing while it is not fighting
            {
                _hp = TerritoryRules.Regen(_hp, MaxHp, dt);
                Hp = Mathf.FloorToInt(_hp);
            }

            float dist = ToPlayer().magnitude;
            switch (_state)
            {
                case State.Idle:
                    Play(BossClips.Idle);
                    Glow(0.9f);
                    if (TryEngage(dist)) break;
                    if (T >= _stateSeconds) NextPassiveAction();
                    break;
                case State.Patrol:
                    Glow(0.9f);
                    if (TryEngage(dist)) break;
                    if (!Walk(_patrolTarget, _moveSpeed * 0.5f, dt, BossClips.Stalk, BossClips.Idle) || T >= _stateSeconds) EnterIdle();
                    break;
                case State.Roar:
                    if (_engaged) Face(ToPlayer(), dt);
                    else if (TryEngage(dist)) break;
                    Glow(2.5f);
                    if (T >= _stateSeconds)
                    {
                        if (_engaged) StartStalk();
                        else EnterIdle();
                    }
                    break;
                case State.Stalk:
                    TickStalk(dt * speed, dist);
                    break;
                case State.Attack:
                    if (TickAttack(dt * speed))
                    {
                        if (_phase2Pending) StartRoar(true);
                        else StartRecover();
                    }
                    break;
                case State.Recover:
                    Glow(1f);
                    Play(_backStep ? BossClips.Stalk : BossClips.Idle);
                    if (_backStep && T < 0.7f) StepBack(_moveSpeed * 0.6f, dt);
                    if (T >= _stateSeconds) StartStalk();
                    break;
                case State.Stagger:
                    Glow(0.35f);
                    if (T >= _def.staggerSeconds)
                    {
                        Poise.Refill();
                        if (_phase2Pending) StartRoar(true);
                        else StartStalk();
                    }
                    break;
                case State.Return:
                    Glow(0.7f);
                    if (TryEngage(dist)) break;
                    if (!Walk(_home, _moveSpeed * 0.7f, dt, BossClips.Stalk, BossClips.Idle, 0.6f)) EnterIdle();
                    break;
            }
        }

        // ---------------- its own business ----------------

        private void EnterIdle()
        {
            HideDecal();
            Enter(State.Idle, Roll(2f, 4.5f));
        }

        private void NextPassiveAction()
        {
            if (Rng.NextDouble() < 0.25)
            {
                Enter(State.Roar, BossClips.RoarSeconds); // a roar into the dark, to nobody
                Play(BossClips.Roar, true);
                if (Audio) Audio.Play(Sfx.Roar, 0.35f);
                return;
            }
            var p = _home + Quaternion.Euler(0f, Roll(0f, 360f), 0f) * Vector3.forward * Roll(1.5f, TerritoryRules.TerritoryRadius - 1f);
            _patrolTarget = Constrain(_home, p);
            Enter(State.Patrol, 10f);
        }

        private bool TryEngage(float dist)
        {
            bool hit = _punched;
            _punched = false;
            if (Player == null || Player.IsDead || !TerritoryRules.ShouldEngage(dist, hit)) return false;
            // 1 m inside the leash, or it would give up and start again on the same step
            if (Flat(PlayerTarget.Position(Cam) - _home).magnitude > TerritoryRules.LeashRadius - 1f) return false;
            _engaged = true;
            PublishVitals(true);
            if (_introDone) StartStalk();
            else
            {
                _introDone = true;
                Enter(State.Roar, _def.introSeconds);
                Play(_def.introClip, true);
                if (Audio) Audio.Play(Sfx.Roar);
            }
            return true;
        }

        // ---------------- fighting ----------------

        private void StartRoar(bool phase2)
        {
            HideDecal();
            Enter(State.Roar, BossClips.RoarSeconds);
            Play(BossClips.Roar, true);
            if (Audio) Audio.Play(Sfx.Roar);
            if (!phase2) return;
            _phase2 = true;
            _phase2Pending = false;
            EventBus.Publish(new BossPhaseEvent { Phase = 2 });
        }

        private void StartStalk()
        {
            Enter(State.Stalk, Roll(_def.stalkMin, _def.stalkMax) * (_phase2 ? 0.6f : 1f) * _tempo);
            AttackIndex = -1;
            _held = 0f;
            HideDecal();
        }

        private void StartRecover()
        {
            Enter(State.Recover, Roll(0.6f, 1.1f) * (_phase2 ? 0.7f : 1f) * Mathf.Lerp(1f, _tempo, 0.5f)); // the hit-back window shrinks only half as much
            _backStep = Rng.NextDouble() < 0.25;
            HideDecal();
        }

        private void StartReturn()
        {
            _engaged = false;
            _hp = Hp;
            PublishVitals(false);
            HideDecal();
            Enter(State.Return);
        }

        /// <summary>Souls approach: straight at the player, hold at striking range facing them, strike when ready. Never sideways.</summary>
        private void TickStalk(float dt, float dist)
        {
            if (_phase2Pending)
            {
                StartRoar(true);
                return;
            }
            var playerFromHome = Flat(PlayerTarget.Position(Cam) - _home).magnitude;
            if (Player == null || Player.IsDead || TerritoryRules.ShouldLeash(playerFromHome))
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
                    Walk(target, _moveSpeed, dt, BossClips.Stalk, BossClips.Idle, 0f);
                    break;
                case SoulsMove.Walk:
                    Walk(target, _moveSpeed * 0.6f, dt, BossClips.Stalk, BossClips.Idle, 0f);
                    break;
                case SoulsMove.BackStep:
                    Face(ToPlayer(), dt);
                    StepBack(_moveSpeed * 0.5f, dt);
                    Play(BossClips.Stalk);
                    break;
                default:
                    Face(ToPlayer(), dt);
                    Play(BossClips.Idle);
                    break;
            }

            bool answer = _pressure >= 3 && move != SoulsMove.Run;
            if (!answer && (T < _stateSeconds || move == SoulsMove.Run || (move == SoulsMove.Hold && _held < 0.2f))) return;
            int pick = BossAi.PickAttack(Attacks, dist, _phase2, LastAttack, Rng.NextDouble(), allowRepeat: T > _stateSeconds + 2.5f);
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
            _punched = true;
            _pressure++;
            _hp = Hp;
            if (!_phase2 && Hp > 0 && Hp <= MaxHp * _def.phase2Threshold) _phase2Pending = true;
            if (!_engaged && (_state == State.Idle || _state == State.Patrol || _state == State.Return || _state == State.Roar))
                TryEngage(ToPlayer().magnitude); // a sneak attack wakes it at once
        }

        protected override Vector3 Constrain(Vector3 from, Vector3 to) => _realm ? _realm.Slide(from, to, _bodyRadius) : to;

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
