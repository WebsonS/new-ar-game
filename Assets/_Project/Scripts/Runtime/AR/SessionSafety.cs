using MonarkX.Core;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MonarkX.AR
{
    /// <summary>
    /// Comfort and safety: break reminders, play-area boundary warning, and pause on tracking loss.
    /// </summary>
    public class SessionSafety : MonoBehaviour
    {
        public float reminderMinutes = 10f;
        public float playAreaRadius = 1.5f;
        public float boundaryWarningCooldown = 6f;

        private Camera _camera;
        private bool _running;
        private bool _arMode;
        private float _elapsed;
        private float _nextReminder;
        private Vector3 _center;
        private bool _hasCenter;
        private float _nextBoundaryWarning;
        private bool _trackingPaused;

        public float ElapsedSeconds => _elapsed;
        public bool TrackingPaused => _trackingPaused;

        public void Init(Camera cam, bool arMode)
        {
            _camera = cam;
            _arMode = arMode;
        }

        public void StartSession()
        {
            _running = true;
            _elapsed = 0f;
            _nextReminder = reminderMinutes * 60f;
        }

        public void SetPlayAreaCenter(Vector3 worldPos)
        {
            _center = worldPos;
            _hasCenter = true;
        }

        private void OnEnable() => ARSession.stateChanged += OnSessionStateChanged;
        private void OnDisable() => ARSession.stateChanged -= OnSessionStateChanged;

        private void Update()
        {
            if (!_running) return;
            _elapsed += Time.unscaledDeltaTime;

            if (_elapsed >= _nextReminder)
            {
                _nextReminder += reminderMinutes * 60f;
                EventBus.Publish(new SystemMessageEvent(
                    $"You have been inside the Gate for {Mathf.RoundToInt(_elapsed / 60f)} minutes. Rest your eyes and arms. Take a break when this fight ends.", 6f));
            }

            if (_hasCenter && _camera && Time.unscaledTime >= _nextBoundaryWarning)
            {
                var d = _camera.transform.position - _center;
                d.y = 0f;
                if (d.magnitude > playAreaRadius)
                {
                    _nextBoundaryWarning = Time.unscaledTime + boundaryWarningCooldown;
                    EventBus.Publish(new CenterFlashEvent("STAY IN YOUR CLEAR AREA", new Color(1f, 0.75f, 0.2f)));
                    EventBus.Publish(new SystemMessageEvent("Warning: you are leaving your cleared area. Step back toward the centre.", 3f));
                }
            }
        }

        private void OnSessionStateChanged(ARSessionStateChangedEventArgs args)
        {
            if (!_arMode || !_running) return;
            bool tracking = args.state == ARSessionState.SessionTracking;
            if (!tracking && !_trackingPaused && args.state == ARSessionState.SessionInitializing)
            {
                _trackingPaused = true;
                PauseService.Pause("tracking");
                EventBus.Publish(new SystemMessageEvent(
                    $"Tracking lost ({ARSession.notTrackingReason}). Hold still and point your phone at the floor. The Gate is paused.", 3f));
            }
            else if (tracking && _trackingPaused)
            {
                _trackingPaused = false;
                PauseService.Resume("tracking");
                EventBus.Publish(new SystemMessageEvent("Tracking restored. Resume.", 1.5f));
            }
        }
    }
}
