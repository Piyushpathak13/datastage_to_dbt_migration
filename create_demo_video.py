"""
Demo Video Generator for DataStage to DBT Converter

This script creates a professional demo video with:
- Animated slides showcasing app features
- Text-to-speech narration
- Smooth transitions

Requirements:
    pip install moviepy pillow edge-tts numpy

Usage:
    python create_demo_video.py

Output:
    - demo_video.mp4 (full demo with audio)
"""

import os
import asyncio
import tempfile
import shutil
from pathlib import Path

# Check and install dependencies
def check_dependencies():
    required = ['moviepy', 'PIL', 'edge_tts', 'numpy']
    missing = []
    
    try:
        from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, TextClip, ColorClip
        from PIL import Image, ImageDraw, ImageFont
        import edge_tts
        import numpy as np
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("\nInstalling required packages...")
        os.system("pip install moviepy pillow edge-tts numpy")
        print("\nPlease run the script again after installation.")
        return False
    return True


# Demo content - slides with narration
DEMO_SLIDES = [
    {
        "title": "DataStage to DBT Converter",
        "subtitle": "Transform Legacy ETL to Modern Analytics",
        "narration": "Welcome to the DataStage to DBT Converter. A powerful tool that transforms your IBM DataStage jobs into modern DBT models with just a few clicks.",
        "duration": 6,
        "bg_color": "#1E3A5F",
        "icon": "🔄"
    },
    {
        "title": "The Challenge",
        "bullets": [
            "• Legacy DataStage jobs are complex",
            "• Manual conversion is time-consuming",
            "• Risk of translation errors",
            "• Documentation often missing"
        ],
        "narration": "Migrating from DataStage to DBT manually is complex, time-consuming, and error-prone. Organizations spend weeks converting even simple ETL jobs.",
        "duration": 7,
        "bg_color": "#2C3E50",
        "icon": "⚠️"
    },
    {
        "title": "Our Solution",
        "bullets": [
            "• Automatic DSX file parsing",
            "• Rule-Based conversion engine",
            "• AI-powered intelligent conversion",
            "• Comprehensive documentation"
        ],
        "narration": "Our converter automates the entire process. Upload your DSX file, choose your conversion mode, and get production-ready DBT models in seconds.",
        "duration": 8,
        "bg_color": "#1ABC9C",
        "icon": "✨"
    },
    {
        "title": "Two Conversion Modes",
        "bullets": [
            "⚡ Rule-Based: Fast & Deterministic",
            "🤖 AI Agent: Smart & Context-Aware",
            "",
            "Choose based on your needs!"
        ],
        "narration": "Choose between Rule-Based mode for fast pattern matching, or AI Agent mode for smarter, context-aware conversions using GPT-4o or Llama 4.",
        "duration": 7,
        "bg_color": "#3498DB",
        "icon": "🎯"
    },
    {
        "title": "AI Multi-Agent Pipeline",
        "bullets": [
            "🔍 Analyzer: Understands job structure",
            "📐 Architect: Designs DBT models",
            "⚙️ Generator: Creates SQL code",
            "✅ Validator: Reviews & optimizes"
        ],
        "narration": "The AI Agent uses four specialized agents working together. The Analyzer understands your job, the Architect designs the model, the Generator writes the SQL, and the Validator ensures quality.",
        "duration": 9,
        "bg_color": "#9B59B6",
        "icon": "🤖"
    },
    {
        "title": "Key Features",
        "bullets": [
            "✅ Expression translation to PostgreSQL",
            "✅ JOIN type preservation",
            "✅ Schema extraction from DSX",
            "✅ Inline documentation"
        ],
        "narration": "Key features include automatic expression translation, JOIN type preservation so you never lose data, schema extraction directly from your DSX file, and comprehensive inline documentation.",
        "duration": 8,
        "bg_color": "#E74C3C",
        "icon": "🚀"
    },
    {
        "title": "Triple Comparison Mode",
        "bullets": [
            "Compare all three methods side-by-side:",
            "• Rule-Based output",
            "• GPT-4o output", 
            "• Llama 4 output"
        ],
        "narration": "The Triple Comparison Mode lets you evaluate all three conversion methods side-by-side. Compare Rule-Based, GPT-4o, and Llama 4 outputs to choose the best approach for your use case.",
        "duration": 8,
        "bg_color": "#F39C12",
        "icon": "⚖️"
    },
    {
        "title": "Easy Download Options",
        "bullets": [
            "📥 Individual SQL files",
            "📋 Schema.yml documentation",
            "📦 Complete ZIP package",
            "📄 README with instructions"
        ],
        "narration": "Download individual SQL files, schema documentation, or grab everything as a complete ZIP package with a README file. Ready to drop into your DBT project.",
        "duration": 7,
        "bg_color": "#27AE60",
        "icon": "💾"
    },
    {
        "title": "Get Started Today!",
        "subtitle": "Modernize Your Data Stack",
        "bullets": [
            "",
            "Upload your DSX file",
            "Choose your conversion mode",
            "Download DBT models",
            "",
            "🌐 Try it now!"
        ],
        "narration": "Get started today! Upload your DataStage DSX file, choose your conversion mode, and download production-ready DBT models. Modernize your data stack with the DataStage to DBT Converter.",
        "duration": 8,
        "bg_color": "#1E3A5F",
        "icon": "🎉"
    },
]


