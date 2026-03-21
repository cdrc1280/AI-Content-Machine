"""
tts_engine.py
=============
Converts the script text to a voice audio file.
Uses Microsoft Edge TTS — completely FREE, no API key needed.
Sounds like a real human voice.

Available voices include English and Filipino options.
"""

import asyncio
import os
import edge_tts
import config


async def text_to_speech_async(text, output_file, voice=None):
    """
    Convert text to speech and save as an MP3 file.
    Uses Microsoft Edge TTS (free).
    
    Args:
        text: The narration text to convert
        output_file: Path where the MP3 file will be saved
        voice: Voice name (see config.py for options)
    
    Returns:
        Path to the saved audio file
    """
    if voice is None:
        voice = config.DEFAULT_VOICE
    
    print(f"[TTS] Converting text to speech using voice: {voice}")
    print(f"[TTS] Text preview: {text[:80]}...")
    
    # Create output directory if needed
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    # Generate speech with edge-tts
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_file)
    
    print(f"[TTS] Audio saved to: {output_file}")
    return output_file


def generate_voiceover(text, output_filename="narration.mp3", voice=None):
    """
    Main function: Convert narration text to MP3 audio file.
    This is what you call from main.py
    
    Args:
        text: Script narration text
        output_filename: Name of the output file
        voice: Optional voice override
    
    Returns:
        Full path to the generated MP3 file
    """
    # Build full output path
    output_path = os.path.join(config.AUDIO_DIR, output_filename)
    
    # Run the async function
    asyncio.run(text_to_speech_async(text, output_path, voice))
    
    # Get audio duration
    try:
        from moviepy.editor import AudioFileClip
        audio = AudioFileClip(output_path)
        duration = audio.duration
        audio.close()
        print(f"[TTS] Audio duration: {duration:.1f} seconds")
    except Exception:
        print("[TTS] (Could not check duration - moviepy not ready yet)")
    
    return output_path


def list_available_voices():
    """
    Print all available free TTS voices.
    Run this to discover more voice options.
    """
    print("Available voices from config.py:")
    for name, voice_id in config.TTS_VOICES.items():
        print(f"  {name}: {voice_id}")
    
    print("\nTo use a voice, pass it to generate_voiceover():")
    print("  generate_voiceover(text, voice=config.TTS_VOICES['ph_female'])")


# ---- TEST ----
if __name__ == "__main__":
    import os
    os.makedirs(config.AUDIO_DIR, exist_ok=True)
    
    print("=" * 50)
    print("TESTING TTS ENGINE")
    print("=" * 50)
    
    test_text = """Did you know there are 5 free AI tools that can save you hours every day? 
    Stick around because number 3 will completely change how you work. 
    First up is Claude AI — it writes emails, summaries, and code in seconds. 
    Next, there's Canva AI for creating stunning graphics with zero design skills. 
    Third — and this one is incredible — Perplexity AI searches the web and gives you real answers. 
    Number four is Runway ML for turning any photo into a video. 
    And finally, ElevenLabs lets you clone any voice for free. 
    Found this useful? Hit that like button and subscribe for more tips like this every day!"""
    
    output = generate_voiceover(test_text, "test_narration.mp3")
    print(f"\nSuccess! File saved at: {output}")
    
    list_available_voices()
