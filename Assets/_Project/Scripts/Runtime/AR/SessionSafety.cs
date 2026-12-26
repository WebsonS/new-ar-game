using MonarkX.Core;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MonarkX.AR
{
    /// <summary>
    /// Comfort and safety: break reminders and pause on tracking loss.
    /// (Staying inside the cleared area is enforced in the arena by Gameplay.ArenaBoundary.)
    /// </summary>
    public class SessionSafety : MonoBehaviour
    {
        public float reminderMinutes = 10f;

        private Camera _camera;
        private bool _running;
        private bool _arMode;
        private float _elapsed;
        private float _nextReminder;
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
