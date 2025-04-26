"""
Video Editor and Assembly Pipeline
Combines AI-generated clips with narration to create final videos.
"""

import asyncio
import subprocess
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import json
import random

logger = logging.getLogger(__name__)

class VideoEditor:
    def __init__(self, config):
        self.config = config
        self.output_dir = Path("final_videos")
        self.output_dir.mkdir(exist_ok=True)
        
        # Video settings for shorts
        self.video_settings = {
            'resolution': '1080x1920',  # Vertical format for shorts
            'fps': 30,
            'bitrate': '2000k',
            'format': 'mp4',
            'codec': 'libx264'
        }
        
        # Transition effects
        self.transitions = [
            'fade', 'dissolve', 'wipeleft', 'wiperight', 'slideup', 'slidedown'
        ]
    
    async def assemble_video(self, video_clips: List[str], audio_file: str, content: Dict[str, Any]) -> str:
        """Assemble final video from clips and audio."""
        video_id = f"final_{content['animal'].replace(' ', '_')}_{self._get_timestamp()}"
        output_path = self.output_dir / f"{video_id}.mp4"
        
        try:
            # Step 1: Prepare clips (resize, standardize)
            prepared_clips = await self._prepare_clips(video_clips)
            
            # Step 2: Get audio duration to determine video length
            audio_duration = await self._get_audio_duration(audio_file)
            
            # Step 3: Create video timeline
            timeline = await self._create_timeline(prepared_clips, audio_duration)
            
            # Step 4: Apply transitions and effects
            edited_clips = await self._apply_effects(timeline, content)
            
            # Step 5: Combine with audio
            final_video = await self._combine_with_audio(edited_clips, audio_file, output_path)
            
            # Step 6: Add text overlays and captions
            captioned_video = await self._add_captions(final_video, content)
            
            # Step 7: Final optimization for social media
            optimized_video = await self._optimize_for_platforms(captioned_video)
            
            logger.info(f"Video assembly complete: {optimized_video}")
            return str(optimized_video)
            
        except Exception as e:
            logger.error(f"Video assembly failed: {e}")
            raise
    
    async def _prepare_clips(self, video_clips: List[str]) -> List[str]:
        """Prepare video clips - resize, format, standardize."""
        prepared = []
        
        for i, clip_path in enumerate(video_clips):
            if not Path(clip_path).exists():
                logger.warning(f"Clip not found: {clip_path}")
                continue
            
            prepared_path = self.output_dir / f"prepared_clip_{i}.mp4"
            
            # Parse resolution
            width, height = self.video_settings["resolution"].split('x')
            
            cmd = [
                'ffmpeg', '-y',
                '-i', clip_path,
                '-vf', f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}',
                '-r', str(self.video_settings['fps']),
                '-c:v', self.video_settings['codec'],
                '-b:v', self.video_settings['bitrate'],
                '-an',  # Remove audio from clips
                str(prepared_path)
            ]
            
            await self._run_ffmpeg(cmd)
            
            if prepared_path.exists():
                prepared.append(str(prepared_path))
            else:
                logger.warning(f"Failed to prepare clip {i}")
        
        return prepared
    
    async def _get_audio_duration(self, audio_file: str) -> float:
        """Get duration of audio file in seconds."""
        cmd = [
            'ffprobe', '-v', 'quiet', '-print_format', 'json',
            '-show_entries', 'format=duration',
            audio_file
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        try:
            data = json.loads(stdout.decode())
            return float(data['format']['duration'])
        except:
            logger.warning("Could not determine audio duration, using default")
            return 30.0  # Default 30 seconds
    
    async def _create_timeline(self, clips: List[str], target_duration: float) -> List[Dict[str, Any]]:
        """Create video timeline with clip timing."""
        if not clips:
            raise ValueError("No video clips available")
        
        # Calculate optimal clip durations
        clip_duration = target_duration / len(clips)
        timeline = []
        
        for i, clip_path in enumerate(clips):
            clip_info = {
                'path': clip_path,
                'start_time': i * clip_duration,
                'duration': clip_duration,
                'transition': random.choice(self.transitions) if i > 0 else None
            }
            timeline.append(clip_info)
        
        return timeline
    
    async def _apply_effects(self, timeline: List[Dict[str, Any]], content: Dict[str, Any]) -> str:
        """Apply visual effects and transitions."""
        effects_path = self.output_dir / "with_effects.mp4"
        
        # Build complex filter for ffmpeg
        filter_complex = []
        inputs = []
        
        for i, clip_info in enumerate(timeline):
            inputs.extend(['-i', clip_info['path']])
            
            # Scale and crop each input
            width, height = self.video_settings['resolution'].split('x')
            filter_complex.append(f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setpts=PTS-STARTPTS[v{i}]")
        
        # Create transitions between clips
        if len(timeline) > 1:
            # Simple concatenation with fade transitions
            concat_inputs = []
            for i in range(len(timeline)):
                if i == 0:
                    concat_inputs.append(f"[v{i}]")
                else:
                    # Add fade transition
                    filter_complex.append(f"[v{i}]fade=t=in:st=0:d=0.5[v{i}fade]")
                    concat_inputs.append(f"[v{i}fade]")
            
            filter_complex.append(f"{''.join(concat_inputs)}concat=n={len(timeline)}:v=1:a=0[outv]")
        else:
            filter_complex.append(f"[v0]copy[outv]")
        
        cmd = [
            'ffmpeg', '-y'
        ] + inputs + [
            '-filter_complex', ';'.join(filter_complex),
            '-map', '[outv]',
            '-r', str(self.video_settings['fps']),
            '-c:v', self.video_settings['codec'],
            str(effects_path)
        ]
        
        await self._run_ffmpeg(cmd)
        return str(effects_path)
    
    async def _combine_with_audio(self, video_path: str, audio_path: str, output_path: Path) -> str:
        """Combine video with narration audio."""
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-i', audio_path,
            '-c:v', 'copy',
            '-c:a', 'aac',
            '-b:a', '128k',
            '-shortest',  # End when shortest stream ends
            str(output_path)
        ]
        
        await self._run_ffmpeg(cmd)
        return str(output_path)
    
    async def _add_captions(self, video_path: str, content: Dict[str, Any]) -> str:
        """Add text overlays and captions."""
        captioned_path = Path(video_path).with_name(f"captioned_{Path(video_path).name}")
        
        # For now, skip captions to get the basic pipeline working
        # Just copy the file
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-c', 'copy',  # Copy without re-encoding
            str(captioned_path)
        ]
        
        await self._run_ffmpeg(cmd)
        return str(captioned_path)
    
    async def _optimize_for_platforms(self, video_path: str) -> str:
        """Final optimization for social media platforms."""
        optimized_path = Path(video_path).with_name(f"optimized_{Path(video_path).name}")
        
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-c:v', 'libx264',
            '-preset', 'medium',
            '-crf', '23',
            '-maxrate', '2000k',
            '-bufsize', '2000k',
            '-c:a', 'aac',
            '-b:a', '128k',
            '-ar', '44100',
            '-movflags', '+faststart',  # Optimize for streaming
            str(optimized_path)
        ]
        
        await self._run_ffmpeg(cmd)
        return str(optimized_path)
    
    async def _run_ffmpeg(self, cmd: List[str]):
        """Run ffmpeg command with error handling."""
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            error_msg = stderr.decode() if stderr else "Unknown ffmpeg error"
            logger.error(f"FFmpeg error: {error_msg}")
            raise subprocess.CalledProcessError(process.returncode, cmd, stderr)
    
    async def get_duration(self, video_path: str) -> float:
        """Get duration of video file."""
        cmd = [
            'ffprobe', '-v', 'quiet', '-print_format', 'json',
            '-show_entries', 'format=duration',
            video_path
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        try:
            data = json.loads(stdout.decode())
            return float(data['format']['duration'])
        except:
            return 0.0
    
    def _get_timestamp(self) -> str:
        """Get current timestamp for file naming."""
        from datetime import datetime
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    
    async def create_preview(self, video_path: str) -> str:
        """Create a preview/thumbnail from the video."""
        preview_path = Path(video_path).with_suffix('.jpg')
        
        cmd = [
            'ffmpeg', '-y',
            '-i', video_path,
            '-ss', '2',  # 2 seconds into the video
            '-vframes', '1',
            '-q:v', '2',  # High quality
            str(preview_path)
        ]
        
        await self._run_ffmpeg(cmd)
        return str(preview_path)
    
    def cleanup_temp_files(self):
        """Clean up temporary video files."""
        patterns = ['prepared_*.mp4', 'with_effects.mp4', 'captioned_*.mp4']
        
        for pattern in patterns:
            for file in self.output_dir.glob(pattern):
                try:
                    file.unlink()
                    logger.debug(f"Cleaned up: {file}")
                except Exception as e:
                    logger.warning(f"Failed to delete {file}: {e}")