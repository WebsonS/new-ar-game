using System;
using System.Collections.Generic;

namespace MonarkX.Logic
{
    /// <summary>Simple id → count inventory.</summary>
    public class Inventory
    {
        private readonly Dictionary<string, int> _counts = new Dictionary<string, int>();

        public event Action<string, int> Changed;

        public int Count(string itemId) => _counts.TryGetValue(itemId, out var c) ? c : 0;

        public IEnumerable<KeyValuePair<string, int>> All => _counts;

        public void Add(string itemId, int amount = 1)
        {
            if (string.IsNullOrEmpty(itemId) || amount <= 0) return;
            _counts[itemId] = Count(itemId) + amount;
            Changed?.Invoke(itemId, _counts[itemId]);
        }

        public bool TryRemove(string itemId, int amount = 1)
        {
            if (amount <= 0 || Count(itemId) < amount) return false;
            int left = Count(itemId) - amount;
            if (left == 0) _counts.Remove(itemId); else _counts[itemId] = left;
            Changed?.Invoke(itemId, left);
            return true;
        }

        public void Clear() => _counts.Clear();
    }
}
