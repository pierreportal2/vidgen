#!/usr/bin/env python3
"""
Automated AI-Generated Cute Animal Video Pipeline
Main orchestration script for generating short videos about cute animals.
"""

import asyncio
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from content_generator import ContentGenerator
from video_generator import VideoGenerator
from audio_processor import AudioProcessor
from video_editor import VideoEditor
from thumbnail_generator import ThumbnailGenerator
from publisher import Publisher
from config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AnimalVideoPipeline:
    def __init__(self, config_path: str = "config.yaml"):
        self.config = Config(config_path)
        self.content_gen = ContentGenerator(self.config)
        self.video_gen = VideoGenerator(self.config)
        self.audio_proc = AudioProcessor(self.config)
        self.video_editor = VideoEditor(self.config)
        self.thumbnail_gen = ThumbnailGenerator(self.config)
        self.publisher = Publisher(self.config)
        
        self.output_dir = Path("output")
        self.output_dir.mkdir(exist_ok=True)
    
    async def generate_single_video(self, animal: str = None) -> Dict[str, Any]:
        """Generate a single cute animal video short."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_id = f"cute_animal_{timestamp}"
        
        logger.info(f"Starting video generation: {video_id}")
        
        try:
            # 1. Generate content (script, facts, prompts)
            content = await self.content_gen.generate_content(animal)
            logger.info(f"Generated content for {content['animal']}")
            
            # 2. Generate AI video clips
            video_clips = await self.video_gen.generate_clips(content['video_prompts'])
            logger.info(f"Generated {len(video_clips)} video clips")
            
            # 3. Generate narration audio
            audio_file = await self.audio_proc.text_to_speech(content['script'])
            logger.info(f"Generated narration audio: {audio_file}")
            
            # 4. Assemble final video
            final_video = await self.video_editor.assemble_video(
                video_clips, audio_file, content
            )
            logger.info(f"Assembled final video: {final_video}")
            
            # 5. Generate thumbnail
            thumbnail = await self.thumbnail_gen.create_thumbnail(
                final_video, content['animal'], content['hook']
            )
            logger.info(f"Generated thumbnail: {thumbnail}")
            
            return {
                'video_id': video_id,
                'video_path': final_video,
                'thumbnail_path': thumbnail,
                'content': content,
                'duration': await self.video_editor.get_duration(final_video)
            }
            
        except Exception as e:
            logger.error(f"Error generating video {video_id}: {e}")
            raise
    
    async def generate_batch(self, count: int = 5, animals: List[str] = None) -> List[Dict[str, Any]]:
        """Generate multiple videos in batch."""
        videos = []
        
        for i in range(count):
            animal = animals[i] if animals and i < len(animals) else None
            try:
                video = await self.generate_single_video(animal)
                videos.append(video)
                logger.info(f"Completed video {i+1}/{count}")
                
                # Add delay between generations to avoid rate limits
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"Failed to generate video {i+1}: {e}")
                continue
        
        return videos
    
    async def publish_videos(self, videos: List[Dict[str, Any]], platforms: List[str] = None):
        """Publish generated videos to specified platforms."""
        if not platforms:
            platforms = self.config.get('default_platforms', ['youtube_shorts'])
        
        for video in videos:
            try:
                results = await self.publisher.publish_to_platforms(
                    video, platforms
                )
                logger.info(f"Published {video['video_id']} to {len(results)} platforms")
                
            except Exception as e:
                logger.error(f"Failed to publish {video['video_id']}: {e}")
    
    async def run_daily_batch(self):
        """Run the daily automated batch generation."""
        logger.info("Starting daily batch generation")
        
        # Generate videos
        videos = await self.generate_batch(
            count=self.config.get('daily_video_count', 3)
        )
        
        if videos:
            # Publish videos
            await self.publish_videos(videos)
            logger.info(f"Daily batch complete: {len(videos)} videos generated and published")
        else:
            logger.warning("No videos generated in daily batch")

async def main():
    """Main entry point."""
    pipeline = AnimalVideoPipeline()
    
    # For testing - generate a single video
    video = await pipeline.generate_single_video()
    print(f"Generated video: {video['video_path']}")

if __name__ == "__main__":
    asyncio.run(main())