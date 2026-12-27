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

        // Each Unity project copy has its own productName (MonarkX / MonarkX-Test), so its own persistentDataPath folder.
        public static SaveService CreateDefault() => new SaveService(Application.persistentDataPath);

        /// <summary>True when a save file exists but could not be read: the game must not overwrite it with a fresh one.</summary>
        public bool LastLoadFailed { get; private set; }

        private string BackupDir => Path.Combine(Path.GetDirectoryName(_path), "save_backups");

        /// <summary>Copies (or moves) the save into save_backups/&lt;time&gt;-&lt;why&gt;.json. Nothing is ever really deleted.</summary>
        private void Backup(string source, string why, bool move)
        {
            try
            {
                if (!File.Exists(source)) return;
                Directory.CreateDirectory(BackupDir);
                var dest = Path.Combine(BackupDir, $"{DateTime.Now:yyyyMMdd-HHmmss}-{why}{Path.GetExtension(source)}");
                if (File.Exists(dest)) dest = Path.Combine(BackupDir, $"{DateTime.Now:yyyyMMdd-HHmmss-fff}-{why}{Path.GetExtension(source)}");
                if (move) File.Move(source, dest); else File.Copy(source, dest);
            }
            catch (Exception e) { Debug.LogWarning($"[SaveService] Backup failed: {e.Message}"); }
        }

        public string FilePath => _path;
        public bool Exists => File.Exists(_path);

        public void Save(SaveData data)
        {
            if (data == null) return;
            data.version = CurrentVersion;
            data.savedAtUnix = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            string json = JsonUtility.ToJson(data, true);
            // a save that would drop the level keeps the old one aside first (this is how a lost Level 4 could come back)
            var current = TryRead(_path);
            if (current != null && data.level < current.level) Backup(_path, $"level{current.level}-before-drop", false);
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
            LastLoadFailed = false;
            for (int attempt = 0; attempt < 3; attempt++) // a file briefly locked by a backup or sync tool is not corrupt
            {
                var data = TryRead(_path);
                if (data != null) return data;
                if (!File.Exists(_path)) break;
                System.Threading.Thread.Sleep(100);
            }
            if (File.Exists(_path)) Backup(_path, "unreadable", false); // keep it; never rename it away
            var bak = TryRead(_path + ".bak");
            LastLoadFailed = bak == null && File.Exists(_path);
            return bak;
        }

        /// <summary>"Delete" moves every save file into save_backups, so a wrong click or a test setting can be undone.</summary>
        public void Delete()
        {
            foreach (var p in new[] { _path, _path + ".bak", _path + ".tmp", _path + ".corrupt" })
                Backup(p, "deleted-" + Path.GetFileName(p).Replace(DefaultFileName, "save"), true);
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
