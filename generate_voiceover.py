"""
Voice-Over Demo Generator for DataStage to DBT Converter

This script generates an MP3 audio file with the demo voice-over narration.
Uses Google Text-to-Speech (gTTS) for natural-sounding audio.

Usage:
    pip install gtts pydub
    python generate_voiceover.py

Output:
    - demo_voiceover.mp3 (full ~4 minute version)
    - demo_voiceover_short.mp3 (60 second version)
"""

import os

def install_dependencies():
    """Install required packages if not present"""
    try:
        from gtts import gTTS
        from pydub import AudioSegment
        return True
    except ImportError:
        print("Installing required packages...")
        os.system("pip install gtts pydub")
        return False

# Demo script sections
INTRO = """
Welcome to the DataStage to DBT Converter. A powerful tool that transforms your IBM DataStage jobs into modern DBT models with just a few clicks.

Whether you're migrating legacy ETL pipelines or modernizing your data stack, this application makes the conversion process fast, accurate, and intelligent.
"""

INTERFACE_OVERVIEW = """
Let's take a look at the main interface. 

On the left sidebar, you'll see configuration options including:
Conversion Mode. Choose between Rule-Based for fast pattern matching, or AI Agent for smarter, context-aware conversions.
Target Schema. Set your PostgreSQL schema.
And Materialization. Select how DBT should materialize your models.

The main area has two tabs: Single Conversion for individual files, and Triple Comparison for side-by-side analysis.
"""

SINGLE_CONVERSION = """
Let's start with a Single Conversion.

I'll upload a DataStage DSX file. This is a sample customer transformation job. You can also check the Use sample option for a quick demo.

Now I'll click Convert to DBT.

And there it is! The tool has:
Parsed the DataStage job structure.
Identified all stages and data flows.
Generated a clean DBT model with Jinja templating.
And created a schema.yml for documentation.

Notice the SQL includes proper config blocks, source references, and well-structured CTEs. You can download individual files or grab everything as a ZIP package.
"""

AI_AGENT_MODE = """
Now let's switch to AI Agent mode in the sidebar.

This mode uses a multi-agent pipeline with four specialized AI agents:
First, the Analyzer. It understands the DataStage job structure.
Second, the Architect. It designs the optimal DBT model architecture.
Third, the Generator. It creates the SQL with proper translations.
And fourth, the Validator. It reviews and optimizes the output.

I'll select GPT-4o from the model dropdown and convert the same file.

The AI Agent adds comprehensive inline comments, translates DataStage expressions like Upcase to UPPER, and preserves JOIN types accurately. It even extracts the target schema from the DSX file automatically.
"""

TRIPLE_COMPARISON = """
Here's where it gets really interesting. The Triple Comparison Mode.

This tab lets you compare all three conversion methods side-by-side:
Rule-Based. Fast and deterministic.
GPT-4o. OpenAI's powerful model.
And Llama 4 Scout. Meta's open-source alternative.

I'll upload a file and click Run All Three and Compare.

Now you can see:
All three SQL outputs displayed side-by-side.
Metrics for each: line count, Jinja usage, CTEs, and comments.
A comparison analysis table showing feature differences.
And individual download buttons for each output.

This is perfect for evaluating which approach works best for your specific use case.
"""

KEY_FEATURES = """
Let's recap the key features:

Multiple conversion modes. Rule-Based for speed, AI for intelligence.
Expression translation. Automatically converts DataStage functions to PostgreSQL.
Schema extraction. Pulls target schema directly from the DSX file.
JOIN preservation. Never loses data by changing LEFT to INNER JOINs.
Comprehensive documentation. Inline comments and header blocks.
Triple comparison. Evaluate multiple AI models side-by-side.
And easy download. Individual files or complete ZIP packages.
"""

CLOSING = """
The DataStage to DBT Converter streamlines your migration journey from legacy ETL to modern analytics engineering.

Try it today with your own DSX files, or use the built-in samples to explore its capabilities.

Thank you for watching!
"""

# Short 60-second version
SHORT_VERSION = """
DataStage to DBT Converter. Transform legacy ETL jobs to modern DBT models instantly.

Upload your DSX file. Choose Rule-Based for speed, or AI Agent for smart conversions.

The tool translates expressions, preserves JOIN types, and generates documented SQL.

Use Triple Comparison to evaluate GPT-4o and Llama 4 side-by-side.

Download individual files or grab everything as a ZIP.

Modernize your data stack today!
"""


