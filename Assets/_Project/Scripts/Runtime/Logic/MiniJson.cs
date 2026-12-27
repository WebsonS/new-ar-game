using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace MonarkX.Logic
{
    /// <summary>
    /// Tiny JSON reader for the art team's sidecar files (README_timings.json, DungeonHall_layout.json), which use
    /// dictionaries JsonUtility cannot read. Objects → Dictionary&lt;string, object&gt;, arrays → List&lt;object&gt;,
    /// numbers → double, plus string / bool / null. Returns null on malformed input.
    /// </summary>
    public static class MiniJson
    {
        public static object Parse(string json)
        {
            if (string.IsNullOrEmpty(json)) return null;
            int i = 0;
            try
            {
                var v = Value(json, ref i);
                Skip(json, ref i);
                return i == json.Length ? v : null;
            }
            catch (FormatException) { return null; }
            catch (IndexOutOfRangeException) { return null; }
            catch (ArgumentOutOfRangeException) { return null; }
        }

        // ---------- typed helpers ----------

        public static Dictionary<string, object> Obj(object o, string key) =>
            o is Dictionary<string, object> d && d.TryGetValue(key, out var v) ? v as Dictionary<string, object> : null;

        public static List<object> Arr(object o, string key) =>
            o is Dictionary<string, object> d && d.TryGetValue(key, out var v) ? v as List<object> : null;

        public static double Num(object o, string key, double fallback) =>
            o is Dictionary<string, object> d && d.TryGetValue(key, out var v) && v is double n ? n : fallback;

        public static string Str(object o, string key) =>
            o is Dictionary<string, object> d && d.TryGetValue(key, out var v) ? v as string : null;

        public static bool Bool(object o, string key, bool fallback) =>
            o is Dictionary<string, object> d && d.TryGetValue(key, out var v) && v is bool b ? b : fallback;

        /// <summary>[x, y, z] or {"x":…, "y":…, "z":…} → true and the three numbers.</summary>
        public static bool Vec3(object o, out double x, out double y, out double z)
        {
            x = y = z = 0;
            if (o is List<object> l && l.Count >= 3 && l[0] is double a && l[1] is double b && l[2] is double c)
            {
                x = a; y = b; z = c;
                return true;
            }
            if (o is Dictionary<string, object> d && d.ContainsKey("x") && d.ContainsKey("z"))
            {
                x = Num(d, "x", 0); y = Num(d, "y", 0); z = Num(d, "z", 0);
                return true;
            }
            return false;
        }

        // ---------- parser ----------

        private static object Value(string s, ref int i)
        {
            Skip(s, ref i);
            char c = s[i];
            switch (c)
            {
                case '{':
                {
                    var d = new Dictionary<string, object>();
                    i++;
                    Skip(s, ref i);
                    if (s[i] == '}') { i++; return d; }
                    while (true)
                    {
                        Skip(s, ref i);
                        string key = ReadString(s, ref i);
                        Skip(s, ref i);
                        Expect(s, ref i, ':');
                        d[key] = Value(s, ref i);
                        Skip(s, ref i);
                        if (s[i] == ',') { i++; continue; }
                        Expect(s, ref i, '}');
                        return d;
                    }
                }
                case '[':
                {
                    var l = new List<object>();
                    i++;
                    Skip(s, ref i);
                    if (s[i] == ']') { i++; return l; }
                    while (true)
                    {
                        l.Add(Value(s, ref i));
                        Skip(s, ref i);
                        if (s[i] == ',') { i++; continue; }
                        Expect(s, ref i, ']');
                        return l;
                    }
                }
                case '"':
                    return ReadString(s, ref i);
                case 't':
                    Word(s, ref i, "true");
                    return true;
                case 'f':
                    Word(s, ref i, "false");
                    return false;
                case 'n':
                    Word(s, ref i, "null");
                    return null;
                default:
                {
                    int start = i;
                    while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
                    if (i == start) throw new FormatException();
                    return double.Parse(s.Substring(start, i - start), NumberStyles.Float, CultureInfo.InvariantCulture);
                }
            }
        }

        private static string ReadString(string s, ref int i)
        {
            Expect(s, ref i, '"');
            var sb = new StringBuilder();
            while (s[i] != '"')
            {
                char c = s[i++];
                if (c != '\\')
                {
                    sb.Append(c);
                    continue;
                }
                char e = s[i++];
                switch (e)
                {
                    case 'n': sb.Append('\n'); break;
                    case 't': sb.Append('\t'); break;
                    case 'r': sb.Append('\r'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'u':
                        sb.Append((char)Convert.ToInt32(s.Substring(i, 4), 16));
                        i += 4;
                        break;
                    default: sb.Append(e); break; // \" \\ \/
                }
            }
            i++;
            return sb.ToString();
        }

        private static void Word(string s, ref int i, string w)
        {
            if (string.CompareOrdinal(s, i, w, 0, w.Length) != 0) throw new FormatException();
            i += w.Length;
        }

        private static void Expect(string s, ref int i, char c)
        {
            if (s[i] != c) throw new FormatException();
            i++;
        }

        private static void Skip(string s, ref int i)
        {
            while (i < s.Length && char.IsWhiteSpace(s[i])) i++;
        }
    }
}
