"""
Configuration Management
Handles all configuration settings for the video pipeline.
"""

import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional

class Config:
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = Path(config_path)
        self.config_data = {}
        self.load_config()
    
    def load_config(self):
        """Load configuration from file and environment variables."""
        # Load from YAML file if it exists
        if self.config_path.exists():
            with open(self.config_path, 'r') as f:
                self.config_data = yaml.safe_load(f) or {}
        
        # Override with environment variables
        self._load_env_vars()
    
    def _load_env_vars(self):
        """Load configuration from environment variables."""
        env_mappings = {
            'OPENAI_API_KEY': 'openai_api_key',
            'RUNWAYML_API_KEY': 'runwayml_api_key',
            'PIKA_API_KEY': 'pika_api_key',
            'STABILITY_API_KEY': 'stability_api_key',
            'LUMA_API_KEY': 'luma_api_key',
            'ELEVENLABS_API_KEY': 'elevenlabs_api_key',
            'AZURE_SPEECH_KEY': 'azure_speech_key',
            'AZURE_SPEECH_REGION': 'azure_speech_region',
            'YOUTUBE_API_KEY': 'youtube_api_key',
            'YOUTUBE_ACCESS_TOKEN': 'youtube_access_token',
            'TIKTOK_API_KEY': 'tiktok_api_key',
            'INSTAGRAM_API_KEY': 'instagram_api_key',
            'INSTAGRAM_USER_ID': 'instagram_user_id',
            'FACEBOOK_API_KEY': 'facebook_api_key',
            'FACEBOOK_PAGE_ID': 'facebook_page_id',
        }
        
        for env_var, config_key in env_mappings.items():
            value = os.getenv(env_var)
            if value:
                self.config_data[config_key] = value
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config_data.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set configuration value."""
        self.config_data[key] = value
    
    def save_config(self):
        """Save current configuration to file."""
        with open(self.config_path, 'w') as f:
            yaml.dump(self.config_data, f, default_flow_style=False)
    
    def create_default_config(self):
        """Create default configuration file."""
        default_config = {
            # AI Service APIs
            'openai_api_key': '',
            'runwayml_api_key': '',
            'pika_api_key': '',
            'stability_api_key': '',
            'luma_api_key': '',
            
            # Text-to-Speech APIs
            'elevenlabs_api_key': '',
            'azure_speech_key': '',
            'azure_speech_region': 'eastus',
            
            # Social Media APIs
            'youtube_api_key': '',
            'youtube_access_token': '',
            'tiktok_api_key': '',
            'instagram_api_key': '',
            'instagram_user_id': '',
            'facebook_api_key': '',
            'facebook_page_id': '',
            
            # Pipeline Settings
            'daily_video_count': 3,
            'default_platforms': ['youtube_shorts'],
            'video_quality': 'high',
            'auto_publish': False,
            
            # Content Settings
            'preferred_voice': 'nova',
            'video_duration_target': 30,
            'max_facts_per_video': 3,
            
            # Monitoring
            'enable_analytics': True,
            'log_level': 'INFO',
            'webhook_url': '',
            
            # File Paths
            'output_directory': 'output',
            'temp_directory': 'temp',
            'backup_directory': 'backup'
        }
        
        self.config_data = default_config
        self.save_config()
        return default_config