def generate_voiceover():
    """Generate the voice-over audio files"""
    try:
        from gtts import gTTS
        from pydub import AudioSegment
        import io
    except ImportError:
        print("❌ Required packages not installed. Run:")
        print("   pip install gtts pydub")
        return
    
    print("🎙️ Generating Voice-Over Demo...")
    print("=" * 50)
    
    # Combine all sections for full version
    full_script = INTRO + INTERFACE_OVERVIEW + SINGLE_CONVERSION + AI_AGENT_MODE + TRIPLE_COMPARISON + KEY_FEATURES + CLOSING
    
    # Generate full version
    print("📝 Creating full demo (~4 minutes)...")
    try:
        tts_full = gTTS(text=full_script, lang='en', slow=False)
        tts_full.save("demo_voiceover.mp3")
        print("✅ Saved: demo_voiceover.mp3")
    except Exception as e:
        print(f"❌ Error generating full demo: {e}")
    
    # Generate short version
    print("📝 Creating short demo (~60 seconds)...")
    try:
        tts_short = gTTS(text=SHORT_VERSION, lang='en', slow=False)
        tts_short.save("demo_voiceover_short.mp3")
        print("✅ Saved: demo_voiceover_short.mp3")
    except Exception as e:
        print(f"❌ Error generating short demo: {e}")
    
    # Generate individual sections (optional)
    print("\n📝 Creating individual section files...")
    sections = [
        ("01_intro.mp3", INTRO),
        ("02_interface.mp3", INTERFACE_OVERVIEW),
        ("03_single_conversion.mp3", SINGLE_CONVERSION),
        ("04_ai_agent.mp3", AI_AGENT_MODE),
        ("05_triple_comparison.mp3", TRIPLE_COMPARISON),
        ("06_features.mp3", KEY_FEATURES),
        ("07_closing.mp3", CLOSING),
    ]
    
    # Create sections folder
    os.makedirs("demo_audio_sections", exist_ok=True)
    
    for filename, text in sections:
        try:
            filepath = os.path.join("demo_audio_sections", filename)
            tts = gTTS(text=text, lang='en', slow=False)
            tts.save(filepath)
            print(f"  ✅ {filename}")
        except Exception as e:
            print(f"  ❌ {filename}: {e}")
    
    print("\n" + "=" * 50)
    print("🎉 Voice-over generation complete!")
    print("\nGenerated files:")
    print("  📁 demo_voiceover.mp3 - Full demo (~4 min)")
    print("  📁 demo_voiceover_short.mp3 - Short version (~60 sec)")
    print("  📁 demo_audio_sections/ - Individual sections")
    print("\n💡 Tip: Use these with screen recording software like:")
    print("   - OBS Studio (free)")
    print("   - Camtasia")
    print("   - ScreenPal")


def generate_with_edge_tts():
    """Alternative: Use Microsoft Edge TTS for higher quality voices"""
    print("\n🎙️ Generating with Microsoft Edge TTS (higher quality)...")
    
    try:
        import edge_tts
        import asyncio
    except ImportError:
        print("Installing edge-tts for higher quality voices...")
        os.system("pip install edge-tts")
        import edge_tts
        import asyncio
    
    async def create_audio(text, filename, voice="en-US-AriaNeural"):
        """Create audio file using Edge TTS"""
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(filename)
    
    # Full script
    full_script = INTRO + INTERFACE_OVERVIEW + SINGLE_CONVERSION + AI_AGENT_MODE + TRIPLE_COMPARISON + KEY_FEATURES + CLOSING
    
    print("📝 Creating high-quality demo with neural voice...")
    
    try:
        asyncio.run(create_audio(full_script, "demo_voiceover_hq.mp3"))
        print("✅ Saved: demo_voiceover_hq.mp3")
        
        asyncio.run(create_audio(SHORT_VERSION, "demo_voiceover_short_hq.mp3"))
        print("✅ Saved: demo_voiceover_short_hq.mp3")
        
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    print("=" * 60)
    print("  🎬 DataStage to DBT Converter - Voice Over Generator")
    print("=" * 60)
    print()
    
    # Check/install dependencies
    install_dependencies()
    
    # Generate standard quality version (gTTS)
    generate_voiceover()
    
    # Ask if user wants higher quality
    print("\n" + "-" * 60)
    response = input("\n🎤 Generate higher quality version with Edge TTS? (y/n): ").strip().lower()
    
    if response == 'y':
        generate_with_edge_tts()
    
    print("\n✨ All done! Your voice-over files are ready.")
