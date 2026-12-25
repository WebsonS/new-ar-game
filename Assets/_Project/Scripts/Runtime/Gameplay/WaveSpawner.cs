using System.Collections;
using System.Collections.Generic;
using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Gameplay
{
    /// <summary>Spawns a Gate's spawnSequence from the portal, at most maxSimultaneous alive at once.</summary>
    public class WaveSpawner : MonoBehaviour
    {
        private readonly List<MonsterController> _spawned = new List<MonsterController>();
        private Coroutine _routine;
        private int _total;
        private int _killed;

        public bool Finished { get; private set; }
        public int Total => _total;
        public int Killed => _killed;

        public void Begin(GateRankDefinition gate, Portal portal, MaterialLibrary mats, PlayerCombat player, Camera cam, float floorY)
        {
            Stop();
            Finished = false;
            _killed = 0;
            _total = gate.spawnSequence != null ? gate.spawnSequence.Length : 0;
            _routine = StartCoroutine(Run(gate, portal, mats, player, cam, floorY));
        }

        private IEnumerator Run(GateRankDefinition gate, Portal portal, MaterialLibrary mats, PlayerCombat player, Camera cam, float floorY)
        {
            yield return new WaitForSeconds(1f);
            for (int i = 0; i < _total; i++)
            {
                var def = gate.spawnSequence[i];
                if (def == null) { _killed++; continue; }
                while (AliveCount() >= Mathf.Max(1, gate.maxSimultaneous) || player.IsDead) yield return null;
                if (i > 0) yield return new WaitForSeconds(gate.spawnInterval);

                var pos = portal.SpawnPoint;
                pos.y = floorY;
                var m = MonsterFactory.Spawn(def, gate, mats, pos, portal.transform.rotation, player, cam, floorY);
                m.Died += OnDied;
                _spawned.Add(m);
            }
            while (_killed < _total) yield return null;
            Finished = true;
            _routine = null;
        }

        private void OnDied(MonsterController m)
        {
            _killed++;
            _spawned.Remove(m);
        }

        private int AliveCount()
        {
            int n = 0;
            foreach (var m in _spawned)
                if (m != null && m.IsAlive) n++;
            return n;
        }

        public void Stop()
        {
            if (_routine != null) StopCoroutine(_routine);
            _routine = null;
            foreach (var m in _spawned)
                if (m != null) m.Despawn();
            _spawned.Clear();
        }
    }
}
