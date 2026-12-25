using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MonarkX.AR
{
    /// <summary>
    /// Finds the floor (lowest sufficiently large horizontal plane) and computes the portal pose.
    /// In fallback mode (Editor without AR) the floor is a fixed Y.
    /// </summary>
    public class ARPlacement
    {
        private static readonly List<ARRaycastHit> Hits = new List<ARRaycastHit>();

        private readonly ARRaycastManager _raycastManager;
        private readonly ARPlaneManager _planeManager;
        private readonly Camera _camera;
        private readonly bool _fallback;
        private readonly float _fallbackFloorY;

        public float MinFloorArea = 0.5f;

        public ARPlacement(ARRaycastManager raycastManager, ARPlaneManager planeManager, Camera camera,
            bool fallback, float fallbackFloorY = 0f)
        {
            _raycastManager = raycastManager;
            _planeManager = planeManager;
            _camera = camera;
            _fallback = fallback || raycastManager == null || planeManager == null;
            _fallbackFloorY = fallbackFloorY;
        }

        public bool IsFallback => _fallback;

        /// <summary>Lowest HorizontalUp plane with area ≥ MinFloorArea.</summary>
        public bool TryGetFloorHeight(out float floorY)
        {
            if (_fallback)
            {
                floorY = _fallbackFloorY;
                return true;
            }

            floorY = 0f;
            bool found = false;
            foreach (var plane in _planeManager.trackables)
            {
                if (plane.alignment != PlaneAlignment.HorizontalUp) continue;
                if (plane.size.x * plane.size.y < MinFloorArea) continue;
                float y = plane.transform.position.y;
                // Ignore planes above the camera-ish (shelves) – floor must be below the device.
                if (_camera && y > _camera.transform.position.y - 0.3f) continue;
                if (!found || y < floorY)
                {
                    floorY = y;
                    found = true;
                }
            }
            return found;
        }

        /// <summary>Screen-centre raycast against detected planes (for a reticle / tap placement).</summary>
        public bool TryRaycastCenter(out Pose pose)
        {
            pose = default;
            if (_fallback || _raycastManager == null) return false;
            var screenPoint = new Vector2(Screen.width * 0.5f, Screen.height * 0.5f);
            if (_raycastManager.Raycast(screenPoint, Hits, TrackableType.PlaneWithinPolygon))
            {
                pose = Hits[0].pose;
                return true;
            }
            return false;
        }

        /// <summary>Portal stands on the floor <paramref name="distance"/> m in front of the camera, facing it.</summary>
        public Pose ComputePortalPose(float floorY, float distance = 2f)
        {
            var camT = _camera.transform;
            var forward = Vector3.ProjectOnPlane(camT.forward, Vector3.up);
            if (forward.sqrMagnitude < 0.001f) forward = Vector3.ProjectOnPlane(camT.up, Vector3.up);
            forward.Normalize();
            var pos = camT.position + forward * distance;
            pos.y = floorY;
            var rot = Quaternion.LookRotation(-forward, Vector3.up); // portal faces the player
            return new Pose(pos, rot);
        }

        public void SetPlanesVisible(bool visible)
        {
            if (_fallback) return;
            foreach (var plane in _planeManager.trackables) plane.gameObject.SetActive(visible);
        }

        public void SetPlaneDetection(bool enabled)
        {
            if (_fallback) return;
            _planeManager.enabled = enabled;
        }
    }
}
