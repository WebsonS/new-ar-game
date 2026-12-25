using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MonarkX.UI
{
    /// <summary>
    /// "Waking up" blur using a runtime URP Volume with Gaussian Depth of Field.
    /// The AR camera background is drawn without depth, so it counts as "far" and is blurred.
    /// Falls back to a no-op when URP is not the active pipeline; IntroSequence also fades a
    /// dark haze overlay so the effect still reads without blur. Untested on device.
    /// </summary>
    public class IntroBlur : MonoBehaviour
    {
        private Volume _volume;
        private VolumeProfile _profile;
        private UniversalAdditionalCameraData _camData;
        private bool _prevPostFx;
        private CameraOverrideOption _prevDepth;

        public bool Supported { get; private set; }

        public static IntroBlur Create(Camera cam)
        {
            var go = new GameObject("IntroBlurVolume");
            var blur = go.AddComponent<IntroBlur>();
            blur.Setup(cam);
            return blur;
        }

        private void Setup(Camera cam)
        {
            Supported = GraphicsSettings.currentRenderPipeline is UniversalRenderPipelineAsset && cam != null;
            if (!Supported) return;

            _camData = cam.GetUniversalAdditionalCameraData();
            _prevPostFx = _camData.renderPostProcessing;
            _prevDepth = _camData.requiresDepthOption;
            _camData.renderPostProcessing = true;
            _camData.requiresDepthOption = CameraOverrideOption.On;

            _profile = ScriptableObject.CreateInstance<VolumeProfile>();
            var dof = _profile.Add<DepthOfField>(true);
            dof.mode.Override(DepthOfFieldMode.Gaussian);
            dof.gaussianStart.Override(0f);
            dof.gaussianEnd.Override(0.3f);
            dof.gaussianMaxRadius.Override(1.5f);
            dof.highQualitySampling.Override(false);

            _volume = gameObject.AddComponent<Volume>();
            _volume.isGlobal = true;
            _volume.priority = 100;
            _volume.sharedProfile = _profile;
            _volume.weight = 1f;
        }

        public void SetAmount(float amount01)
        {
            if (_volume) _volume.weight = Mathf.Clamp01(amount01);
        }

        /// <summary>Removes the volume and restores camera settings (post-processing stays on if bloom wants it).</summary>
        public void Release(bool keepPostProcessing)
        {
            if (_camData)
            {
                _camData.renderPostProcessing = keepPostProcessing || _prevPostFx;
                _camData.requiresDepthOption = _prevDepth;
            }
            if (_profile) Destroy(_profile);
            Destroy(gameObject);
        }
    }
}
