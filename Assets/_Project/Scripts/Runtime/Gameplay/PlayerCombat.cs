using System.Collections;
using MonarkX.Audio;
using MonarkX.Core;
using MonarkX.Data;
using MonarkX.Logic;
using UnityEngine;
using UnityEngine.InputSystem;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// First-person player: HP/mana, punch (tap), block (hold), skill (swipe – locked in the slice),
    /// potion, and placeholder fists parented to the AR camera.
    /// </summary>
    public class PlayerCombat : MonoBehaviour
    {
        private PlayerConfig _cfg;
        private PlayerProgression _progression;
        private Inventory _inventory;
        private ItemDefinition _potion;
        private AudioHub _audio;
        private Camera _cam;
        private GestureInput _input;
        private DerivedStats _derived;
        private readonly System.Random _rng = new System.Random();

        private Transform _fistL, _fistR;
        private Vector3 _fistLRest, _fistRRest;
        private bool _leftNext;
        private bool _blocking;
        private bool _combatEnabled;
        private float _nextPunch;
        private float _nextPotion;
        private float _mana;
        private Coroutine _jab;

        public int Hp { get; private set; }
        public int MaxHp => _derived.MaxHp;
        public int Mana => Mathf.FloorToInt(_mana);
        public bool IsDead => Hp <= 0;
        public bool IsBlocking => _blocking;
        public float DodgeDistance => _derived.DodgeDistance;
        public float TelegraphBonus => _derived.TelegraphBonus;
        public DerivedStats Derived => _derived;

        public void Init(PlayerConfig cfg, PlayerProgression progression, Inventory inventory, ItemDefinition potion,
            AudioHub audio, Camera cam, GestureInput input, Material fistMaterial)
        {
            _cfg = cfg;
            _progression = progression;
            _inventory = inventory;
            _potion = potion;
            _audio = audio;
            _cam = cam;
            _input = input;
            _input.holdSeconds = cfg.holdToBlockSeconds;
            _input.Tapped += _ => { if (_combatEnabled) TryPunch(); };
            _input.HoldStarted += () => { if (_combatEnabled) SetBlocking(true); };
            _input.HoldEnded += () => SetBlocking(false);
            _input.Swiped += d => { if (_combatEnabled) OnSwipe(d); };

            _fistLRest = new Vector3(-0.17f, -0.2f, 0.38f);
            _fistRRest = new Vector3(0.17f, -0.2f, 0.38f);
            _fistL = MakeFist("FistL", _fistLRest, fistMaterial);
            _fistR = MakeFist("FistR", _fistRRest, fistMaterial);
            SetFistsVisible(false);

            RecalculateStats(true);
        }

        private Transform MakeFist(string name, Vector3 localPos, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Capsule);
            Destroy(go.GetComponent<Collider>());
            go.name = name;
            go.transform.SetParent(_cam.transform, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.Euler(80f, 0f, 0f);
            go.transform.localScale = new Vector3(0.07f, 0.07f, 0.07f);
            var r = go.GetComponent<Renderer>();
            if (mat) r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go.transform;
        }

        /// <summary>Set by the debug POV switcher: third-person views hide the first-person fists.</summary>
        public bool FistsHiddenByPov
        {
            get => _fistsHiddenByPov;
            set { _fistsHiddenByPov = value; SetFistsVisible(_fistsWanted); }
        }
        private bool _fistsHiddenByPov, _fistsWanted;

        public void SetFistsVisible(bool visible)
        {
            _fistsWanted = visible;
            visible &= !_fistsHiddenByPov;
            if (_fistL) _fistL.gameObject.SetActive(visible);
            if (_fistR) _fistR.gameObject.SetActive(visible);
        }

        public void RecalculateStats(bool fullHeal)
        {
            float hpPct = MaxHp > 0 ? Hp / (float)MaxHp : 1f;
            _derived = _progression.Derived(_cfg.coefficients);
            Hp = fullHeal ? _derived.MaxHp : Mathf.Clamp(Mathf.RoundToInt(hpPct * _derived.MaxHp), 1, _derived.MaxHp);
            if (fullHeal) _mana = _derived.MaxMana;
            _mana = Mathf.Min(_mana, _derived.MaxMana);
            PublishVitals();
        }

        public void SetCombatEnabled(bool enabled)
        {
            _combatEnabled = enabled;
            _input.enabled = enabled;
            SetFistsVisible(enabled || _fistsWanted);
            if (!enabled) SetBlocking(false);
        }

        private void Update()
        {
            if (_derived.MaxMana > 0 && _mana < _derived.MaxMana)
            {
                int before = Mana;
                _mana = Mathf.Min(_derived.MaxMana, _mana + _derived.ManaRegenPerSecond * Time.deltaTime);
                if (Mana != before) PublishVitals();
            }

            // Fist idle sway / block pose
            if (_fistL && _fistL.gameObject.activeSelf && _jab == null)
            {
                float sway = Mathf.Sin(Time.time * 2f) * 0.006f;
                var l = _blocking ? new Vector3(-0.06f, -0.08f, 0.3f) : _fistLRest + new Vector3(0f, sway, 0f);
                var r = _blocking ? new Vector3(0.06f, -0.07f, 0.31f) : _fistRRest + new Vector3(0f, -sway, 0f);
                _fistL.localPosition = Vector3.Lerp(_fistL.localPosition, l, Time.deltaTime * 14f);
                _fistR.localPosition = Vector3.Lerp(_fistR.localPosition, r, Time.deltaTime * 14f);
            }

            // Editor / keyboard shortcuts
            var kb = Keyboard.current;
            if (kb == null || !_combatEnabled) return;
            if (kb.spaceKey.wasPressedThisFrame) SetBlocking(true);
            if (kb.spaceKey.wasReleasedThisFrame) SetBlocking(false);
            if (kb.qKey.wasPressedThisFrame) OnSwipe(Vector2.up);
            if (kb.fKey.wasPressedThisFrame) TryUsePotion();
        }

        public void TryPunch()
        {
            if (IsDead || _blocking || Time.time < _nextPunch) return;
            _nextPunch = Time.time + _derived.AttackCooldown;
            var fist = _leftNext ? _fistL : _fistR;
            _leftNext = !_leftNext;
            if (_jab != null) StopCoroutine(_jab);
            _jab = StartCoroutine(Jab(fist, fist == _fistL ? _fistLRest : _fistRRest));

            var target = FindTarget();
            if (target == null)
            {
                if (_audio) _audio.Play(Sfx.PunchWhiff);
                return;
            }

            bool crit = CombatMath.RollCrit(_rng.NextDouble(), _derived.CritChance);
            var input = new DamageInput
            {
                AttackPower = _derived.PhysicalPower,
                SkillMultiplier = 1f,
                TargetDefense = target.Defense,
                IsCrit = crit,
                CritMultiplier = _derived.CritMultiplier,
                Variance = CombatMath.VarianceFromRoll(_rng.NextDouble())
            };
            int dmg = CombatMath.ComputeDamage(input);
            target.TakeHit(dmg, crit);
            if (_audio) _audio.Play(Sfx.PunchHit, crit ? 1f : 0.8f);
            EventBus.Publish(new CenterFlashEvent(crit ? $"CRITICAL  {dmg}" : dmg.ToString(),
                crit ? new Color(1f, 0.85f, 0.3f) : Color.white));
        }

        /// <summary>Sphere-cast from screen centre, then aim-assist cone among living monsters.</summary>
        private MonsterController FindTarget()
        {
            var camT = _cam.transform;
            var origin = PlayerTarget.Position(_cam);
            var ray = new Ray(origin, camT.forward);
            if (Physics.SphereCast(ray, _cfg.punchRadius, out var hit, _cfg.punchRange, ~0, QueryTriggerInteraction.Collide))
            {
                var m = hit.collider.GetComponentInParent<MonsterController>();
                if (m != null && m.IsAlive) return m;
            }

            MonsterController best = null;
            float bestAngle = _cfg.aimAssistAngle;
            foreach (var m in MonsterController.Active)
            {
                if (m == null || !m.IsAlive) continue;
                var to = m.AimPoint - origin;
                // Judge aim on the floor plane only. A small monster right in front of you sits 40°+ below
                // the screen centre when you hold the phone level, which a 3D cone would reject.
                var flatTo = Vector3.ProjectOnPlane(to, Vector3.up);
                var flatFwd = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
                if (flatTo.magnitude > _cfg.punchRange || flatFwd.sqrMagnitude < 0.0001f) continue;
                float angle = Vector3.Angle(flatFwd, flatTo);
                if (angle <= bestAngle)
                {
                    bestAngle = angle;
                    best = m;
                }
            }
            return best;
        }

        private IEnumerator Jab(Transform fist, Vector3 rest)
        {
            var forward = rest + new Vector3(-rest.x * 0.8f, 0.12f, 0.22f);
            float t = 0f;
            while (t < 0.07f) { t += Time.deltaTime; fist.localPosition = Vector3.Lerp(rest, forward, t / 0.07f); yield return null; }
            t = 0f;
            while (t < 0.14f) { t += Time.deltaTime; fist.localPosition = Vector3.Lerp(forward, rest, t / 0.14f); yield return null; }
            fist.localPosition = rest;
            _jab = null;
        }

        private void SetBlocking(bool blocking)
        {
            if (_blocking == blocking) return;
            _blocking = blocking && !IsDead;
            EventBus.Publish(new PlayerBlockChangedEvent { Blocking = _blocking });
        }

        private void OnSwipe(Vector2 delta)
        {
            if (_progression.SkillPointsUnlocked)
                EventBus.Publish(new SystemMessageEvent(
                    $"Skill slot: EMPTY. You hold {_progression.SkillPoints} Skill Point(s), but no skill can be learned yet.", 2.5f));
            else
                EventBus.Publish(new SystemMessageEvent("Skill: [LOCKED]. Requirements not met.", 2f));
            EventBus.Publish(new CenterFlashEvent("LOCKED", new Color(0.6f, 0.7f, 0.8f)));
        }

        public void ReceiveAttack(int attackPower)
        {
            if (IsDead) return;
            var input = new DamageInput
            {
                AttackPower = attackPower,
                SkillMultiplier = 1f,
                TargetDefense = _derived.Defense,
                Blocked = _blocking,
                BlockReduction = _derived.BlockReduction,
                Variance = CombatMath.VarianceFromRoll(_rng.NextDouble())
            };
            int dmg = CombatMath.ComputeDamage(input);
            Hp = Mathf.Max(0, Hp - dmg);
            if (_audio) _audio.Play(_blocking ? Sfx.Block : Sfx.PlayerHurt);
            EventBus.Publish(new PlayerDamagedEvent { Amount = dmg, Blocked = _blocking });
            EventBus.Publish(new CenterFlashEvent(_blocking ? $"BLOCKED  -{dmg}" : $"-{dmg} HP",
                _blocking ? new Color(0.5f, 0.85f, 1f) : new Color(1f, 0.3f, 0.3f)));
#if UNITY_ANDROID || UNITY_IOS
            if (!_blocking) Handheld.Vibrate();
#endif
            PublishVitals();
            if (Hp <= 0)
            {
                SetBlocking(false);
                EventBus.Publish(new PlayerDiedEvent());
            }
        }

        public void NotifyDodged()
        {
            EventBus.Publish(new PlayerDodgedEvent());
            EventBus.Publish(new CenterFlashEvent("DODGED", new Color(0.5f, 1f, 0.8f)));
        }

        public bool TryUsePotion()
        {
            if (_potion == null || IsDead) return false;
            if (Time.time < _nextPotion)
            {
                EventBus.Publish(new CenterFlashEvent("POTION COOLDOWN", Color.gray));
                return false;
            }
            if (Hp >= MaxHp && _mana >= _derived.MaxMana)
            {
                EventBus.Publish(new SystemMessageEvent("HP is already full.", 1.5f));
                return false;
            }
            if (!_inventory.TryRemove(_potion.id)) return false;
            _nextPotion = Time.time + _potion.cooldownSeconds;
            int heal = Mathf.CeilToInt(MaxHp * _potion.healPercent);
            Hp = Mathf.Min(MaxHp, Hp + heal);
            _mana = Mathf.Min(_derived.MaxMana, _mana + _derived.MaxMana * _potion.manaPercent);
            EventBus.Publish(new CenterFlashEvent($"+{heal} HP", new Color(0.4f, 1f, 0.5f)));
            EventBus.Publish(new ProgressionChangedEvent());
            PublishVitals();
            return true;
        }

        public void PublishVitals() => EventBus.Publish(new PlayerVitalsChangedEvent
        {
            Hp = Hp, MaxHp = _derived.MaxHp, Mana = Mana, MaxMana = _derived.MaxMana
        });
    }
}
