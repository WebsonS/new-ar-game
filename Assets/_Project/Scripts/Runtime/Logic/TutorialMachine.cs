namespace MonarkX.Logic
{
    public enum TutorialStep { Move, Look, Punch, Block, Dodge, Potion, Goal, Done }

    /// <summary>
    /// First-run tutorial: one thing at a time, learned by doing it. A step only advances when the game reports that the
    /// player did that exact thing (enough times); anything else is ignored.
    /// </summary>
    public class TutorialMachine
    {
        public TutorialStep Step { get; private set; } = TutorialStep.Move;
        public int Count { get; private set; }
        public bool IsDone => Step == TutorialStep.Done;

        public static int Needed(TutorialStep s) => s == TutorialStep.Punch ? 3 : 1;

        /// <summary>The player did <paramref name="s"/>. True when that finished the current step.</summary>
        public bool Report(TutorialStep s)
        {
            if (s != Step || IsDone) return false;
            if (++Count < Needed(s)) return false;
            Step++;
            Count = 0;
            return true;
        }

        public void Skip()
        {
            Step = TutorialStep.Done;
            Count = 0;
        }

        /// <summary>The words on the card: six at most, for a six-year-old.</summary>
        public static string Words(TutorialStep s, bool touch)
        {
            switch (s)
            {
                case TutorialStep.Move: return touch ? "Move with the stick" : "Move: stick or WASD";
                case TutorialStep.Look: return touch ? "Turn to look around" : "Drag mouse to look";
                case TutorialStep.Punch: return touch ? "Tap to punch!" : "Click to punch!";
                case TutorialStep.Block: return touch ? "Hold to block!" : "Hold click to block!";
                case TutorialStep.Dodge: return "Step aside!";
                case TutorialStep.Potion: return "Drink a potion!";
                case TutorialStep.Goal: return "Beat monsters. Get their weapons!";
                default: return "";
            }
        }

        public static int WordCount(string text) =>
            string.IsNullOrWhiteSpace(text) ? 0 : text.Split(new[] { ' ' }, System.StringSplitOptions.RemoveEmptyEntries).Length;
    }
}
