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

    public struct PlayerVitalsChangedEvent { public int Hp; public int MaxHp; public int Mana; public int MaxMana; public int Stamina; public int MaxStamina; }

    public struct PlayerDamagedEvent { public int Amount; public bool Blocked; }

    public struct PlayerDodgedEvent { }

    public struct PlayerBlockChangedEvent { public bool Blocking; }

    public struct PlayerDiedEvent { }

    /// <summary>A boss starts winding up an attack. MustBlock = it cannot be stepped out of.</summary>
    public struct BossTelegraphEvent { public string Attack; public bool MustBlock; public Vector3 Position; }

    /// <summary>A monster or boss starts an attack at the player, or lands one (Landed). The view swings to it (FaceRules).</summary>
    public struct AttackStartedEvent { public Vector3 Position; public float ChestY; public bool Landed; }

    public struct BossVitalsEvent { public string Name; public int Hp; public int MaxHp; public bool Visible; }

    public struct BossStaggeredEvent { }

    public struct BossPhaseEvent { public int Phase; }

    public struct PunchMissedEvent { public bool TooFar; }

    /// <summary>A punch would land right now (the crosshair turns red) or not.</summary>
    public struct AimChangedEvent { public bool InReach; }

    /// <summary>A hall monster died (its loot drops where it fell).</summary>
    public struct MonsterKilledEvent { public string MonsterId; public string Name; public int Xp; public Vector3 Position; }

    /// <summary>A hall monster turned on the player (Aggressive) or gave up / died (not).</summary>
    public struct MonsterAggroEvent { public string Name; public bool Aggressive; }

    public struct ProgressionChangedEvent { }

    public struct LevelUpEvent { public int NewLevel; public int StatPointsGained; }

    public struct FeatureUnlockedEvent { public string Feature; }

    public struct QuestUpdatedEvent { public string Title; public string Objective; }
}
