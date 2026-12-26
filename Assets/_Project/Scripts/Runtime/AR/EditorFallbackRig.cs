using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;

namespace MonarkX.AR
{
    /// <summary>
    /// No-AR mode for the Editor (or unsupported devices in development builds):
    /// grey ground at y = 0, camera at standing eye height. WASD = walk / step (like real steps on a phone: through the
    /// hall, into Gates, out of hit zones), RMB-drag or LMB-drag = look (a left click that doesn't move is a punch,
    /// holding it still is a block). The on-screen stick also works (PlayerLocomotion moves this camera).
    /// </summary>
    public class EditorFallbackRig : MonoBehaviour
    {
        public float eyeHeight = 1.5f;
        public float moveSpeed = 2.2f;
        public float lookSensitivity = 0.15f;

        /// <summary>The grey stand-in floor; hidden once the player wakes in the dungeon hall.</summary>
        public GameObject Ground { get; private set; }

        private float _yaw;
        private float _pitch = 10f;
        private Vector2 _leftStart;
        private bool _leftLook, _leftOverUi;

        public static EditorFallbackRig Create(Camera cam, Material groundMaterial)
        {
            var ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
            ground.name = "FallbackGround";
            ground.transform.localScale = new Vector3(2f, 1f, 2f);
            var col = ground.GetComponent<Collider>();
            if (col) Destroy(col);
            if (groundMaterial) ground.GetComponent<Renderer>().sharedMaterial = groundMaterial;

            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.07f, 0.08f, 0.1f);
            cam.fieldOfView = 72f; // portrait preview: at 60° a boss up close showed only its horns
            var rig = cam.gameObject.AddComponent<EditorFallbackRig>();
            rig.Ground = ground;
            cam.transform.position = new Vector3(0f, rig.eyeHeight, 0f);
            cam.transform.rotation = Quaternion.Euler(rig._pitch, 0f, 0f);
            return rig;
        }

        private void Update()
        {
            var kb = Keyboard.current;
            var mouse = Mouse.current;
            float dt = Time.unscaledDeltaTime;

            if (mouse != null)
            {
                if (mouse.leftButton.wasPressedThisFrame)
                {
                    _leftStart = mouse.position.ReadValue();
                    _leftLook = false;
                    _leftOverUi = EventSystem.current && EventSystem.current.IsPointerOverGameObject(); // the stick or a button
                }
                if (mouse.leftButton.isPressed && !_leftOverUi && (mouse.position.ReadValue() - _leftStart).magnitude > 8f)
                    _leftLook = true; // same 8 px as GestureInput's mouse tap limit
                if (mouse.rightButton.isPressed || (mouse.leftButton.isPressed && _leftLook))
                {
                    var d = mouse.delta.ReadValue();
                    _yaw += d.x * lookSensitivity;
                    _pitch = Mathf.Clamp(_pitch - d.y * lookSensitivity, -60f, 70f);
                }
            }
            transform.rotation = Quaternion.Euler(_pitch, _yaw, 0f);

            if (kb == null) return;
            var move = Vector3.zero;
            if (kb.wKey.isPressed) move += Vector3.forward;
            if (kb.sKey.isPressed) move += Vector3.back;
            if (kb.aKey.isPressed) move += Vector3.left;
            if (kb.dKey.isPressed) move += Vector3.right;
            if (move.sqrMagnitude > 0f)
            {
                var flat = Quaternion.Euler(0f, _yaw, 0f) * move.normalized;
                var p = transform.position + flat * moveSpeed * dt;
                p.y = eyeHeight;
                transform.position = p;
            }
        }
    }
}
