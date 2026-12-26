using MonarkX.Data;
using UnityEngine;

namespace MonarkX.Audio
{
    public enum Sfx { PortalTear, PunchHit, PunchWhiff, Telegraph, PlayerHurt, LevelUp, SystemChime, Block, Unlock, Rush, Roar, Slam, GuardBreak, Stagger }

    /// <summary>Plays assigned clips from GameContent, or procedural placeholders when a clip is missing.</summary>
    public class AudioHub : MonoBehaviour
    {
        private AudioSource _oneShots;
        private AudioSource _breathing;
        private AudioSource _heartbeat;
        private GameContent _content;

        private AudioClip _pTear, _pHit, _pWhiff, _pTele, _pHurt, _pLevel, _pChime, _pBlock, _pUnlock, _pBreath;
        private AudioClip _pRush, _pRoar, _pSlam, _pGuard, _pStagger, _pHeart;

        public void Init(GameContent content)
        {
            _content = content;
            _oneShots = gameObject.AddComponent<AudioSource>();
            _oneShots.playOnAwake = false;
            _oneShots.spatialBlend = 0f;
            _breathing = gameObject.AddComponent<AudioSource>();
            _breathing.playOnAwake = false;
            _breathing.loop = true;
            _heartbeat = gameObject.AddComponent<AudioSource>();
            _heartbeat.playOnAwake = false;
            _heartbeat.loop = true;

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
            _pRush = ProceduralAudio.Swell("Rush", 1.6f, 0.6f);
            _pRoar = ProceduralAudio.Growl("Roar", 2.3f, 0.7f);
            _pSlam = ProceduralAudio.NoiseBurst("Slam", 0.5f, 0.9f, 0.93f);
            _pGuard = ProceduralAudio.Tone("GuardBreak", 220f, 0.35f, 0.4f, 70f);
            _pStagger = ProceduralAudio.Tone("Stagger", 420f, 0.3f, 0.3f, 210f);
            _pHeart = ProceduralAudio.Heartbeat();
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

        /// <summary>Looping lub-dub (about 70 bpm). Pitch below 1 slows it.</summary>
        public void StartHeartbeat(float volume = 1f, float pitch = 1f)
        {
            if (!_heartbeat) return;
            _heartbeat.clip = _pHeart;
            _heartbeat.volume = volume;
            _heartbeat.pitch = pitch;
            if (!_heartbeat.isPlaying) _heartbeat.Play();
        }

        public void SetHeartbeat(float volume, float pitch = 1f)
        {
            if (!_heartbeat) return;
            _heartbeat.volume = volume;
            _heartbeat.pitch = pitch;
            if (volume <= 0.001f && _heartbeat.isPlaying) _heartbeat.Stop();
        }

        /// <summary>0–1 position inside the current heartbeat (0 = the "lub"), so visuals can pulse in sync.</summary>
        public float HeartbeatPhase =>
            _heartbeat && _heartbeat.isPlaying && _heartbeat.clip ? _heartbeat.time / _heartbeat.clip.length : -1f;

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
                case Sfx.Rush: return _pRush;
                case Sfx.Roar: return _pRoar;
                case Sfx.Slam: return _pSlam;
                case Sfx.GuardBreak: return _pGuard;
                case Sfx.Stagger: return _pStagger;
                default: return null;
            }
        }
    }
}
