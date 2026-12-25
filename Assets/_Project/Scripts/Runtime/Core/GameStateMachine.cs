using System;
using System.Collections.Generic;

namespace MonarkX.Core
{
    public enum GameState
    {
        None,
        Safety,
        PlaneScan,
        Intro,
        Explore, // walking the dungeon hall: roaming monsters, the Gate
        Combat,
        LevelUp,
        Results
    }

    /// <summary>Explicit transition table. Pure C#.</summary>
    public class GameStateMachine
    {
        private static readonly Dictionary<GameState, GameState[]> Allowed = new Dictionary<GameState, GameState[]>
        {
            { GameState.None, new[] { GameState.Safety } },
            { GameState.Safety, new[] { GameState.PlaneScan } },
            { GameState.PlaneScan, new[] { GameState.Intro } },
            { GameState.Intro, new[] { GameState.Explore } },
            { GameState.Explore, new[] { GameState.Combat, GameState.LevelUp, GameState.Results } }, // level up / fall in the hall
            { GameState.Combat, new[] { GameState.LevelUp, GameState.Results } },
            { GameState.LevelUp, new[] { GameState.Combat, GameState.Results, GameState.Explore } },
            { GameState.Results, new[] { GameState.Explore } },
        };

        public GameState Current { get; private set; } = GameState.None;

        public event Action<GameState, GameState> Changed;

        public bool CanTransition(GameState to) =>
            Allowed.TryGetValue(Current, out var targets) && Array.IndexOf(targets, to) >= 0;

        public bool TryTransition(GameState to)
        {
            if (!CanTransition(to)) return false;
            var from = Current;
            Current = to;
            Changed?.Invoke(from, to);
            return true;
        }
    }
}
