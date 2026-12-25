using MonarkX.Logic;
using UnityEngine;

namespace MonarkX.Data
{
    [CreateAssetMenu(menuName = "MonarkX/XP Curve", fileName = "XpCurve")]
    public class XpCurve : ScriptableObject
    {
        public float a = XpMath.DefaultA;
        public float exponent = XpMath.DefaultExponent;
        public float perLevel = XpMath.DefaultPerLevel;
        public int maxLevel = 100;

        public int XpToNext(int level) => XpMath.XpToNext(level, a, exponent, perLevel);
    }
}
