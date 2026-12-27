using System;
using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Moves the player through the dungeon hall: the stick (or WASD) walks in the direction the camera faces, speed
    /// proportional to the push and a full push runs (MoveRules); a dodge adds a short dash (DashRules). Every frame the
    /// whole move since last frame is swept against the hall's colliders and the camera is shifted back by whatever was
    /// blocked, so neither walking nor dashing passes through walls, pillars or monsters.
    /// </summary>
    public class PlayerLocomotion : MonoBehaviour
    {
        public const float BodyRadius = 0.25f;

        private Camera _cam;
        private Func<Vector2> _stick;
        private DungeonHall _hall;
        private Vector3 _last;
        private bool _hasLast;
        private Vector3 _dashDir;
        private float _dashT = DashRules.Duration;

        public bool StickEnabled { get; set; }

        public static PlayerLocomotion Create(GameObject host, Camera cam, Func<Vector2> stick)
        {
            var l = host.AddComponent<PlayerLocomotion>();
            l._cam = cam;
            l._stick = stick;
            return l;
        }

        /// <summary>Collide with this hall or boss realm (null = no collision).</summary>
        public void SetHall(DungeonHall hall)
        {
            _hall = hall;
            _hasLast = false;
        }

        /// <summary>Puts the player's body at a floor point (keeps facing and height).</summary>
        public void Teleport(Vector3 floorPos)
        {
            var c = _cam.transform.position;
            _cam.transform.position += new Vector3(floorPos.x - c.x, 0f, floorPos.z - c.z);
            _hasLast = false;
            _dashT = DashRules.Duration;
        }

        /// <summary>Starts a dodge dash along a flat world direction.</summary>
        public void Dash(Vector3 worldDir)
        {
            worldDir.y = 0f;
            if (worldDir.sqrMagnitude < 1e-4f) return;
            _dashDir = worldDir.normalized;
            _dashT = 0f;
        }

        private void LateUpdate()
        {
            if (!_cam) return;
            var rig = _cam.transform;
            var c = rig.position;
            var body = new Vector3(c.x, 0f, c.z);
            float dt = Time.deltaTime;

            var move = Vector3.zero;
            var v = StickEnabled && _stick != null ? Vector2.ClampMagnitude(_stick(), 1f) : Vector2.zero;
            if (v.sqrMagnitude > 0f)
            {
                var f = Vector3.ProjectOnPlane(rig.forward, Vector3.up);
                if (f.sqrMagnitude < 0.001f) f = Vector3.ProjectOnPlane(rig.up, Vector3.up); // looking straight down
                f.Normalize();
                var r = new Vector3(f.z, 0f, -f.x);
                move = (r * v.x + f * v.y).normalized * (MoveRules.Speed(v.magnitude) * dt);
            }
            if (_dashT < DashRules.Duration && dt > 0f)
            {
                move += _dashDir * (DashRules.Covered(_dashT + dt) - DashRules.Covered(_dashT));
                _dashT += dt;
            }

            if (!_hall || !_hall.isActiveAndEnabled)
            {
                rig.position += move;
                _hasLast = false;
                return;
            }
            var from = _hasLast ? _last : body;
            var resolved = _hall.Slide(from, body + move, BodyRadius);
            resolved = _hall.Slide(resolved, Combatant.KeepOutside(resolved), BodyRadius); // never inside a monster's body
            rig.position += new Vector3(resolved.x - body.x, 0f, resolved.z - body.z);
            _last = resolved;
            _hasLast = true;
        }
    }
}
