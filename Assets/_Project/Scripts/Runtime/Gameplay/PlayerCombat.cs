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
    /// First-person player: HP/mana/stamina, attack (ATTACK button, held = repeat at the attack cooldown; lands on the
    /// nearest boss or hall monster whose body is within reach and roughly in front, at any height: a spark where it
    /// lands, a grey puff where it doesn't), block (BLOCK held, costs stamina per hit; empty stamina = guard break),
    /// dodge (DODGE: a 2.2 m dash with 0.2 s of invulnerability, DashRules), potion, and placeholder fists parented to the
    /// camera that jab at the crosshair. Outside a dodge's i-frames, standing in a hit zone during its active frames hits.
    /// </summary>
    public class PlayerCombat : MonoBehaviour
    {
        private PlayerConfig _cfg;
        private PlayerProgression _progression;
        private Inventory _inventory;
        private ItemDefinition _potion;
        private AudioHub _audio;
        private Camera _cam;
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
        private StaminaMeter _stamina;
        private float _guardBrokenUntil;
        private int _lastStaminaShown = -1;
        private float _nextStaminaFlash;
        private bool _attackHeld, _blockHeld;
        private float _dashStart = -10f;
        private bool _aimInReach;
        private Transform _weapon;            // held in the right fist, follows it (camera child, not under the scaled capsule)
        private readonly System.Collections.Generic.List<Material> _weaponMats = new System.Collections.Generic.List<Material>();
        private float _weaponBonus;
        private const float WeaponReach = 0.3f;
        private const float WeaponMaxLength = 1.0f; // the art thread's weapons are 0.6-0.75 m; only shrink anything bigger
        /// <summary>Gloved hand closed round the grip (same pivot as every weapon); shown with an imported weapon instead of the right fist.</summary>
        public GameObject GripHand;
        /// <summary>Rigged first-person arms (Art/Hands) and the potion bottle; when set they replace the capsule fists.</summary>
        public GameObject HandsPrefab, PotionPrefab;
        private FirstPersonHands _hands;
        private bool _modelWeapon;
        // camera-local rest pose from the art thread's portrait test: the whole weapon visible, tip up, cutting side away
        private static readonly Vector3 HeldPos = new Vector3(0.085f, -0.20f, 0.46f);
        private static readonly Quaternion HeldRot = Quaternion.LookRotation(new Vector3(-0.12f, 1f, 0.38f), new Vector3(-0.75f, 0f, 1f));

        public int Hp { get; private set; }
        public int MaxHp => _derived.MaxHp;
        public int Mana => Mathf.FloorToInt(_mana);
        public bool IsDead => Hp <= 0;
        public bool IsBlocking => _blocking;
        public float Stamina => _stamina.Current;
        public float TelegraphBonus => _derived.TelegraphBonus;
        public DerivedStats Derived => _derived;
        /// <summary>Attack power the held weapon adds to every punch (0 with bare fists).</summary>
        public float WeaponBonus => _weaponBonus;

        /// <summary>Invulnerable right now: the first 0.2 s of a dodge (hit windows pass through).</summary>
        public bool IsInvulnerable => DashRules.Invulnerable(Time.time - _dashStart);
        /// <summary>0..1 of the attack cooldown left (the ATTACK button's wedge).</summary>
        public float AttackCooldown01 => _derived.AttackCooldown > 0f ? Mathf.Clamp01((_nextPunch - Time.time) / _derived.AttackCooldown) : 0f;
        /// <summary>0..1 of the dodge cooldown left (the DODGE button's wedge).</summary>
        public float DodgeCooldown01 => Mathf.Clamp01(1f - (Time.time - _dashStart) / DashRules.Cooldown);
        /// <summary>Moves the body for a dodge (set by the bootstrap).</summary>
        public PlayerLocomotion Locomotion;

        /// <summary>A potion was drunk (the tutorial waits for this).</summary>
        public event System.Action PotionUsed;
        /// <summary>Combat input on/off: the HUD shows or hides the action buttons.</summary>
        public event System.Action<bool> CombatEnabledChanged;

        public void Init(PlayerConfig cfg, PlayerProgression progression, Inventory inventory, ItemDefinition potion,
            AudioHub audio, Camera cam, Material fistMaterial)
        {
            _cfg = cfg;
            _progression = progression;
            _inventory = inventory;
            _potion = potion;
            _audio = audio;
            _cam = cam;
            _stamina = new StaminaMeter(cfg.maxStamina, cfg.staminaRegenPerSecond, cfg.staminaRegenDelay);

            _fistLRest = new Vector3(-0.17f, -0.2f, 0.38f);
            _fistRRest = new Vector3(0.17f, -0.2f, 0.38f);
            _fistL = MakeFist("FistL", _fistLRest, fistMaterial);
            _fistR = MakeFist("FistR", _fistRRest, fistMaterial);
            if (HandsPrefab) _hands = FirstPersonHands.Create(HandsPrefab, PotionPrefab, _cam);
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
            if (_hands) _hands.gameObject.SetActive(visible);
            if (_fistL) _fistL.gameObject.SetActive(visible && !_hands);
            if (_fistR) _fistR.gameObject.SetActive(visible && !_hands && !(_modelWeapon && GripHand && _weapon));
            if (_weapon) _weapon.gameObject.SetActive(visible);
        }

        /// <summary>
        /// Holds <paramref name="def"/> (null = bare fists) in the right fist: its imported model, else a blade of primitives
        /// glowing in its colour, brighter per star. Every punch then swings it, adds its bonus and reaches 0.3 m further.
        /// </summary>
        public void SetWeapon(WeaponDefinition def, int tier, MaterialLibrary mats)
        {
            if (_weapon) Destroy(_weapon.gameObject);
            foreach (var m in _weaponMats)
                if (m) Destroy(m);
            _weaponMats.Clear();
            _weapon = null;
            _weaponBonus = def != null ? MergeRules.Bonus(def.baseDamageBonus, tier) : 0f;
            if (def == null)
            {
                if (_hands) _hands.SetArmed(false);
                return;
            }

            _weapon = new GameObject("Weapon_" + def.id).transform;
            _weapon.SetParent(_hands && _hands.WeaponR ? _hands.WeaponR : _cam.transform, false); // the hand's socket: zero offset
            var glow = def.color * (1f + 0.6f * tier);
            _modelWeapon = def.prefab;
            if (def.prefab)
            {
                glow = Color.white * (tier == 0 ? 2f : tier == 1 ? 3.5f : 5f + (tier - 2) * 1.5f); // the maps hold the colour: scale white
                var inst = Instantiate(def.prefab, _weapon, false);
                if (GripHand && !_hands) Instantiate(GripHand, _weapon, false);
                foreach (var c in inst.GetComponentsInChildren<Collider>()) Destroy(c);
                var renderers = inst.GetComponentsInChildren<Renderer>();
                var bounds = new Bounds();
                bool any = false;
                foreach (var r in renderers)
                {
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    foreach (var m in r.materials) // instances: tinted per weapon and tier
                    {
                        _weaponMats.Add(m);
                        if (m.HasProperty("_EmissionMap") && m.GetTexture("_EmissionMap")) MaterialLibrary.SetEmission(m, glow); // glowing parts only
                    }
                    if (r is MeshRenderer && r.GetComponent<MeshFilter>() && r.GetComponent<MeshFilter>().sharedMesh)
                    {
                        var b = r.GetComponent<MeshFilter>().sharedMesh.bounds; // model space: the spec puts the grip at the origin
                        if (any) bounds.Encapsulate(b); else bounds = b;
                        any = true;
                    }
                }
                float length = any ? bounds.size.magnitude : 0f;
                if (length > WeaponMaxLength) inst.transform.localScale *= WeaponMaxLength / length;
            }
            else
            {
                var blade = new Material(mats.monsterGlow);
                MaterialLibrary.SetColor(blade, glow);
                MaterialLibrary.SetEmission(blade, glow);
                _weaponMats.Add(blade);
                var dark = MaterialLibrary.CreateLit("MX_WeaponGrip", new Color(0.12f, 0.09f, 0.07f), 0.3f, 0.4f, Color.black);
                _weaponMats.Add(dark);
                WeaponPart(PrimitiveType.Cube, dark, new Vector3(0f, 0f, 0.02f), new Vector3(0.03f, 0.03f, 0.13f));
                WeaponPart(PrimitiveType.Cube, dark, new Vector3(0f, 0f, 0.09f), new Vector3(0.13f, 0.025f, 0.03f));
                WeaponPart(PrimitiveType.Cube, blade, new Vector3(0f, 0f, 0.3f), new Vector3(0.045f, 0.012f, 0.4f));
                var tip = WeaponPart(PrimitiveType.Cube, blade, new Vector3(0f, 0f, 0.5f), new Vector3(0.032f, 0.012f, 0.032f));
                tip.localRotation = Quaternion.Euler(0f, 45f, 0f);
            }
            FirstPersonHands.SetLayer(_weapon.gameObject);
            SetFistsVisible(_fistsWanted);
            FollowFist();
        }

        private Transform WeaponPart(PrimitiveType type, Material mat, Vector3 pos, Vector3 scale)
        {
            var go = GameObject.CreatePrimitive(type);
            Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(_weapon, false);
            go.transform.localPosition = pos;
            go.transform.localScale = scale;
            var r = go.GetComponent<Renderer>();
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return go.transform;
        }

        /// <summary>The weapon sits in the right fist, blade up and toward the crosshair; it tips forward as the fist jabs.</summary>
        private void FollowFist()
        {
            if (_hands) _hands.SetArmed(_weapon);
            if (!_weapon || !_fistR || (_hands && _hands.WeaponR)) return; // the arm clips move the weapon
            float jab = Mathf.InverseLerp(_fistRRest.z, 0.62f, _fistR.localPosition.z);
            if (_modelWeapon)
            {
                // chop: the tip tips forward and the cutting side (+Y) comes round to face the monster
                _weapon.localPosition = HeldPos + new Vector3(-0.03f, 0.06f, 0.16f) * jab;
                _weapon.localRotation = Quaternion.Slerp(HeldRot, Quaternion.Euler(55f, 0f, 0f) * HeldRot, jab);
                return;
            }
            _weapon.localPosition = _fistR.localPosition + new Vector3(0f, 0.02f, 0.02f);
            _weapon.localRotation = Quaternion.Euler(Mathf.Lerp(-30f, 10f, jab), -5f, Mathf.Lerp(0f, -30f, jab));
        }

        public void RecalculateStats(bool fullHeal)
        {
            float hpPct = MaxHp > 0 ? Hp / (float)MaxHp : 1f;
            _derived = _progression.Derived(_cfg.coefficients);
            Hp = fullHeal ? _derived.MaxHp : Mathf.Clamp(Mathf.RoundToInt(hpPct * _derived.MaxHp), 1, _derived.MaxHp);
            if (fullHeal)
            {
                _mana = _derived.MaxMana;
                _stamina?.Refill();
            }
            _mana = Mathf.Min(_mana, _derived.MaxMana);
            PublishVitals();
        }

        public void SetCombatEnabled(bool enabled)
        {
            _combatEnabled = enabled;
            SetFistsVisible(enabled || _fistsWanted);
            if (!enabled)
            {
                _attackHeld = _blockHeld = false;
                SetBlocking(false);
            }
            CombatEnabledChanged?.Invoke(enabled);
        }

        // ---------- input (buttons, keys) ----------

        /// <summary>ATTACK pressed / released: one swing now, then one per attack cooldown while held.</summary>
        public void SetAttackHeld(bool held)
        {
            _attackHeld = held && _combatEnabled;
            if (_attackHeld) TryPunch();
        }

        /// <summary>BLOCK pressed / released: the guard is up while held (after a guard break it comes back by itself).</summary>
        public void SetBlockHeld(bool held)
        {
            _blockHeld = held && _combatEnabled;
            SetBlocking(_blockHeld);
        }

        /// <summary>DODGE: dash along the stick (x right, y forward), backward when it is idle.</summary>
        public void TryDodge(Vector2 stick)
        {
            if (!_combatEnabled || IsDead || !Locomotion || !DashRules.Ready(Time.time, _dashStart)) return;
            if (!_stamina.TrySpend(DashRules.StaminaCost))
            {
                FlashNoStamina();
                return;
            }
            _dashStart = Time.time;
            SetBlocking(false);
            DashRules.Direction(stick.x, stick.y, out var dx, out var dy);
            var f = Vector3.ProjectOnPlane(_cam.transform.forward, Vector3.up);
            if (f.sqrMagnitude < 0.001f) f = Vector3.ProjectOnPlane(_cam.transform.up, Vector3.up);
            f.Normalize();
            var r = new Vector3(f.z, 0f, -f.x);
            Locomotion.Dash(r * dx + f * dy);
            if (_audio) _audio.Play(Sfx.PunchWhiff, 0.5f);
            PublishVitals();
        }

        private void FlashNoStamina()
        {
            if (Time.time < _nextStaminaFlash) return;
            _nextStaminaFlash = Time.time + 1f;
            EventBus.Publish(new CenterFlashEvent("NO STAMINA", new Color(0.9f, 0.8f, 0.3f)));
        }

        private void Update()
        {
            if (!_blocking) _stamina.Tick(Time.deltaTime); // no regen while the guard is up
            int st = Mathf.FloorToInt(_stamina.Current);
            if (st != _lastStaminaShown) PublishVitals();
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

            FollowFist();
            UpdateAim();

            if (!_combatEnabled) return;
            if (_attackHeld) TryPunch(); // held ATTACK repeats at the cooldown
            bool dashing = Time.time - _dashStart < DashRules.Duration;
            if (_blockHeld && !_blocking && !dashing) SetBlocking(true); // back up after a dodge or a guard break

            // Laptop keys: Space = block (hold), Shift = dodge along WASD, F = potion. Left click on the world = attack.
            var kb = Keyboard.current;
            if (kb == null) return;
            if (kb.spaceKey.wasPressedThisFrame) SetBlockHeld(true);
            if (kb.spaceKey.wasReleasedThisFrame) SetBlockHeld(false);
            if (kb.leftShiftKey.wasPressedThisFrame) TryDodge(PlayerRig.KeyboardMove);
            if (kb.fKey.wasPressedThisFrame) TryUsePotion();
        }

        public void TryPunch()
        {
            if (IsDead || _blocking || Time.time < _nextPunch) return;
            if (!_stamina.TrySpend(_cfg.punchStaminaCost))
            {
                FlashNoStamina();
                return;
            }
            _nextPunch = Time.time + _derived.AttackCooldown;
            PublishVitals();
            var fist = _leftNext && !_weapon ? _fistL : _fistR; // a held weapon swings on every punch
            _leftNext = !_leftNext;
            if (_hands) _hands.Strike(fist == _fistL, _derived.AttackCooldown);
            else
            {
                if (_jab != null) StopCoroutine(_jab);
                _jab = StartCoroutine(Jab(fist, fist == _fistL ? _fistLRest : _fistRRest));
            }

            // Judge reach and aim on the floor plane against the body's footprint: pointing anywhere at it, head to feet, counts.
            var target = FindTarget(out bool tooFar, out var contact);
            if (target == null)
            {
                if (_audio) _audio.Play(Sfx.PunchWhiff);
                HitMarker.Spawn(_cam.transform.position + _cam.transform.forward * 0.85f - Vector3.up * 0.08f, new Color(0.8f, 0.8f, 0.8f, 0.6f), 0.06f, 0.18f, 0.25f);
                if (tooFar) EventBus.Publish(new PunchMissedEvent { TooFar = true });
                return;
            }

            bool staggered = target.IsStaggered;
            bool crit = staggered || CombatMath.RollCrit(_rng.NextDouble(), _derived.CritChance);
            var input = new DamageInput
            {
                AttackPower = _derived.PhysicalPower + _weaponBonus,
                SkillMultiplier = 1f,
                TargetDefense = target.Defense,
                IsCrit = crit,
                CritMultiplier = staggered ? Mathf.Max(2f, _derived.CritMultiplier) : _derived.CritMultiplier,
                Variance = CombatMath.VarianceFromRoll(_rng.NextDouble())
            };
            int dmg = CombatMath.ComputeDamage(input);
            target.TakeHit(dmg, crit, PoiseMeter.PunchPoiseDamage(_derived.PhysicalPower + Mathf.RoundToInt(_weaponBonus)));
            if (_audio) _audio.Play(Sfx.PunchHit, crit ? 1f : 0.8f);
            // spark on the body, never in front of the hand: at least 1.3 m out, warm and soft (a white flash covered the weapon)
            var camPos = _cam.transform.position;
            var spark = (contact - camPos).sqrMagnitude < 1.69f ? camPos + (contact - camPos).normalized * 1.3f : contact;
            HitMarker.Spawn(spark, crit ? new Color(1f, 0.75f, 0.25f, 0.5f) : new Color(1f, 0.55f, 0.25f, 0.4f), 0.04f, crit ? 0.18f : 0.12f, 0.15f);
            EventBus.Publish(new CenterFlashEvent(crit ? $"CRITICAL  {dmg}" : dmg.ToString(),
                crit ? new Color(1f, 0.85f, 0.3f) : Color.white));
        }

        private Combatant FindTarget(out bool tooFar, out Vector3 contact)
        {
            var fwd = Vector3.ProjectOnPlane(_cam.transform.forward, Vector3.up);
            if (fwd.sqrMagnitude < 0.001f) fwd = Vector3.ProjectOnPlane(_cam.transform.up, Vector3.up); // looking straight down
            return Combatant.FindPunchTarget(PlayerTarget.Position(_cam), fwd, _cfg.punchReach + (_weapon ? WeaponReach : 0f), _cfg.punchFacingAngle, out tooFar, out contact);
        }

        /// <summary>The crosshair turns red when a punch would land right now.</summary>
        private void UpdateAim()
        {
            bool inReach = _combatEnabled && !IsDead && FindTarget(out _, out _) != null;
            if (inReach == _aimInReach) return;
            _aimInReach = inReach;
            EventBus.Publish(new AimChangedEvent { InReach = inReach });
        }

        /// <summary>Tutorial: a scratch so the potion has something to heal.</summary>
        public void SetHpFraction(float fraction)
        {
            Hp = Mathf.Clamp(Mathf.RoundToInt(MaxHp * fraction), 1, MaxHp);
            PublishVitals();
        }

        private IEnumerator Jab(Transform fist, Vector3 rest)
        {
            var forward = new Vector3(rest.x * 0.15f, -0.04f, 0.62f); // straight out under the crosshair
            float t = 0f;
            while (t < 0.07f) { t += Time.deltaTime; fist.localPosition = Vector3.Lerp(rest, forward, t / 0.07f); yield return null; }
            t = 0f;
            while (t < 0.14f) { t += Time.deltaTime; fist.localPosition = Vector3.Lerp(forward, rest, t / 0.14f); yield return null; }
            fist.localPosition = rest;
            _jab = null;
        }

        private void SetBlocking(bool blocking)
        {
            if (blocking && (Time.time < _guardBrokenUntil || !_stamina.CanAct)) blocking = false;
            if (_blocking == blocking) return;
            _blocking = blocking && !IsDead;
            if (_hands) _hands.SetBlocking(_blocking);
            EventBus.Publish(new PlayerBlockChangedEvent { Blocking = _blocking });
        }

        /// <summary>
        /// A boss or monster hit landed on the player's body. A held block removes blockDamageReduction of it (all of it for
        /// fully blockable attacks) and costs stamina; with too little stamina the guard breaks.
        /// </summary>
        public void ReceiveBossHit(float attackPower, bool fullyBlockable)
        {
            if (IsDead) return;
            int raw = CombatMath.ComputeDamage(new DamageInput
            {
                AttackPower = attackPower,
                SkillMultiplier = 1f,
                TargetDefense = _derived.Defense,
                Variance = CombatMath.VarianceFromRoll(_rng.NextDouble())
            });
            int dmg = raw;
            bool blocked = false, guardBroke = false;
            if (_blocking)
            {
                float cost = StaminaMeter.BlockCost(raw, _derived.BlockReduction, _cfg.blockStaminaPerDamage);
                if (_stamina.AbsorbBlock(cost))
                {
                    blocked = true;
                    dmg = fullyBlockable ? 0 : Mathf.RoundToInt(raw * (1f - _cfg.blockDamageReduction));
                }
                else
                {
                    guardBroke = true;
                    dmg = Mathf.RoundToInt(raw * _cfg.guardBreakDamageFactor);
                    SetBlocking(false);
                    _guardBrokenUntil = Time.time + _cfg.guardBreakSeconds;
                }
            }
            Hp = Mathf.Max(0, Hp - dmg);
            if (_audio) _audio.Play(guardBroke ? Sfx.GuardBreak : blocked ? Sfx.Block : Sfx.PlayerHurt);
            EventBus.Publish(new PlayerDamagedEvent { Amount = dmg, Blocked = blocked });
            string text = guardBroke ? $"GUARD BROKEN  -{dmg}" : blocked ? (dmg > 0 ? $"BLOCKED  -{dmg}" : "BLOCKED") : $"-{dmg} HP";
            EventBus.Publish(new CenterFlashEvent(text,
                blocked ? new Color(0.5f, 0.85f, 1f) : guardBroke ? new Color(1f, 0.6f, 0.2f) : new Color(1f, 0.3f, 0.3f)));
#if UNITY_ANDROID || UNITY_IOS
            if (!blocked) Handheld.Vibrate();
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
            if (_hands) _hands.Drink();
            int heal = Mathf.CeilToInt(MaxHp * _potion.healPercent);
            Hp = Mathf.Min(MaxHp, Hp + heal);
            _mana = Mathf.Min(_derived.MaxMana, _mana + _derived.MaxMana * _potion.manaPercent);
            EventBus.Publish(new CenterFlashEvent($"+{heal} HP", new Color(0.4f, 1f, 0.5f)));
            EventBus.Publish(new ProgressionChangedEvent());
            PublishVitals();
            PotionUsed?.Invoke();
            return true;
        }

        public void PublishVitals()
        {
            _lastStaminaShown = _stamina != null ? Mathf.FloorToInt(_stamina.Current) : 0;
            EventBus.Publish(new PlayerVitalsChangedEvent
            {
                Hp = Hp, MaxHp = _derived.MaxHp, Mana = Mana, MaxMana = _derived.MaxMana,
                Stamina = _lastStaminaShown, MaxStamina = _stamina != null ? Mathf.RoundToInt(_stamina.Max) : 0
            });
        }
    }
}
