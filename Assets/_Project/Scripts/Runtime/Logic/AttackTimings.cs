using System.Collections.Generic;

namespace MonarkX.Logic
{
    /// <summary>
    /// Merges an art team README_timings.json into an attack table, so a re-exported model keeps its hits in sync:
    /// {"clips":{"Clip":{"length":s,"hits":[[a,b]],"zone":"arc|box|line|radial","range":m,"blockOnly":bool}}}.
    /// Hits may also be {"start":a,"end":b} objects (the Shardmaw file). Rows whose clip is listed take its length,
    /// windows, zone and blockOnly; listed clips with hits that the table lacks become new attacks.
    /// </summary>
    public static class AttackTimings
    {
        public static BossAttack[] Apply(BossAttack[] attacks, string json)
        {
            var list = new List<BossAttack>();
            if (attacks != null)
                foreach (var a in attacks)
                    if (a != null) list.Add(Clone(a));
            var clips = MiniJson.Obj(MiniJson.Parse(json), "clips");
            if (clips == null) return list.ToArray();

            foreach (var kv in clips)
            {
                if (!(kv.Value is Dictionary<string, object> c)) continue;
                var windows = ReadWindows(MiniJson.Arr(c, "hits"));
                var row = list.Find(a => a.clip == kv.Key);
                bool isNew = row == null;
                if (isNew)
                {
                    if (windows.Count == 0) continue; // Idle, Death… are not attacks
                    row = new BossAttack { clip = kv.Key, minRange = 0f, weight = 1f };
                    list.Add(row);
                }
                row.duration = (float)MiniJson.Num(c, "length", row.duration);
                if (windows.Count == 0) continue;

                var old = row.hits ?? new HitWindow[0];
                var oldZone = old.Length > 0 && old[0] != null ? old[0].zone : HitZone.Arc(1.5f, -60f, 60f);
                float range = (float)MiniJson.Num(c, "range", oldZone.range > 0f ? oldZone.range : 1.5f);
                string zoneName = MiniJson.Str(c, "zone");
                var hits = new HitWindow[windows.Count];
                for (int i = 0; i < hits.Length; i++)
                {
                    var prev = i < old.Length ? old[i] : null;
                    var baseZone = prev != null ? prev.zone : oldZone;
                    var zone = zoneName != null || c.ContainsKey("range") || prev == null
                        ? Zone(zoneName ?? baseZone.shape.ToString(), range, baseZone)
                        : baseZone;
                    bool blockOnly = MiniJson.Bool(c, "blockOnly", prev != null && prev.fullyBlockable);
                    hits[i] = new HitWindow(windows[i].Key, windows[i].Value, prev != null ? prev.damageMultiplier : 1f, zone, blockOnly);
                }
                row.hits = hits;
                if (isNew) row.maxRange = range * 0.9f;
            }
            return list.ToArray();
        }

        /// <summary>Zone by name. Keeps the old arc angles / box width where the shape matches.</summary>
        public static HitZone Zone(string name, float range, HitZone old)
        {
            switch (name?.ToLowerInvariant())
            {
                case "box": return HitZone.Box(range, old.shape == HitShape.Box && old.width > 0f ? old.width : 1.0f);
                case "line": return HitZone.Line(range, old.shape == HitShape.Line && old.width > 0f ? old.width : 0.8f);
                case "radial": return HitZone.Radial(range);
                default:
                    return old.shape == HitShape.Arc && old.arcTo > old.arcFrom
                        ? HitZone.Arc(range, old.arcFrom, old.arcTo)
                        : HitZone.Arc(range, -60f, 60f);
            }
        }

        private static List<KeyValuePair<float, float>> ReadWindows(List<object> hits)
        {
            var w = new List<KeyValuePair<float, float>>();
            if (hits == null) return w;
            foreach (var h in hits)
            {
                if (h is List<object> pair && pair.Count >= 2 && pair[0] is double a && pair[1] is double b)
                    w.Add(new KeyValuePair<float, float>((float)a, (float)b));
                else if (h is Dictionary<string, object> d && d.ContainsKey("start") && d.ContainsKey("end"))
                    w.Add(new KeyValuePair<float, float>((float)MiniJson.Num(d, "start", 0), (float)MiniJson.Num(d, "end", 0)));
            }
            return w;
        }

        public static BossAttack Clone(BossAttack a)
        {
            var c = a.ShallowCopy();
            var hits = a.hits ?? new HitWindow[0];
            c.hits = new HitWindow[hits.Length];
            for (int i = 0; i < hits.Length; i++)
                if (hits[i] != null)
                    c.hits[i] = new HitWindow(hits[i].start, hits[i].end, hits[i].damageMultiplier, hits[i].zone, hits[i].fullyBlockable);
            return c;
        }
    }
}
