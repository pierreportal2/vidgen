"""
AI Video Generator
Integrates with various AI video generation APIs to create video clips.
"""

import asyncio
import aiohttp
import os
from pathlib import Path
from typing import List, Dict, Any
import logging
import time

logger = logging.getLogger(__name__)

class VideoGenerator:
    def __init__(self, config):
        self.config = config
        self.output_dir = Path("temp_clips")
        self.output_dir.mkdir(exist_ok=True)
        
        # Priority order for video generation services
        self.services = [
            {'name': 'runwayml', 'enabled': config.get('runwayml_api_key')},
            {'name': 'pika', 'enabled': config.get('pika_api_key')},
            {'name': 'stable_video', 'enabled': config.get('stability_api_key')},
            {'name': 'luma', 'enabled': config.get('luma_api_key')}
        ]
    
    async def generate_clips(self, prompts: List[str]) -> List[str]:
        """Generate video clips from text prompts with timeout handling."""
        clips = []
        max_clips = self.config.get('max_clips_per_video', 2)  # Limit to 2 clips for speed
        
        # Limit prompts to reduce generation time
        prompts = prompts[:max_clips]
        logger.info(f"Generating {len(prompts)} clips (limited for performance)")
        
        for i, prompt in enumerate(prompts):
            try:
                # Add timeout per clip
                clip_path = await asyncio.wait_for(
                    self._generate_single_clip(prompt, f"clip_{i+1}"),
                    timeout=self.config.get('clip_timeout', 180)  # 3 minutes per clip
                )
                
                if clip_path:
                    clips.append(clip_path)
                    logger.info(f"Generated clip {i+1}/{len(prompts)}: {clip_path}")
                else:
                    logger.warning(f"Clip {i+1} generation returned no path")
                
                # Short delay between clips
                await asyncio.sleep(5)
                
            except asyncio.TimeoutError:
                logger.warning(f"Clip {i+1} generation timed out - continuing with next clip")
                continue
            except Exception as e:
                logger.error(f"Failed to generate clip {i+1}: {e}")
                continue
        
        # Ensure we have at least one clip (even if placeholder)
        if not clips:
            logger.warning("No AI clips generated - creating placeholder")
            placeholder = await self._create_placeholder_clip("Cute animals", "fallback_clip")
            if placeholder:
                clips.append(placeholder)
        
        return clips
    
    async def _generate_single_clip(self, prompt: str, clip_id: str) -> str:
        """Generate a single video clip using available services."""
        for service in self.services:
            if not service['enabled']:
                continue
                
            try:
                clip_path = await self._call_service(service['name'], prompt, clip_id)
                if clip_path:
                    return clip_path
            except Exception as e:
                logger.warning(f"Service {service['name']} failed: {e}")
                continue
        
        # If all services fail, create a placeholder
        return await self._create_placeholder_clip(prompt, clip_id)
    
    async def _call_service(self, service_name: str, prompt: str, clip_id: str) -> str:
        """Call specific video generation service."""
        if service_name == 'runwayml':
            return await self._generate_runwayml(prompt, clip_id)
        elif service_name == 'pika':
            return await self._generate_pika(prompt, clip_id)
        elif service_name == 'stable_video':
            return await self._generate_stable_video(prompt, clip_id)
        elif service_name == 'luma':
            return await self._generate_luma(prompt, clip_id)
        else:
            raise ValueError(f"Unknown service: {service_name}")
    
    async def _generate_runwayml(self, prompt: str, clip_id: str) -> str:
        """Generate video using RunwayML API - Text to Image to Video pipeline."""
        api_key = self.config.get('runwayml_api_key')
        
        logger.info(f"RunwayML _generate_runwayml called with prompt: {prompt}, clip_id: {clip_id}")
        
        try:
            async with aiohttp.ClientSession() as session:
                # Step 1: Generate image from text first
                logger.info(f"RunwayML: Generating image from prompt: {prompt}")
                
                async with session.post(
                    'https://api.dev.runwayml.com/v1/text_to_image',
                    headers={
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json',
                        'X-Runway-Version': '2024-11-06'
                    },
                    json={
                        'model': 'gen4_image',
                        'promptText': prompt,
                        'ratio': '1280:720'  # Supported Gen-4 landscape ratio
                    }
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"RunwayML text-to-image error: {response.status} - {error_text}")
                    
                    try:
                        image_result = await response.json()
                    except Exception as e:
                        error_text = await response.text()
                        raise Exception(f"RunwayML text-to-image JSON parse error: {error_text}")
                    
                    if not isinstance(image_result, dict) or 'id' not in image_result:
                        raise Exception(f"RunwayML text-to-image invalid response: {image_result}")
                    
                    image_task_id = image_result['id']
                
                # Poll for image completion with shorter timeout
                image_url = None
                max_image_polls = self.config.get('max_image_polls', 12)  # 1 minute max
                poll_interval = self.config.get('poll_interval', 5)
                
                for poll_count in range(max_image_polls):
                    await asyncio.sleep(poll_interval)
                    logger.info(f"RunwayML: Image polling {poll_count+1}/{max_image_polls}")
                
                    async with session.get(
                        f'https://api.dev.runwayml.com/v1/tasks/{image_task_id}',
                        headers={
                            'Authorization': f'Bearer {api_key}',
                            'X-Runway-Version': '2024-11-06'
                        }
                    ) as response:
                        try:
                            result = await response.json()
                        except Exception as e:
                            # If JSON parsing fails, get text and skip this iteration
                            error_text = await response.text()
                            logger.warning(f"RunwayML polling error: {error_text}")
                            continue
                    
                    if isinstance(result, dict) and result.get('status') == 'SUCCEEDED':
                        output = result.get('output', [])
                        if output and len(output) > 0:
                            # Handle both formats: string URL or dict with 'url' key
                            if isinstance(output[0], str):
                                image_url = output[0]  # Direct URL string
                            elif isinstance(output[0], dict):
                                image_url = output[0].get('url')  # URL in dict
                            else:
                                image_url = None
                                
                            if image_url:
                                logger.info(f"RunwayML: Image generated: {image_url}")
                                break
                    elif isinstance(result, dict) and result.get('status') == 'FAILED':
                        raise Exception("RunwayML image generation failed")
            
                if not image_url:
                    logger.warning("RunwayML image generation timeout - falling back to placeholder")
                    raise Exception("RunwayML image generation timeout")
                
                # Step 2: Generate video from image
                logger.info(f"RunwayML: Generating video from image")
                
                async with session.post(
                    'https://api.dev.runwayml.com/v1/image_to_video',
                    headers={
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json',
                        'X-Runway-Version': '2024-11-06'
                    },
                    json={
                        'model': 'gen4_turbo',
                        'promptImage': image_url,
                        'duration': 5,  # 5 seconds
                        'ratio': '1280:720'  # Supported Gen-4 landscape ratio
                    }
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"RunwayML image-to-video error: {response.status} - {error_text}")
                    
                    try:
                        result = await response.json()
                    except Exception as e:
                        error_text = await response.text()
                        raise Exception(f"RunwayML image-to-video JSON parse error: {error_text}")
                    
                    if not isinstance(result, dict) or 'id' not in result:
                        raise Exception(f"RunwayML image-to-video invalid response: {result}")
                    
                    task_id = result['id']
                
                # Poll for video completion with shorter timeout
                max_video_polls = self.config.get('max_video_polls', 24)  # 2 minutes max  
                
                for poll_count in range(max_video_polls):
                    await asyncio.sleep(poll_interval)
                    logger.info(f"RunwayML: Video polling {poll_count+1}/{max_video_polls}")
                
                    async with session.get(
                        f'https://api.dev.runwayml.com/v1/tasks/{task_id}',
                        headers={
                            'Authorization': f'Bearer {api_key}',
                            'X-Runway-Version': '2024-11-06'
                        }
                    ) as response:
                        try:
                            result = await response.json()
                        except Exception as e:
                            # If JSON parsing fails, get text and skip this iteration
                            error_text = await response.text()
                            logger.warning(f"RunwayML video polling error: {error_text}")
                            continue
                        
                        if isinstance(result, dict) and result.get('status') == 'SUCCEEDED':
                            # Handle response format - output might be an array
                            output = result.get('output', [])
                            if output and len(output) > 0:
                                # Handle both formats: string URL or dict with 'url' key
                                if isinstance(output[0], str):
                                    video_url = output[0]  # Direct URL string
                                elif isinstance(output[0], dict):
                                    video_url = output[0].get('url')  # URL in dict
                                else:
                                    video_url = None
                                    
                                if video_url:
                                    logger.info(f"RunwayML: Video generated: {video_url}")
                                    return await self._download_video(video_url, f"{clip_id}_runway.mp4")
                            raise Exception("RunwayML: No video URL in successful response")
                        elif isinstance(result, dict) and result.get('status') == 'FAILED':
                            error_msg = result.get('failure_reason', 'Unknown error')
                            raise Exception(f"RunwayML video generation failed: {error_msg}")
                
                logger.warning("RunwayML video generation timeout - falling back to placeholder")
                raise Exception("RunwayML video generation timeout")
        
        except Exception as e:
            logger.error(f"RunwayML error in _generate_runwayml: {e}")
            import traceback
            logger.error(f"RunwayML traceback: {traceback.format_exc()}")
            raise
    
    async def _generate_pika(self, prompt: str, clip_id: str) -> str:
        """Generate video using Pika Labs API."""
        # Pika Labs API implementation
        # Note: This is a placeholder - actual implementation depends on Pika's API
        api_key = self.config.get('pika_api_key')
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                'https://api.pika.art/generate',
                headers={
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                },
                json={
                    'prompt': prompt,
                    'duration': 3,
                    'aspect_ratio': '16:9'
                }
            ) as response:
                if response.status != 200:
                    raise Exception(f"Pika API error: {response.status}")
                
                result = await response.json()
                video_url = result.get('video_url')
                
                if video_url:
                    return await self._download_video(video_url, f"{clip_id}_pika.mp4")
                else:
                    raise Exception("No video URL returned from Pika")
    
    async def _generate_stable_video(self, prompt: str, clip_id: str) -> str:
        """Generate video using Stability AI Video API."""
        api_key = self.config.get('stability_api_key')
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                'https://api.stability.ai/v2alpha/generation/image-to-video',
                headers={
                    'Authorization': f'Bearer {api_key}',
                    'Content-Type': 'application/json'
                },
                json={
                    'image': None,  # Text-to-video
                    'seed': 0,
                    'cfg_scale': 1.8,
                    'motion_bucket_id': 127
                }
            ) as response:
                if response.status != 200:
                    raise Exception(f"Stability API error: {response.status}")
                
                # Handle Stability's response format
                video_data = await response.read()
                clip_path = self.output_dir / f"{clip_id}_stable.mp4"
                
                with open(clip_path, 'wb') as f:
                    f.write(video_data)
                
                return str(clip_path)
    
    async def _generate_luma(self, prompt: str, clip_id: str) -> str:
        """Generate video using Luma Dream Machine API."""
        # Placeholder for Luma implementation
        api_key = self.config.get('luma_api_key')
        
        # This would be implemented based on Luma's actual API
        raise NotImplementedError("Luma integration pending API availability")
    
    async def _download_video(self, url: str, filename: str) -> str:
        """Download video from URL."""
        clip_path = self.output_dir / filename
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    with open(clip_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            f.write(chunk)
                    return str(clip_path)
                else:
                    raise Exception(f"Failed to download video: {response.status}")
    
    async def _create_placeholder_clip(self, prompt: str, clip_id: str) -> str:
        """Create a placeholder video when all services fail."""
        clip_path = self.output_dir / f"{clip_id}_placeholder.mp4"
        
        # Use ffmpeg to create a simple colored video with text overlay
        import subprocess
        
        # Escape text for ffmpeg and limit length
        safe_text = prompt.replace('"', "'").replace(':', ' ').replace('\\', ' ')[:30]
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', 'color=c=lightblue:size=1920x1080:duration=4',
            '-vf', f'drawtext=text=\'{safe_text}\':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=(h-text_h)/2',
            '-c:v', 'libx264',
            '-r', '30',
            str(clip_path)
        ]
        
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            logger.info(f"Created placeholder clip: {clip_path}")
            return str(clip_path)
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to create placeholder: {e}")
            raise
    
    def cleanup_temp_files(self):
        """Clean up temporary video files."""
        for file in self.output_dir.glob("*.mp4"):
            try:
                file.unlink()
            except Exception as e:
                logger.warning(f"Failed to delete {file}: {e}")