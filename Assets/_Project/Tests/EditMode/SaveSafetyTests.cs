using System.IO;
using MonarkX.Core;
using NUnit.Framework;

namespace MonarkX.Tests
{
    public class SaveSafetyTests
    {
        [Test]
        public void LevelDropAndDelete_KeepBackups()
        {
            var dir = Path.Combine(Path.GetTempPath(), "mx_save_safety_" + System.Guid.NewGuid().ToString("N"));
            try
            {
                var save = new SaveService(dir);
                save.Save(new SaveData { level = 4 });
                save.Save(new SaveData { level = 1 }); // a drop: the Level 4 file is copied aside first
                var backups = Path.Combine(dir, "save_backups");
                Assert.IsTrue(Directory.GetFiles(backups, "*level4*").Length == 1);
                save.Delete();
                Assert.IsFalse(save.Exists);
                Assert.IsTrue(Directory.GetFiles(backups, "*deleted*").Length >= 1); // moved, not destroyed
                Assert.IsNull(save.Load());
                Assert.IsFalse(save.LastLoadFailed); // no file is not a failure
            }
            finally { if (Directory.Exists(dir)) Directory.Delete(dir, true); }
        }
    }
}
