using UnityEngine;

namespace MonarkX.Core
{
    public struct StateChangedEvent { public GameState From; public GameState To; }

    public struct SystemMessageEvent
    {
        public string Text;
        public float HoldSeconds; // 0 = auto
        public SystemMessageEvent(string text, float hold = 0f) { Text = text; HoldSeconds = hold; }
    }

    public struct CenterFlashEvent
    {
        public string Text;
        public Color Color;
        public CenterFlashEvent(string text, Color color) { Text = text; Color = color; }
    }

    public struct PlayerVitalsChangedEvent { public int Hp; public int MaxHp; public int Mana; public int MaxMana; }

    public struct PlayerDamagedEvent { public int Amount; public bool Blocked; }

    public struct PlayerDodgedEvent { }

    public struct PlayerBlockChangedEvent { public bool Blocking; }

    public struct PlayerDiedEvent { }

    public struct MonsterTelegraphEvent { public Vector3 Position; }

    public struct MonsterHitEvent { public int Damage; public bool Crit; public Vector3 Position; }

    public struct MonsterKilledEvent { public string MonsterId; public string DisplayName; public int Xp; }

    public struct ProgressionChangedEvent { }

    public struct LevelUpEvent { public int NewLevel; public int StatPointsGained; }

    public struct FeatureUnlockedEvent { public string Feature; }

    public struct QuestUpdatedEvent { public string Title; public string Objective; }
}
