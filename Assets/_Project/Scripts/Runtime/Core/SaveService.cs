using System;
using System.IO;
using UnityEngine;

namespace MonarkX.Core
{
    /// <summary>JSON save with version + migration, atomic write and .bak fallback.</summary>
    public class SaveService
    {
        public const int CurrentVersion = 1;
        public const string DefaultFileName = "monarkx_save.json";

        private readonly string _path;

        public SaveService(string directory, string fileName = DefaultFileName)
        {
            Directory.CreateDirectory(directory);
            _path = Path.Combine(directory, fileName);
        }

        /// <summary>
        /// The save for this build. In the Editor every Unity project copy shares Application.persistentDataPath, so the
        /// automatic test copy (Reset Save On Start) used to wipe the player's save: there the file name carries a hash of
        /// the project folder, so each copy keeps its own.
        /// </summary>
        public static SaveService CreateDefault()
        {
            if (!Application.isEditor) return new SaveService(Application.persistentDataPath);
            uint h = 2166136261;
            foreach (char c in Application.dataPath) h = (h ^ c) * 16777619; // FNV-1a: stable across runs (string.GetHashCode isn't)
            var service = new SaveService(Application.persistentDataPath, $"monarkx_save_{h:x8}.json");
            var legacy = Path.Combine(Application.persistentDataPath, DefaultFileName);
            try { if (!service.Exists && File.Exists(legacy)) File.Copy(legacy, service.FilePath); } // keep the shared save once
            catch (Exception e) { Debug.LogWarning($"[SaveService] {e.Message}"); }
            return service;
        }

        public string FilePath => _path;
        public bool Exists => File.Exists(_path);

        public void Save(SaveData data)
        {
            if (data == null) return;
            data.version = CurrentVersion;
            data.savedAtUnix = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            string json = JsonUtility.ToJson(data, true);
            string tmp = _path + ".tmp";
            string bak = _path + ".bak";
            try
            {
                File.WriteAllText(tmp, json);
                if (File.Exists(_path))
                {
                    if (File.Exists(bak)) File.Delete(bak);
                    File.Move(_path, bak);
                }
                File.Move(tmp, _path);
            }
            catch (Exception e)
            {
                Debug.LogError($"[SaveService] Save failed: {e.Message}");
            }
        }

        /// <summary>Returns null when there is no usable save.</summary>
        public SaveData Load()
        {
            var data = TryRead(_path);
            if (data != null) return data;
            if (File.Exists(_path))
            {
                try
                {
                    string corrupt = _path + ".corrupt";
                    if (File.Exists(corrupt)) File.Delete(corrupt);
                    File.Move(_path, corrupt);
                }
                catch (Exception e) { Debug.LogWarning($"[SaveService] {e.Message}"); }
            }
            return TryRead(_path + ".bak");
        }

        public void Delete()
        {
            foreach (var p in new[] { _path, _path + ".bak", _path + ".tmp", _path + ".corrupt" })
                if (File.Exists(p)) File.Delete(p);
        }

        private static SaveData TryRead(string path)
        {
            if (!File.Exists(path)) return null;
            try
            {
                var data = JsonUtility.FromJson<SaveData>(File.ReadAllText(path));
                return data == null ? null : Migrate(data);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[SaveService] Could not read {path}: {e.Message}");
                return null;
            }
        }

        public static SaveData Migrate(SaveData data)
        {
            if (data.version > CurrentVersion)
            {
                Debug.LogWarning($"[SaveService] Save version {data.version} is newer than supported {CurrentVersion}.");
                return null;
            }
            // Example for the future:
            // if (data.version == 1) { /* add new fields with defaults */ data.version = 2; }
            if (data.version < 1) data.version = 1;
            if (data.inventory == null) data.inventory = new System.Collections.Generic.List<ItemStackData>();
            if (data.level < 1) data.level = 1;
            return data;
        }
    }
}
