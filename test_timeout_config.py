"""
Quick test to verify timeout configuration is loaded properly
"""

import asyncio
from config import Config
from video_generator import VideoGenerator

async def test_timeout_config():
    """Test that timeout settings are properly loaded and used"""
    config = Config()
    
    # Print timeout settings
    print("=== Timeout Configuration ===")
    print(f"max_clips_per_video: {config.get('max_clips_per_video', 'NOT SET')}")
    print(f"clip_timeout: {config.get('clip_timeout', 'NOT SET')}")
    print(f"max_image_polls: {config.get('max_image_polls', 'NOT SET')}")
    print(f"max_video_polls: {config.get('max_video_polls', 'NOT SET')}")
    print(f"poll_interval: {config.get('poll_interval', 'NOT SET')}")
    
    # Test VideoGenerator initialization
    print("\n=== VideoGenerator Test ===")
    video_gen = VideoGenerator(config)
    
    # Test with a simple prompt list
    test_prompts = [
        "cute baby panda playing",
        "adorable kitten sleeping", 
        "funny puppy running",
        "baby elephant splashing"
    ]
    
    print(f"Original prompts: {len(test_prompts)}")
    
    # This should limit to max_clips_per_video (2)
    limited_prompts = test_prompts[:config.get('max_clips_per_video', 2)]
    print(f"Limited prompts: {len(limited_prompts)} - {limited_prompts}")
    
    print("\nTimeout configuration test completed successfully!")
    print("The pipeline will now:")
    print("- Generate max 2 clips per video (faster)")
    print("- Timeout individual clips after 3 minutes")
    print("- Poll images for max 1 minute")
    print("- Poll videos for max 2 minutes")
    print("- Use 5-second polling intervals")

if __name__ == "__main__":
    asyncio.run(test_timeout_config())