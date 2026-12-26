using System;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>
    /// Moves the player through the dungeon hall. The on-screen stick walks at 2.2 m/s in the direction the camera
    /// faces by shifting the rig (AR: the XR Origin, so the tracked camera travels with it; laptop: the camera itself).
    /// Real steps (or WASD on a laptop) still move the camera directly. Every frame the whole move since last frame,
    /// physical plus stick, is swept against the hall's colliders and the rig is shifted back by whatever was blocked,
    /// so neither walking nor the stick passes through walls or pillars.
    /// </summary>
    public class PlayerLocomotion : MonoBehaviour
    {
        public const float WalkSpeed = 2.2f;
        public const float BodyRadius = 0.25f;

        private Camera _cam;
        private Transform _rig;
        private Func<Vector2> _stick;
        private DungeonHall _hall;
        private Vector3 _last;
        private bool _hasLast;

        public bool StickEnabled { get; set; }

        public static PlayerLocomotion Create(GameObject host, Camera cam, Transform rig, Func<Vector2> stick)
        {
            var l = host.AddComponent<PlayerLocomotion>();
            l._cam = cam;
            l._rig = rig;
            l._stick = stick;
            return l;
        }

        /// <summary>Collide with this hall (null = no collision, e.g. in the boss arena).</summary>
        public void SetHall(DungeonHall hall)
        {
            _hall = hall;
            _hasLast = false;
        }

        /// <summary>Puts the player's body at a floor point (keeps facing and height).</summary>
        private bool _arenaActive;
        private Vector3 _arenaCenter;
        private float _arenaRadius;

        /// <summary>Inside the boss arena: stick and WASD movement can't carry the player past this radius (walls).</summary>
        public void SetArena(Vector3 center, float radius)
        {
            _arenaActive = true;
            _arenaCenter = center;
            _arenaRadius = radius;
        }

        public void ClearArena() => _arenaActive = false;

        public void Teleport(Vector3 floorPos)
        {
            var c = _cam.transform.position;
            _rig.position += new Vector3(floorPos.x - c.x, 0f, floorPos.z - c.z);
            _hasLast = false;
        }

        private void LateUpdate()
        {
            if (!_cam || !_rig) return;
            var c = _cam.transform.position;
            var body = new Vector3(c.x, 0f, c.z);

            var move = Vector3.zero;
            var v = StickEnabled && _stick != null ? _stick() : Vector2.zero;
            if (v.sqrMagnitude > 0f)
            {
                var f = Vector3.ProjectOnPlane(_cam.transform.forward, Vector3.up);
                if (f.sqrMagnitude < 0.001f) f = Vector3.ProjectOnPlane(_cam.transform.up, Vector3.up); // phone pointing at the floor
                f.Normalize();
                var r = new Vector3(f.z, 0f, -f.x);
                move = (r * v.x + f * v.y) * (WalkSpeed * Time.deltaTime);
            }

            if (!_hall || !_hall.isActiveAndEnabled)
            {
                _rig.position += move;
                _hasLast = false;
                if (_arenaActive) ClampToArena();
                return;
            }
            var resolved = _hall.Slide(_hasLast ? _last : body, body + move, BodyRadius);
            _rig.position += new Vector3(resolved.x - body.x, 0f, resolved.z - body.z);
            _last = resolved;
            _hasLast = true;
        }

        /// <summary>Pushes the rig back so the body stays inside the arena circle (also catches WASD on the laptop rig).</summary>
        private void ClampToArena()
        {
            var c = _cam.transform.position;
            var d = new Vector3(c.x - _arenaCenter.x, 0f, c.z - _arenaCenter.z);
            float excess = d.magnitude - _arenaRadius;
            if (excess > 0f) _rig.position -= d.normalized * excess;
        }
    }
}
