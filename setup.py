"""
Setup and Installation Script
Run this to set up the animal video pipeline.
"""

import asyncio
import sys
import subprocess
from pathlib import Path

async def setup_pipeline():
    """Setup the video pipeline environment."""
    print("🐾 Setting up Animal Video Pipeline...")
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        return False
    
    print("✅ Python version check passed")
    
    # Check if FFmpeg is installed
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        print("✅ FFmpeg found")
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("❌ FFmpeg not found. Please install FFmpeg:")
        print("   Windows: Download from https://ffmpeg.org/download.html")
        print("   macOS: brew install ffmpeg")
        print("   Linux: sudo apt install ffmpeg")
        return False
    
    # Create directories
    directories = [
        'output', 'temp_clips', 'temp_audio', 'thumbnails', 
        'final_videos', 'uploads', 'backup'
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✅ Created directory: {directory}")
    
    # Install Python dependencies
    print("\n📦 Installing Python dependencies...")
    try:
        subprocess.run([
            sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'
        ], check=True)
        print("✅ Dependencies installed")
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        return False
    
    # Create config file if it doesn't exist
    config_path = Path('config.yaml')
    if not config_path.exists():
        print("❌ config.yaml not found. Please copy the example config file.")
        return False
    
    print("\n🎉 Setup complete!")
    print("\n📝 Next steps:")
    print("1. Edit config.yaml with your API keys")
    print("2. Run: python main.py")
    print("\n🔑 Required API keys:")
    print("   - OpenAI API key (for content generation)")
    print("   - At least one video generation service (RunwayML, Pika, etc.)")
    print("   - Social media platform keys (optional, for publishing)")
    
    return True

if __name__ == "__main__":
    asyncio.run(setup_pipeline())