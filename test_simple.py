"""
Simple test script to generate a basic video without external APIs
"""

import asyncio
import subprocess
from pathlib import Path
from main import AnimalVideoPipeline

async def create_simple_test_video():
    """Create a test video with just local generation."""
    
    # Create a simple test video clip with ffmpeg
    test_clip_dir = Path("temp_clips")
    test_clip_dir.mkdir(exist_ok=True)
    
    # Create 4 simple colored video clips
    colors = ["red", "blue", "green", "orange"]
    clip_paths = []
    
    for i, color in enumerate(colors):
        clip_path = test_clip_dir / f"test_clip_{i+1}.mp4"
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', f'color=c={color}:size=1080x1920:duration=4',
            '-vf', f'drawtext=text=Cute Animals {i+1}:fontcolor=white:fontsize=72:x=(w-text_w)/2:y=(h-text_h)/2',
            '-c:v', 'libx264',
            '-r', '30',
            str(clip_path)
        ]
        
        print(f"Creating test clip {i+1} with {color} background...")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            clip_paths.append(str(clip_path))
            print(f"SUCCESS: Created {clip_path}")
        else:
            print(f"ERROR: Failed to create clip {i+1}: {result.stderr}")
    
    if not clip_paths:
        print("ERROR: No test clips created")
        return
    
    print(f"\nSUCCESS: Created {len(clip_paths)} test clips")
    
    # Now test the audio generation
    from audio_processor import AudioProcessor
    from config import Config
    
    config = Config()
    audio_proc = AudioProcessor(config)
    
    test_script = "Here are some amazing facts about cute animals that will make your day! These adorable creatures bring joy to millions of people around the world."
    
    try:
        print("\nGenerating test audio...")
        audio_file = await audio_proc.text_to_speech(test_script)
        print(f"SUCCESS: Audio created: {audio_file}")
        
        # Test video editing
        from video_editor import VideoEditor
        
        video_editor = VideoEditor(config)
        
        # Create simple content dict
        content = {
            'animal': 'test animals',
            'hook': 'Amazing cute animals!',
            'title': 'Test Cute Animal Video'
        }
        
        print("\nAssembling final video...")
        final_video = await video_editor.assemble_video(clip_paths, audio_file, content)
        
        print(f"SUCCESS! Final video created: {final_video}")
        
        # Check if file exists and get info
        if Path(final_video).exists():
            size_mb = Path(final_video).stat().st_size / (1024 * 1024)
            print(f"Video size: {size_mb:.2f} MB")
            
            # Get duration
            duration = await video_editor.get_duration(final_video)
            print(f"Duration: {duration:.1f} seconds")
            
            return final_video
        else:
            print("ERROR: Final video file not found")
            
    except Exception as e:
        print(f"ERROR in pipeline: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(create_simple_test_video())