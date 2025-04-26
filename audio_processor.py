"""
Audio Processor for Text-to-Speech Narration
Handles voice generation and audio processing for video narration.
"""

import asyncio
import aiofiles
import logging
from pathlib import Path
from typing import Optional, Dict, Any
import subprocess
import tempfile

logger = logging.getLogger(__name__)

class AudioProcessor:
    def __init__(self, config):
        self.config = config
        self.output_dir = Path("temp_audio")
        self.output_dir.mkdir(exist_ok=True)
        
        # Voice configurations
        self.voice_settings = {
            'openai': {
                'model': 'tts-1-hd',
                'voices': ['alloy', 'echo', 'fable', 'onyx', 'nova', 'shimmer'],
                'default_voice': 'nova'  # Warm, friendly voice good for cute content
            },
            'elevenlabs': {
                'voices': [],  # Will be populated from API
                'default_voice': None
            },
            'azure': {
                'voices': ['en-US-AriaNeural', 'en-US-JennyNeural'],
                'default_voice': 'en-US-AriaNeural'
            }
        }
    
    async def text_to_speech(self, script: str, voice_preference: str = None) -> str:
        """Convert script text to speech audio."""
        # Try services in order of preference
        services = ['openai', 'elevenlabs', 'azure']
        
        for service in services:
            try:
                if service == 'openai' and self.config.get('openai_api_key'):
                    return await self._openai_tts(script, voice_preference)
                elif service == 'elevenlabs' and self.config.get('elevenlabs_api_key'):
                    return await self._elevenlabs_tts(script, voice_preference)
                elif service == 'azure' and self.config.get('azure_speech_key'):
                    return await self._azure_tts(script, voice_preference)
            except Exception as e:
                logger.warning(f"TTS service {service} failed: {e}")
                continue
        
        # Fallback to system TTS if available
        return await self._system_tts(script)
    
    async def _openai_tts(self, script: str, voice: str = None) -> str:
        """Generate speech using OpenAI TTS."""
        from openai import AsyncOpenAI
        
        client = AsyncOpenAI(api_key=self.config.get('openai_api_key'))
        
        voice = voice or self.voice_settings['openai']['default_voice']
        if voice not in self.voice_settings['openai']['voices']:
            voice = self.voice_settings['openai']['default_voice']
        
        # Generate audio
        response = await client.audio.speech.create(
            model=self.voice_settings['openai']['model'],
            voice=voice,
            input=script,
            response_format='mp3',
            speed=1.0
        )
        
        # Save audio file
        audio_path = self.output_dir / f"narration_openai_{voice}.mp3"
        audio_content = response.content
        async with aiofiles.open(audio_path, 'wb') as f:
            await f.write(audio_content)
        
        # Convert to WAV for better editing compatibility
        wav_path = await self._convert_to_wav(audio_path)
        return str(wav_path)
    
    async def _elevenlabs_tts(self, script: str, voice: str = None) -> str:
        """Generate speech using ElevenLabs API."""
        import aiohttp
        
        api_key = self.config.get('elevenlabs_api_key')
        
        # Get available voices if not cached
        if not self.voice_settings['elevenlabs']['voices']:
            await self._fetch_elevenlabs_voices()
        
        voice_id = voice or self.voice_settings['elevenlabs']['default_voice']
        
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        
        headers = {
            'Accept': 'audio/mpeg',
            'Content-Type': 'application/json',
            'xi-api-key': api_key
        }
        
        data = {
            'text': script,
            'model_id': 'eleven_monolingual_v1',
            'voice_settings': {
                'stability': 0.5,
                'similarity_boost': 0.5
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, headers=headers) as response:
                if response.status == 200:
                    audio_path = self.output_dir / f"narration_elevenlabs.mp3"
                    async with aiofiles.open(audio_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            await f.write(chunk)
                    
                    wav_path = await self._convert_to_wav(audio_path)
                    return str(wav_path)
                else:
                    raise Exception(f"ElevenLabs API error: {response.status}")
    
    async def _azure_tts(self, script: str, voice: str = None) -> str:
        """Generate speech using Azure Cognitive Services."""
        import aiohttp
        
        subscription_key = self.config.get('azure_speech_key')
        region = self.config.get('azure_speech_region', 'eastus')
        
        voice = voice or self.voice_settings['azure']['default_voice']
        
        # Get access token
        token_url = f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issuetoken"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                token_url,
                headers={'Ocp-Apim-Subscription-Key': subscription_key}
            ) as response:
                access_token = await response.text()
            
            # Generate speech
            tts_url = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
            
            ssml = f"""
            <speak version='1.0' xml:lang='en-US'>
                <voice xml:lang='en-US' xml:gender='Female' name='{voice}'>
                    {script}
                </voice>
            </speak>
            """
            
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/ssml+xml',
                'X-Microsoft-OutputFormat': 'audio-16khz-128kbitrate-mono-mp3'
            }
            
            async with session.post(tts_url, data=ssml, headers=headers) as response:
                if response.status == 200:
                    audio_path = self.output_dir / f"narration_azure.mp3"
                    async with aiofiles.open(audio_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            await f.write(chunk)
                    
                    wav_path = await self._convert_to_wav(audio_path)
                    return str(wav_path)
                else:
                    raise Exception(f"Azure TTS error: {response.status}")
    
    async def _system_tts(self, script: str) -> str:
        """Fallback to system TTS (Windows SAPI)."""
        audio_path = self.output_dir / "narration_system.wav"
        
        # Create PowerShell script for Windows TTS
        ps_script = f'''
        Add-Type -AssemblyName System.Speech
        $speak = New-Object System.Speech.Synthesis.SpeechSynthesizer
        $speak.SetOutputToWaveFile("{audio_path}")
        $speak.Speak("{script}")
        $speak.Dispose()
        '''
        
        try:
            process = await asyncio.create_subprocess_exec(
                'powershell', '-Command', ps_script,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            
            if audio_path.exists():
                return str(audio_path)
            else:
                raise Exception("System TTS failed to generate audio")
                
        except Exception as e:
            logger.error(f"System TTS error: {e}")
            # Create a silent audio file as ultimate fallback
            return await self._create_silent_audio(5.0)  # 5 seconds
    
    async def _convert_to_wav(self, input_path: Path) -> Path:
        """Convert audio file to WAV format."""
        wav_path = input_path.with_suffix('.wav')
        
        cmd = [
            'ffmpeg', '-y',
            '-i', str(input_path),
            '-acodec', 'pcm_s16le',
            '-ar', '44100',
            '-ac', '2',
            str(wav_path)
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        await process.communicate()
        
        return wav_path
    
    async def _create_silent_audio(self, duration: float) -> str:
        """Create a silent audio file of specified duration."""
        audio_path = self.output_dir / "silent.wav"
        
        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', f'anullsrc=channel_layout=stereo:sample_rate=44100',
            '-t', str(duration),
            str(audio_path)
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        await process.communicate()
        
        return str(audio_path)
    
    async def _fetch_elevenlabs_voices(self):
        """Fetch available ElevenLabs voices."""
        import aiohttp
        
        api_key = self.config.get('elevenlabs_api_key')
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                'https://api.elevenlabs.io/v1/voices',
                headers={'xi-api-key': api_key}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    voices = [voice['voice_id'] for voice in data['voices']]
                    self.voice_settings['elevenlabs']['voices'] = voices
                    
                    # Set default to first available voice
                    if voices:
                        self.voice_settings['elevenlabs']['default_voice'] = voices[0]
    
    async def enhance_audio(self, audio_path: str) -> str:
        """Apply audio enhancements (normalize, noise reduction, etc.)."""
        enhanced_path = Path(audio_path).with_name(f"enhanced_{Path(audio_path).name}")
        
        cmd = [
            'ffmpeg', '-y',
            '-i', audio_path,
            '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11,highpass=f=80,lowpass=f=10000',
            '-ar', '44100',
            str(enhanced_path)
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            
            return str(enhanced_path)
        except Exception as e:
            logger.warning(f"Audio enhancement failed: {e}")
            return audio_path  # Return original if enhancement fails
    
    def cleanup_temp_files(self):
        """Clean up temporary audio files."""
        for file in self.output_dir.glob("*.wav"):
            try:
                file.unlink()
            except Exception as e:
                logger.warning(f"Failed to delete {file}: {e}")
                
        for file in self.output_dir.glob("*.mp3"):
            try:
                file.unlink()
            except Exception as e:
                logger.warning(f"Failed to delete {file}: {e}")