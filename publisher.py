"""
Publisher and Scheduling System
Handles automated publishing to various social media platforms.
"""

import asyncio
import aiohttp
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import json

logger = logging.getLogger(__name__)

class Publisher:
    def __init__(self, config):
        self.config = config
        self.upload_dir = Path("uploads")
        self.upload_dir.mkdir(exist_ok=True)
        
        # Platform configurations
        self.platforms = {
            'youtube_shorts': {
                'enabled': bool(config.get('youtube_api_key')),
                'api_endpoint': 'https://www.googleapis.com/upload/youtube/v3/videos',
                'max_size_mb': 256,
                'supported_formats': ['.mp4', '.mov', '.avi'],
                'optimal_resolution': '1080x1920'
            },
            'tiktok': {
                'enabled': bool(config.get('tiktok_api_key')),
                'api_endpoint': 'https://open-api.tiktok.com/share/video/upload/',
                'max_size_mb': 500,
                'supported_formats': ['.mp4', '.mov'],
                'optimal_resolution': '1080x1920'
            },
            'instagram_reels': {
                'enabled': bool(config.get('instagram_api_key')),
                'api_endpoint': 'https://graph.facebook.com/v18.0/me/media',
                'max_size_mb': 100,
                'supported_formats': ['.mp4'],
                'optimal_resolution': '1080x1920'
            },
            'facebook_reels': {
                'enabled': bool(config.get('facebook_api_key')),
                'api_endpoint': 'https://graph.facebook.com/v18.0/me/videos',
                'max_size_mb': 4000,
                'supported_formats': ['.mp4', '.mov'],
                'optimal_resolution': '1080x1920'
            }
        }
    
    async def publish_to_platforms(self, video_data: Dict[str, Any], 
                                 platforms: List[str] = None) -> Dict[str, Any]:
        """Publish video to specified platforms."""
        if not platforms:
            platforms = [p for p, config in self.platforms.items() if config['enabled']]
        
        results = {}
        
        for platform in platforms:
            if platform not in self.platforms:
                logger.warning(f"Unknown platform: {platform}")
                continue
            
            if not self.platforms[platform]['enabled']:
                logger.warning(f"Platform {platform} not configured")
                continue
            
            try:
                result = await self._publish_to_platform(video_data, platform)
                results[platform] = result
                logger.info(f"Successfully published to {platform}: {result.get('url', 'No URL')}")
                
                # Add delay between platform uploads
                await asyncio.sleep(30)
                
            except Exception as e:
                logger.error(f"Failed to publish to {platform}: {e}")
                results[platform] = {'error': str(e)}
        
        return results
    
    async def _publish_to_platform(self, video_data: Dict[str, Any], platform: str) -> Dict[str, Any]:
        """Publish to a specific platform."""
        if platform == 'youtube_shorts':
            return await self._publish_youtube_shorts(video_data)
        elif platform == 'tiktok':
            return await self._publish_tiktok(video_data)
        elif platform == 'instagram_reels':
            return await self._publish_instagram_reels(video_data)
        elif platform == 'facebook_reels':
            return await self._publish_facebook_reels(video_data)
        else:
            raise ValueError(f"Unsupported platform: {platform}")
    
    async def _publish_youtube_shorts(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Publish to YouTube Shorts."""
        api_key = self.config.get('youtube_api_key')
        
        # Prepare metadata
        title = video_data['content']['title'][:100]  # YouTube title limit
        description = self._create_youtube_description(video_data)
        tags = video_data['content']['hashtags'][:10]  # YouTube allows up to 500 chars for tags
        
        # Upload video
        video_file = video_data['video_path']
        thumbnail_file = video_data.get('thumbnail_path')
        
        # Step 1: Upload video
        async with aiohttp.ClientSession() as session:
            # Prepare video metadata
            metadata = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': [tag.replace('#', '') for tag in tags],
                    'categoryId': '15',  # Pets & Animals
                    'defaultLanguage': 'en'
                },
                'status': {
                    'privacyStatus': 'public',
                    'selfDeclaredMadeForKids': False
                }
            }
            
            # Upload video file
            with open(video_file, 'rb') as f:
                video_content = f.read()
            
            upload_url = f"https://www.googleapis.com/upload/youtube/v3/videos?uploadType=multipart&part=snippet,status&key={api_key}"
            
            # Create multipart form data
            boundary = "----boundary123456"
            body = (
                f"--{boundary}\r\n"
                f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
                f"{json.dumps(metadata)}\r\n"
                f"--{boundary}\r\n"
                f"Content-Type: video/mp4\r\n\r\n"
            ).encode('utf-8') + video_content + f"\r\n--{boundary}--\r\n".encode('utf-8')
            
            headers = {
                'Authorization': f'Bearer {self.config.get("youtube_access_token")}',
                'Content-Type': f'multipart/related; boundary={boundary}'
            }
            
            async with session.post(upload_url, data=body, headers=headers) as response:
                if response.status == 200:
                    result = await response.json()
                    video_id = result['id']
                    
                    # Step 2: Upload thumbnail if available
                    if thumbnail_file and Path(thumbnail_file).exists():
                        await self._upload_youtube_thumbnail(video_id, thumbnail_file, session)
                    
                    return {
                        'platform': 'youtube_shorts',
                        'video_id': video_id,
                        'url': f'https://youtube.com/shorts/{video_id}',
                        'status': 'published'
                    }
                else:
                    error_text = await response.text()
                    raise Exception(f"YouTube upload failed: {response.status} - {error_text}")
    
    async def _upload_youtube_thumbnail(self, video_id: str, thumbnail_path: str, session: aiohttp.ClientSession):
        """Upload thumbnail to YouTube video."""
        api_key = self.config.get('youtube_api_key')
        
        with open(thumbnail_path, 'rb') as f:
            thumbnail_data = f.read()
        
        url = f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&key={api_key}"
        
        headers = {
            'Authorization': f'Bearer {self.config.get("youtube_access_token")}',
            'Content-Type': 'image/jpeg'
        }
        
        async with session.post(url, data=thumbnail_data, headers=headers) as response:
            if response.status == 200:
                logger.info(f"Thumbnail uploaded for video {video_id}")
            else:
                logger.warning(f"Failed to upload thumbnail: {response.status}")
    
    async def _publish_tiktok(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Publish to TikTok."""
        # Note: TikTok API implementation depends on their current API structure
        api_key = self.config.get('tiktok_api_key')
        
        caption = self._create_tiktok_caption(video_data)
        video_file = video_data['video_path']
        
        # This is a simplified implementation - actual TikTok API may differ
        async with aiohttp.ClientSession() as session:
            with open(video_file, 'rb') as f:
                video_content = f.read()
            
            data = aiohttp.FormData()
            data.add_field('video', video_content, filename='video.mp4', content_type='video/mp4')
            data.add_field('description', caption)
            data.add_field('privacy_level', 'PUBLIC_TO_EVERYONE')
            
            headers = {
                'Authorization': f'Bearer {api_key}'
            }
            
            async with session.post(
                'https://open-api.tiktok.com/share/video/upload/',
                data=data,
                headers=headers
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    return {
                        'platform': 'tiktok',
                        'video_id': result.get('share_id'),
                        'url': result.get('share_url', ''),
                        'status': 'published'
                    }
                else:
                    error_text = await response.text()
                    raise Exception(f"TikTok upload failed: {response.status} - {error_text}")
    
    async def _publish_instagram_reels(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Publish to Instagram Reels via Facebook Graph API."""
        access_token = self.config.get('instagram_api_key')
        ig_user_id = self.config.get('instagram_user_id')
        
        caption = self._create_instagram_caption(video_data)
        video_file = video_data['video_path']
        
        async with aiohttp.ClientSession() as session:
            # Step 1: Create media container
            container_url = f"https://graph.facebook.com/v18.0/{ig_user_id}/media"
            
            container_data = {
                'media_type': 'REELS',
                'video_url': await self._upload_to_temp_host(video_file),  # Need to host file temporarily
                'caption': caption,
                'access_token': access_token
            }
            
            async with session.post(container_url, data=container_data) as response:
                if response.status == 200:
                    container_result = await response.json()
                    creation_id = container_result['id']
                    
                    # Step 2: Publish the media
                    publish_url = f"https://graph.facebook.com/v18.0/{ig_user_id}/media_publish"
                    publish_data = {
                        'creation_id': creation_id,
                        'access_token': access_token
                    }
                    
                    # Wait a bit for processing
                    await asyncio.sleep(10)
                    
                    async with session.post(publish_url, data=publish_data) as pub_response:
                        if pub_response.status == 200:
                            publish_result = await pub_response.json()
                            return {
                                'platform': 'instagram_reels',
                                'media_id': publish_result['id'],
                                'url': f"https://www.instagram.com/reel/{publish_result['id']}/",
                                'status': 'published'
                            }
                        else:
                            error_text = await pub_response.text()
                            raise Exception(f"Instagram publish failed: {pub_response.status} - {error_text}")
                else:
                    error_text = await response.text()
                    raise Exception(f"Instagram container creation failed: {response.status} - {error_text}")
    
    async def _publish_facebook_reels(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Publish to Facebook Reels."""
        access_token = self.config.get('facebook_api_key')
        page_id = self.config.get('facebook_page_id')
        
        description = self._create_facebook_description(video_data)
        video_file = video_data['video_path']
        
        async with aiohttp.ClientSession() as session:
            with open(video_file, 'rb') as f:
                video_content = f.read()
            
            # Upload video
            upload_url = f"https://graph.facebook.com/v18.0/{page_id}/videos"
            
            data = aiohttp.FormData()
            data.add_field('source', video_content, filename='video.mp4', content_type='video/mp4')
            data.add_field('description', description)
            data.add_field('published', 'true')
            data.add_field('access_token', access_token)
            
            async with session.post(upload_url, data=data) as response:
                if response.status == 200:
                    result = await response.json()
                    return {
                        'platform': 'facebook_reels',
                        'video_id': result['id'],
                        'url': f"https://www.facebook.com/watch/?v={result['id']}",
                        'status': 'published'
                    }
                else:
                    error_text = await response.text()
                    raise Exception(f"Facebook upload failed: {response.status} - {error_text}")
    
    def _create_youtube_description(self, video_data: Dict[str, Any]) -> str:
        """Create YouTube video description."""
        content = video_data['content']
        
        description = f"""
{content['hook']}

Did you know these amazing facts about {content['animal']}?
{chr(10).join(f"• {fact}" for fact in content['facts'])}

Enjoy this wholesome content about our adorable animal friends! 🐾

{' '.join(content['hashtags'])}

#Shorts #Animals #Cute #Wholesome #Nature #Wildlife #Pets #Adorable #Viral #FYP
""".strip()
        
        return description[:5000]  # YouTube description limit
    
    def _create_tiktok_caption(self, video_data: Dict[str, Any]) -> str:
        """Create TikTok caption."""
        content = video_data['content']
        
        caption = f"""
{content['hook']} 🥺

{content['facts'][0]} 

{' '.join(content['hashtags'][:10])} #fyp #viral #cute #animals #wholesome
""".strip()
        
        return caption[:2200]  # TikTok caption limit
    
    def _create_instagram_caption(self, video_data: Dict[str, Any]) -> str:
        """Create Instagram caption."""
        content = video_data['content']
        
        caption = f"""
{content['hook']} 💕

{chr(10).join(content['facts'])}

Tag someone who loves {content['animal']}! 👇

{' '.join(content['hashtags'])}
""".strip()
        
        return caption[:2200]  # Instagram caption limit
    
    def _create_facebook_description(self, video_data: Dict[str, Any]) -> str:
        """Create Facebook video description."""
        content = video_data['content']
        
        description = f"""
{content['hook']}

{chr(10).join(content['facts'])}

Share this wholesome content with your friends! 

{' '.join(content['hashtags'])}
""".strip()
        
        return description[:63206]  # Facebook description limit
    
    async def _upload_to_temp_host(self, file_path: str) -> str:
        """Upload file to temporary hosting service for Instagram."""
        # This would need to be implemented with a file hosting service
        # For now, return a placeholder URL
        logger.warning("Temporary file hosting not implemented - using placeholder")
        return "https://example.com/temp_video.mp4"
    
    async def schedule_video(self, video_data: Dict[str, Any], 
                           platforms: List[str], 
                           publish_time: datetime) -> Dict[str, Any]:
        """Schedule video for future publishing."""
        # This would integrate with a task scheduler like Celery or APScheduler
        logger.info(f"Video scheduled for {publish_time} on platforms: {platforms}")
        
        # For now, just store the schedule info
        schedule_data = {
            'video_data': video_data,
            'platforms': platforms,
            'publish_time': publish_time.isoformat(),
            'status': 'scheduled'
        }
        
        schedule_file = self.upload_dir / f"schedule_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(schedule_file, 'w') as f:
            json.dump(schedule_data, f, indent=2)
        
        return schedule_data
    
    async def get_upload_status(self, platform: str, video_id: str) -> Dict[str, Any]:
        """Check upload status for a video."""
        # Implementation would depend on each platform's API
        logger.info(f"Checking status for {video_id} on {platform}")
        return {'status': 'published', 'views': 0, 'likes': 0}