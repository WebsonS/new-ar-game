using System;
using System.Collections.Generic;

namespace MonarkX.Core
{
    public enum GameState
    {
        None,
        Intro,
        PlaneScan,
        Safety,
        PortalOpen,
        Combat,
        LevelUp,
        Results
    }

    /// <summary>Explicit transition table. Pure C#.</summary>
    public class GameStateMachine
    {
        private static readonly Dictionary<GameState, GameState[]> Allowed = new Dictionary<GameState, GameState[]>
        {
            { GameState.None, new[] { GameState.Intro } },
            { GameState.Intro, new[] { GameState.PlaneScan } },
            { GameState.PlaneScan, new[] { GameState.Safety } },
            { GameState.Safety, new[] { GameState.PortalOpen } },
            { GameState.PortalOpen, new[] { GameState.Combat } },
            { GameState.Combat, new[] { GameState.LevelUp, GameState.Results } },
            { GameState.LevelUp, new[] { GameState.Combat, GameState.Results } },
            { GameState.Results, new[] { GameState.PortalOpen, GameState.Combat, GameState.Intro } }, // Combat = retry the same boss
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