def create_slide_image(slide, width=1920, height=1080):
    """Create a slide image using PIL"""
    from PIL import Image, ImageDraw, ImageFont
    
    # Parse background color
    bg_color = slide.get("bg_color", "#1E3A5F")
    if bg_color.startswith("#"):
        bg_color = tuple(int(bg_color[i:i+2], 16) for i in (1, 3, 5))
    
    # Create image
    img = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    
    # Try to load fonts (fallback to default if not available)
    try:
        title_font = ImageFont.truetype("arial.ttf", 72)
        subtitle_font = ImageFont.truetype("arial.ttf", 48)
        bullet_font = ImageFont.truetype("arial.ttf", 42)
        icon_font = ImageFont.truetype("seguiemj.ttf", 120)  # Emoji font
    except:
        title_font = ImageFont.load_default()
        subtitle_font = title_font
        bullet_font = title_font
        icon_font = title_font
    
    y_offset = 100
    
    # Draw icon
    icon = slide.get("icon", "")
    if icon:
        try:
            draw.text((width//2 - 60, y_offset), icon, font=icon_font, fill="white")
        except:
            pass
        y_offset += 150
    
    # Draw title
    title = slide.get("title", "")
    if title:
        bbox = draw.textbbox((0, 0), title, font=title_font)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, y_offset), title, font=title_font, fill="white")
        y_offset += 100
    
    # Draw subtitle
    subtitle = slide.get("subtitle", "")
    if subtitle:
        bbox = draw.textbbox((0, 0), subtitle, font=subtitle_font)
        text_width = bbox[2] - bbox[0]
        draw.text(((width - text_width) // 2, y_offset), subtitle, font=subtitle_font, fill="#CCCCCC")
        y_offset += 80
    
    # Draw bullets
    bullets = slide.get("bullets", [])
    y_offset += 50
    for bullet in bullets:
        if bullet:
            draw.text((200, y_offset), bullet, font=bullet_font, fill="white")
        y_offset += 60
    
    # Add footer
    footer = "DataStage to DBT Converter | Powered by AI"
    bbox = draw.textbbox((0, 0), footer, font=bullet_font)
    text_width = bbox[2] - bbox[0]
    draw.text(((width - text_width) // 2, height - 80), footer, font=bullet_font, fill="#666666")
    
    return img


async def generate_audio(text, output_path, voice="en-US-GuyNeural"):
    """Generate audio using Edge TTS"""
    import edge_tts
    
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)


def create_demo_video():
    """Create the full demo video"""
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips
    import numpy as np
    
    print("🎬 Creating Demo Video for DataStage to DBT Converter")
    print("=" * 60)
    
    # Create temp directory for assets
    temp_dir = tempfile.mkdtemp()
    print(f"📁 Working directory: {temp_dir}")
    
    video_clips = []
    
    try:
        for i, slide in enumerate(DEMO_SLIDES):
            print(f"\n📝 Processing slide {i+1}/{len(DEMO_SLIDES)}: {slide['title']}")
            
            # Generate slide image
            print("   🖼️ Creating slide image...")
            img = create_slide_image(slide)
            img_path = os.path.join(temp_dir, f"slide_{i}.png")
            img.save(img_path)
            
            # Generate audio narration
            print("   🎙️ Generating narration...")
            audio_path = os.path.join(temp_dir, f"audio_{i}.mp3")
            asyncio.run(generate_audio(slide["narration"], audio_path))
            
            # Create video clip
            print("   🎥 Creating video clip...")
            
            # Load audio to get actual duration
            audio_clip = AudioFileClip(audio_path)
            actual_duration = max(audio_clip.duration + 1, slide["duration"])  # Add 1 sec buffer
            
            # Create image clip with audio
            img_clip = ImageClip(img_path).set_duration(actual_duration)
            img_clip = img_clip.set_audio(audio_clip)
            
            video_clips.append(img_clip)
            print(f"   ✅ Slide {i+1} complete ({actual_duration:.1f}s)")
        
        # Concatenate all clips
        print("\n🔗 Concatenating video clips...")
        final_video = concatenate_videoclips(video_clips, method="compose")
        
        # Export video
        output_path = "demo_video.mp4"
        print(f"\n💾 Exporting to {output_path}...")
        final_video.write_videofile(
            output_path,
            fps=24,
            codec='libx264',
            audio_codec='aac',
            temp_audiofile=os.path.join(temp_dir, 'temp-audio.m4a'),
            remove_temp=True,
            verbose=False,
            logger=None
        )
        
        # Close clips
        for clip in video_clips:
            clip.close()
        final_video.close()
        
        print("\n" + "=" * 60)
        print("🎉 Video created successfully!")
        print(f"📁 Output: {os.path.abspath(output_path)}")
        
        # Get file size
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"📊 Size: {size_mb:.1f} MB")
        
    finally:
        # Cleanup temp directory
        print("\n🧹 Cleaning up temporary files...")
        shutil.rmtree(temp_dir, ignore_errors=True)


def create_quick_video():
    """Create a simpler video without complex dependencies"""
    print("🎬 Creating Quick Demo Video (Simple Mode)")
    print("=" * 60)
    
    try:
        from moviepy.editor import TextClip, ColorClip, CompositeVideoClip, concatenate_videoclips, AudioFileClip
        import edge_tts
    except ImportError:
        print("❌ Missing dependencies. Installing...")
        os.system("pip install moviepy edge-tts")
        print("Please run the script again.")
        return
    
    temp_dir = tempfile.mkdtemp()
    clips = []
    
    # Simplified slides
    simple_slides = [
        ("DataStage to DBT Converter", "Transform Legacy ETL to Modern Analytics", 
         "Welcome to the DataStage to DBT Converter. Transform your IBM DataStage jobs into modern DBT models instantly.", "#1E3A5F"),
        ("Two Conversion Modes", "Rule-Based • AI Agent", 
         "Choose Rule-Based for fast conversion, or AI Agent for smart, context-aware transformations using GPT-4o or Llama 4.", "#3498DB"),
        ("Key Features", "Expression Translation • JOIN Preservation • Schema Extraction", 
         "Automatic expression translation, JOIN type preservation, and comprehensive documentation included.", "#27AE60"),
        ("Get Started Today!", "Upload • Convert • Download", 
         "Upload your DSX file, choose your mode, and download production-ready DBT models. Try it now!", "#E74C3C"),
    ]
    
    for i, (title, subtitle, narration, color) in enumerate(simple_slides):
        print(f"📝 Creating slide {i+1}: {title}")
        
        # Generate audio
        audio_path = os.path.join(temp_dir, f"audio_{i}.mp3")
        asyncio.run(generate_audio(narration, audio_path, "en-US-GuyNeural"))
        
        # Get audio duration
        audio = AudioFileClip(audio_path)
        duration = audio.duration + 0.5
        
        # Create background
        bg = ColorClip(size=(1280, 720), color=[int(color[i:i+2], 16) for i in (1, 3, 5)])
        bg = bg.set_duration(duration)
        
        # Create text clips
        title_clip = TextClip(title, fontsize=60, color='white', font='Arial-Bold')
        title_clip = title_clip.set_position(('center', 250)).set_duration(duration)
        
        sub_clip = TextClip(subtitle, fontsize=36, color='#CCCCCC', font='Arial')
        sub_clip = sub_clip.set_position(('center', 350)).set_duration(duration)
        
        # Composite
        video = CompositeVideoClip([bg, title_clip, sub_clip])
        video = video.set_audio(audio)
        
        clips.append(video)
    
    # Concatenate
    print("\n🔗 Building final video...")
    final = concatenate_videoclips(clips)
    
    output_path = "demo_video_quick.mp4"
    final.write_videofile(output_path, fps=24, codec='libx264', audio_codec='aac',
                          verbose=False, logger=None)
    
    print(f"\n✅ Video saved: {output_path}")
    shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    print("=" * 60)
    print("  🎬 DataStage to DBT Converter - Video Demo Generator")
    print("=" * 60)
    print()
    
    if not check_dependencies():
        exit(1)
    
    print("Choose video type:")
    print("  1. Full demo with slides (~1 min)")
    print("  2. Quick demo (simpler, faster)")
    print()
    
    choice = input("Enter choice (1/2) [1]: ").strip() or "1"
    
    if choice == "2":
        create_quick_video()
    else:
        create_demo_video()
    
    print("\n✨ Done!")
