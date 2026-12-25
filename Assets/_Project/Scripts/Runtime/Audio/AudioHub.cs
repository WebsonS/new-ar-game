using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Audio
{
    public enum Sfx { PortalTear, PunchHit, PunchWhiff, Telegraph, PlayerHurt, LevelUp, SystemChime, Block, Unlock }

    /// <summary>Plays assigned clips from GameContent, or procedural placeholders when a clip is missing.</summary>
    public class AudioHub : MonoBehaviour
    {
        private AudioSource _oneShots;
        private AudioSource _breathing;
        private GameContent _content;

        private AudioClip _pTear, _pHit, _pWhiff, _pTele, _pHurt, _pLevel, _pChime, _pBlock, _pUnlock, _pBreath;

        public void Init(GameContent content)
        {
            _content = content;
            _oneShots = gameObject.AddComponent<AudioSource>();
            _oneShots.playOnAwake = false;
            _oneShots.spatialBlend = 0f;
            _breathing = gameObject.AddComponent<AudioSource>();
            _breathing.playOnAwake = false;
            _breathing.loop = true;

            _pTear = ProceduralAudio.Tone("Tear", 90f, 1.6f, 0.5f, 30f);
            _pHit = ProceduralAudio.NoiseBurst("Hit", 0.12f, 0.6f, 0.3f);
            _pWhiff = ProceduralAudio.NoiseBurst("Whiff", 0.15f, 0.2f, 0.85f);
            _pTele = ProceduralAudio.Tone("Telegraph", 300f, 0.5f, 0.25f, 700f);
            _pHurt = ProceduralAudio.Tone("Hurt", 160f, 0.25f, 0.4f, 80f);
            _pLevel = ProceduralAudio.Tone("LevelUp", 520f, 0.7f, 0.3f, 1040f);
            _pChime = ProceduralAudio.Tone("Chime", 880f, 0.18f, 0.15f, 1320f);
            _pBlock = ProceduralAudio.NoiseBurst("Block", 0.1f, 0.5f, 0.75f);
            _pUnlock = ProceduralAudio.Tone("Unlock", 660f, 0.45f, 0.25f, 990f);
            _pBreath = ProceduralAudio.Breathing();
        }

        public void Play(Sfx sfx, float volume = 1f)
        {
            var clip = Resolve(sfx);
            if (clip && _oneShots) _oneShots.PlayOneShot(clip, volume);
        }

        public void StartBreathing()
        {
            if (!_breathing) return;
            _breathing.clip = _content && _content.breathing ? _content.breathing : _pBreath;
            _breathing.volume = 1f;
            _breathing.Play();
        }

        public void SetBreathingVolume(float v)
        {
            if (!_breathing) return;
            _breathing.volume = v;
            if (v <= 0.001f && _breathing.isPlaying) _breathing.Stop();
        }

        private AudioClip Resolve(Sfx sfx)
        {
            var c = _content;
            switch (sfx)
            {
                case Sfx.PortalTear: return c && c.portalTear ? c.portalTear : _pTear;
                case Sfx.PunchHit: return c && c.punchHit ? c.punchHit : _pHit;
                case Sfx.PunchWhiff: return c && c.punchWhiff ? c.punchWhiff : _pWhiff;
                case Sfx.Telegraph: return c && c.telegraph ? c.telegraph : _pTele;
                case Sfx.PlayerHurt: return c && c.playerHurt ? c.playerHurt : _pHurt;
                case Sfx.LevelUp: return c && c.levelUp ? c.levelUp : _pLevel;
                case Sfx.SystemChime: return c && c.systemChime ? c.systemChime : _pChime;
                case Sfx.Block: return _pBlock;
                case Sfx.Unlock: return _pUnlock;
                default: return null;
            }
        }
    }
}
