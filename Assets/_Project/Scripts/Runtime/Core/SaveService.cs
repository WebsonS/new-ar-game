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

        public static SaveService CreateDefault() => new SaveService(Application.persistentDataPath);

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
