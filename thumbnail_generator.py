"""
Thumbnail Generator
Creates engaging thumbnails for cute animal videos using AI and image editing.
"""

import asyncio
import aiohttp
import aiofiles
from pathlib import Path
from typing import Optional, Dict, Any
import logging
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import io
import base64

logger = logging.getLogger(__name__)

class ThumbnailGenerator:
    def __init__(self, config):
        self.config = config
        self.output_dir = Path("thumbnails")
        self.output_dir.mkdir(exist_ok=True)
        
        # Thumbnail settings
        self.thumbnail_settings = {
            'size': (1280, 720),  # YouTube standard
            'vertical_size': (1080, 1920),  # Shorts format
            'quality': 95,
            'format': 'JPEG'
        }
        
        # Design elements
        self.color_schemes = [
            {'bg': '#FF6B6B', 'text': '#FFFFFF', 'accent': '#FFE66D'},  # Warm red
            {'bg': '#4ECDC4', 'text': '#FFFFFF', 'accent': '#FFE66D'},  # Teal
            {'bg': '#45B7D1', 'text': '#FFFFFF', 'accent': '#96CEB4'},  # Blue
            {'bg': '#FFA07A', 'text': '#FFFFFF', 'accent': '#98D8C8'},  # Salmon
            {'bg': '#F7DC6F', 'text': '#2C3E50', 'accent': '#E74C3C'},  # Yellow
        ]
    
    async def create_thumbnail(self, video_path: str, animal: str, hook: str) -> str:
        """Create an engaging thumbnail for the video."""
        timestamp = self._get_timestamp()
        thumbnail_path = self.output_dir / f"thumb_{animal.replace(' ', '_')}_{timestamp}.jpg"
        
        try:
            # Method 1: Try AI-generated thumbnail
            if self.config.get('openai_api_key'):
                ai_thumbnail = await self._generate_ai_thumbnail(animal, hook)
                if ai_thumbnail:
                    enhanced = await self._enhance_thumbnail(ai_thumbnail, hook, animal)
                    await self._save_image(enhanced, thumbnail_path)
                    return str(thumbnail_path)
            
            # Method 2: Extract frame from video and enhance
            video_frame = await self._extract_video_frame(video_path)
            if video_frame:
                enhanced = await self._enhance_thumbnail(video_frame, hook, animal)
                await self._save_image(enhanced, thumbnail_path)
                return str(thumbnail_path)
            
            # Method 3: Create designed thumbnail with text only
            designed_thumbnail = await self._create_designed_thumbnail(animal, hook)
            await self._save_image(designed_thumbnail, thumbnail_path)
            return str(thumbnail_path)
            
        except Exception as e:
            logger.error(f"Thumbnail generation failed: {e}")
            # Fallback to simple text thumbnail
            fallback = await self._create_fallback_thumbnail(animal)
            await self._save_image(fallback, thumbnail_path)
            return str(thumbnail_path)
    
    async def _generate_ai_thumbnail(self, animal: str, hook: str) -> Optional[Image.Image]:
        """Generate thumbnail using DALL-E or similar AI image generation."""
        try:
            from openai import AsyncOpenAI
            
            client = AsyncOpenAI(api_key=self.config.get('openai_api_key'))
            
            prompt = f"""
            Create a cute, eye-catching YouTube thumbnail featuring {animal}.
            Style: Bright, colorful, family-friendly, high contrast.
            Elements: Adorable {animal} as main focus, warm lighting, happy expression.
            Background: Simple, not cluttered, complementary colors.
            Quality: High resolution, sharp, professional.
            Mood: Joyful, heartwarming, makes viewers want to click.
            Text space: Leave room for text overlay on left or right side.
            """
            
            response = await client.images.generate(
                model="dall-e-3",
                prompt=prompt,
                size="1792x1024",  # Close to thumbnail ratio
                quality="hd",
                n=1
            )
            
            # Download the generated image
            image_url = response.data[0].url
            async with aiohttp.ClientSession() as session:
                async with session.get(image_url) as response:
                    if response.status == 200:
                        image_data = await response.read()
                        return Image.open(io.BytesIO(image_data))
            
        except Exception as e:
            logger.warning(f"AI thumbnail generation failed: {e}")
            return None
    
    async def _extract_video_frame(self, video_path: str) -> Optional[Image.Image]:
        """Extract a frame from the video to use as thumbnail base."""
        if not Path(video_path).exists():
            return None
        
        frame_path = self.output_dir / "temp_frame.jpg"
        
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', video_path,
                '-ss', '2',  # 2 seconds into video
                '-vframes', '1',
                '-q:v', '2',  # High quality
                str(frame_path)
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            
            if frame_path.exists():
                image = Image.open(frame_path)
                frame_path.unlink()  # Clean up temp file
                return image
                
        except Exception as e:
            logger.warning(f"Frame extraction failed: {e}")
            
        return None
    
    async def _enhance_thumbnail(self, base_image: Image.Image, hook: str, animal: str) -> Image.Image:
        """Enhance base image with text, effects, and design elements."""
        # Resize to thumbnail dimensions
        img = base_image.resize(self.thumbnail_settings['size'], Image.Resampling.LANCZOS)
        
        # Enhance colors and contrast
        enhancer = ImageEnhance.Color(img)
        img = enhancer.enhance(1.3)  # Boost saturation
        
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.2)  # Boost contrast
        
        # Add text overlay
        img = await self._add_text_overlay(img, hook, animal)
        
        # Add design elements
        img = await self._add_design_elements(img)
        
        return img
    
    async def _add_text_overlay(self, img: Image.Image, hook: str, animal: str) -> Image.Image:
        """Add text overlay to thumbnail."""
        draw = ImageDraw.Draw(img)
        width, height = img.size
        
        # Choose color scheme
        import random
        colors = random.choice(self.color_schemes)
        
        try:
            # Try to load custom font
            title_font = ImageFont.truetype("arial.ttf", 72)
            subtitle_font = ImageFont.truetype("arial.ttf", 48)
        except:
            # Fallback to default font
            title_font = ImageFont.load_default()
            subtitle_font = ImageFont.load_default()
        
        # Prepare text
        main_text = hook[:30] + "..." if len(hook) > 30 else hook
        animal_text = f"#{animal.upper()}"
        
        # Create semi-transparent background for text
        overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        
        # Main text background
        text_bbox = draw.textbbox((0, 0), main_text, font=title_font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        
        text_x = 20
        text_y = height - text_height - 60
        
        # Draw text background
        overlay_draw.rectangle(
            [text_x - 10, text_y - 10, text_x + text_width + 10, text_y + text_height + 10],
            fill=(0, 0, 0, 180)
        )
        
        # Animal tag background
        tag_bbox = draw.textbbox((0, 0), animal_text, font=subtitle_font)
        tag_width = tag_bbox[2] - tag_bbox[0]
        tag_height = tag_bbox[3] - tag_bbox[1]
        
        tag_x = width - tag_width - 20
        tag_y = 20
        
        overlay_draw.rectangle(
            [tag_x - 10, tag_y - 10, tag_x + tag_width + 10, tag_y + tag_height + 10],
            fill=tuple(int(colors['accent'][i:i+2], 16) for i in (1, 3, 5)) + (200,)
        )
        
        # Composite overlay
        img = Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')
        draw = ImageDraw.Draw(img)
        
        # Draw text
        draw.text((text_x, text_y), main_text, fill=colors['text'], font=title_font)
        draw.text((tag_x, tag_y), animal_text, fill=colors['text'], font=subtitle_font)
        
        return img
    
    async def _add_design_elements(self, img: Image.Image) -> Image.Image:
        """Add decorative design elements."""
        draw = ImageDraw.Draw(img)
        width, height = img.size
        
        # Add corner decorations (small circles or stars)
        import random
        colors = random.choice(self.color_schemes)
        accent_color = colors['accent']
        
        # Convert hex to RGB
        accent_rgb = tuple(int(accent_color[i:i+2], 16) for i in (1, 3, 5))
        
        # Top left corner decoration
        for i in range(3):
            x = 15 + i * 25
            y = 15 + i * 15
            draw.ellipse([x, y, x + 20, y + 20], fill=accent_rgb)
        
        # Add subtle border
        border_color = tuple(int(colors['bg'][i:i+2], 16) for i in (1, 3, 5))
        draw.rectangle([0, 0, width-1, height-1], outline=border_color, width=5)
        
        return img
    
    async def _create_designed_thumbnail(self, animal: str, hook: str) -> Image.Image:
        """Create thumbnail from scratch with design elements."""
        import random
        colors = random.choice(self.color_schemes)
        
        # Create base image with gradient background
        img = Image.new('RGB', self.thumbnail_settings['size'], colors['bg'])
        draw = ImageDraw.Draw(img)
        width, height = img.size
        
        # Create gradient effect
        for y in range(height):
            alpha = y / height
            r = int(int(colors['bg'][1:3], 16) * (1 - alpha) + int(colors['accent'][1:3], 16) * alpha)
            g = int(int(colors['bg'][3:5], 16) * (1 - alpha) + int(colors['accent'][3:5], 16) * alpha)
            b = int(int(colors['bg'][5:7], 16) * (1 - alpha) + int(colors['accent'][5:7], 16) * alpha)
            draw.line([(0, y), (width, y)], fill=(r, g, b))
        
        # Add text
        try:
            title_font = ImageFont.truetype("arial.ttf", 80)
            subtitle_font = ImageFont.truetype("arial.ttf", 50)
        except:
            title_font = ImageFont.load_default()
            subtitle_font = ImageFont.load_default()
        
        # Center the animal name
        animal_text = animal.upper()
        bbox = draw.textbbox((0, 0), animal_text, font=title_font)
        text_width = bbox[2] - bbox[0]
        text_x = (width - text_width) // 2
        text_y = height // 3
        
        # Draw text with shadow effect
        shadow_offset = 4
        draw.text((text_x + shadow_offset, text_y + shadow_offset), animal_text, 
                 fill=(0, 0, 0, 128), font=title_font)
        draw.text((text_x, text_y), animal_text, fill=colors['text'], font=title_font)
        
        # Add hook text
        hook_text = hook[:40] + "..." if len(hook) > 40 else hook
        bbox = draw.textbbox((0, 0), hook_text, font=subtitle_font)
        hook_width = bbox[2] - bbox[0]
        hook_x = (width - hook_width) // 2
        hook_y = text_y + 100
        
        draw.text((hook_x + 2, hook_y + 2), hook_text, fill=(0, 0, 0, 128), font=subtitle_font)
        draw.text((hook_x, hook_y), hook_text, fill=colors['text'], font=subtitle_font)
        
        return img
    
    async def _create_fallback_thumbnail(self, animal: str) -> Image.Image:
        """Create simple fallback thumbnail."""
        img = Image.new('RGB', self.thumbnail_settings['size'], '#FF6B6B')
        draw = ImageDraw.Draw(img)
        width, height = img.size
        
        try:
            font = ImageFont.truetype("arial.ttf", 100)
        except:
            font = ImageFont.load_default()
        
        text = f"CUTE {animal.upper()}"
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        text_x = (width - text_width) // 2
        text_y = (height - text_height) // 2
        
        draw.text((text_x, text_y), text, fill='white', font=font)
        
        return img
    
    async def _save_image(self, img: Image.Image, path: Path):
        """Save image to file."""
        img.save(path, format=self.thumbnail_settings['format'], 
                quality=self.thumbnail_settings['quality'], optimize=True)
    
    def _get_timestamp(self) -> str:
        """Get current timestamp for file naming."""
        from datetime import datetime
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    
    async def create_multiple_variants(self, video_path: str, animal: str, hook: str, count: int = 3) -> list[str]:
        """Create multiple thumbnail variants for A/B testing."""
        thumbnails = []
        
        for i in range(count):
            try:
                thumbnail = await self.create_thumbnail(video_path, animal, f"{hook} - Variant {i+1}")
                thumbnails.append(thumbnail)
            except Exception as e:
                logger.warning(f"Failed to create thumbnail variant {i+1}: {e}")
        
        return thumbnails