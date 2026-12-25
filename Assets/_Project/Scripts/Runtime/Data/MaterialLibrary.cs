using UnityEngine;
using UnityEngine.Rendering;

namespace MonarkX.Data
{
    /// <summary>
    /// Materials referenced from an asset so their shaders are included in player builds.
    /// The editor builder generates them; at runtime missing entries are created with Shader.Find fallbacks.
    /// </summary>
    [CreateAssetMenu(menuName = "MonarkX/Material Library", fileName = "MaterialLibrary")]
    public class MaterialLibrary : ScriptableObject
    {
        public Material monsterBody;
        public Material monsterGlow;
        public Material portalRim;
        public Material portalCore;
        public Material fist;
        public Material unlitBar;
        public Material ground;
        public Material planeFill;
        public Material portalParticle;

        public void FillMissing()
        {
            if (!monsterBody) monsterBody = CreateLit("MX_MonsterBody", new Color(0.03f, 0.03f, 0.05f), 0.1f, 0.85f, Color.black);
            if (!monsterGlow) monsterGlow = CreateLit("MX_MonsterGlow", new Color(0.3f, 0.8f, 1f), 0f, 0.6f, new Color(0.5f, 0.89f, 1f) * 3f);
            if (!portalRim) portalRim = CreateLit("MX_PortalRim", new Color(0.4f, 0.9f, 1f), 0f, 0.5f, new Color(0.5f, 0.89f, 1f) * 4f);
            if (!portalCore) portalCore = CreateLit("MX_PortalCore", new Color(0.01f, 0.01f, 0.03f), 0f, 0.95f, new Color(0.1f, 0.25f, 0.35f));
            if (!fist) fist = CreateLit("MX_Fist", new Color(0.08f, 0.07f, 0.07f), 0f, 0.35f, Color.black);
            if (!unlitBar) unlitBar = CreateUnlit("MX_UnlitBar", Color.white);
            if (!ground) ground = CreateLit("MX_Ground", new Color(0.18f, 0.18f, 0.2f), 0f, 0.2f, Color.black);
            if (!planeFill) planeFill = CreateTransparent("MX_PlaneFill", new Color(0.5f, 0.89f, 1f, 0.15f));
            if (!portalParticle) portalParticle = CreateParticle("MX_PortalParticle");
        }

        private static bool UrpActive => GraphicsSettings.currentRenderPipeline != null;

        public static Shader FindLitShader() =>
            (UrpActive ? Shader.Find("Universal Render Pipeline/Lit") : null) ?? Shader.Find("Standard") ??
            Shader.Find("Sprites/Default");

        public static Shader FindUnlitShader() =>
            (UrpActive ? Shader.Find("Universal Render Pipeline/Unlit") : null) ?? Shader.Find("Unlit/Color") ??
            Shader.Find("Sprites/Default");

        public static Material CreateLit(string name, Color baseColor, float metallic, float smoothness, Color emission)
        {
            var m = new Material(FindLitShader()) { name = name };
            SetColor(m, baseColor);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", metallic);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smoothness);
            if (m.HasProperty("_Glossiness")) m.SetFloat("_Glossiness", smoothness);
            SetEmission(m, emission);
            return m;
        }

        public static Material CreateUnlit(string name, Color color)
        {
            var m = new Material(FindUnlitShader()) { name = name };
            SetColor(m, color);
            return m;
        }

        public static Material CreateTransparent(string name, Color color)
        {
            var m = new Material(FindUnlitShader()) { name = name };
            SetColor(m, color);
            if (m.HasProperty("_Surface"))
            {
                m.SetFloat("_Surface", 1f);
                m.SetFloat("_Blend", 0f);
                m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
                if (m.HasProperty("_SrcBlendAlpha")) m.SetFloat("_SrcBlendAlpha", (float)BlendMode.One);
                if (m.HasProperty("_DstBlendAlpha")) m.SetFloat("_DstBlendAlpha", (float)BlendMode.OneMinusSrcAlpha);
                m.SetFloat("_ZWrite", 0f);
                m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                m.SetOverrideTag("RenderType", "Transparent");
            }
            m.renderQueue = (int)RenderQueue.Transparent;
            return m;
        }

        /// <summary>Additive particle material (URP Particles/Unlit, else Sprites/Default which every build includes).</summary>
        public static Material CreateParticle(string name)
        {
            var shader = (UrpActive ? Shader.Find("Universal Render Pipeline/Particles/Unlit") : null) ??
                         Shader.Find("Sprites/Default");
            var m = new Material(shader) { name = name };
            SetColor(m, Color.white);
            if (m.HasProperty("_Surface"))
            {
                m.SetFloat("_Surface", 1f);
                m.SetFloat("_Blend", 2f); // additive
                m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
                m.SetFloat("_DstBlend", (float)BlendMode.One);
                m.SetFloat("_ZWrite", 0f);
                m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                m.SetOverrideTag("RenderType", "Transparent");
            }
            m.renderQueue = (int)RenderQueue.Transparent;
            return m;
        }

        public static void SetColor(Material m, Color c)
        {
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Color")) m.SetColor("_Color", c);
        }

        public static void SetEmission(Material m, Color emission)
        {
            if (!m.HasProperty("_EmissionColor")) return;
            if (emission.maxColorComponent <= 0.0001f)
            {
                m.DisableKeyword("_EMISSION");
                m.SetColor("_EmissionColor", Color.black);
                return;
            }
            m.EnableKeyword("_EMISSION");
            m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            m.SetColor("_EmissionColor", emission);
        }
    }
}
