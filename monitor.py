"""
Monitoring and Quality Control System
Tracks pipeline performance, errors, and video quality.
"""

import asyncio
import aiohttp
import logging
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
import sqlite3
import hashlib

logger = logging.getLogger(__name__)

class PipelineMonitor:
    def __init__(self, config):
        self.config = config
        self.db_path = Path("pipeline_monitor.db")
        self.init_database()
        
        # Quality thresholds
        self.quality_thresholds = {
            'min_video_duration': 15,  # seconds
            'max_video_duration': 60,  # seconds
            'min_audio_quality': 44100,  # sample rate
            'max_file_size_mb': 100,
            'min_resolution_height': 720
        }
        
        # Error tracking
        self.error_counts = {}
        self.performance_metrics = {}
    
    def init_database(self):
        """Initialize SQLite database for monitoring."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS video_generations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT UNIQUE,
                animal TEXT,
                status TEXT,
                start_time TIMESTAMP,
                end_time TIMESTAMP,
                duration_seconds REAL,
                file_size_mb REAL,
                platforms TEXT,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pipeline_errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                component TEXT,
                error_type TEXT,
                error_message TEXT,
                video_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS performance_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric_name TEXT,
                metric_value REAL,
                video_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS quality_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT,
                check_name TEXT,
                check_result TEXT,
                check_value REAL,
                passed BOOLEAN,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    async def start_video_generation(self, video_id: str, animal: str) -> None:
        """Log the start of video generation."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO video_generations 
            (video_id, animal, status, start_time)
            VALUES (?, ?, ?, ?)
        ''', (video_id, animal, 'started', datetime.now()))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Started monitoring video generation: {video_id}")
    
    async def complete_video_generation(self, video_id: str, 
                                      video_path: str, 
                                      platforms: List[str],
                                      success: bool = True,
                                      error_message: str = None) -> None:
        """Log the completion of video generation."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get file info
        file_size_mb = 0
        duration_seconds = 0
        
        if Path(video_path).exists():
            file_size_mb = Path(video_path).stat().st_size / (1024 * 1024)
            duration_seconds = await self._get_video_duration(video_path)
        
        status = 'completed' if success else 'failed'
        
        cursor.execute('''
            UPDATE video_generations 
            SET status = ?, end_time = ?, duration_seconds = ?, 
                file_size_mb = ?, platforms = ?, error_message = ?
            WHERE video_id = ?
        ''', (status, datetime.now(), duration_seconds, file_size_mb,
              ','.join(platforms), error_message, video_id))
        
        conn.commit()
        conn.close()
        
        # Perform quality checks
        if success and Path(video_path).exists():
            await self.perform_quality_checks(video_id, video_path)
        
        # Send alert if needed
        if not success:
            await self.send_alert(f"Video generation failed: {video_id}", error_message)
    
    async def log_error(self, component: str, error_type: str, 
                       error_message: str, video_id: str = None) -> None:
        """Log an error occurrence."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO pipeline_errors 
            (component, error_type, error_message, video_id)
            VALUES (?, ?, ?, ?)
        ''', (component, error_type, error_message, video_id))
        
        conn.commit()
        conn.close()
        
        # Track error frequency
        error_key = f"{component}:{error_type}"
        self.error_counts[error_key] = self.error_counts.get(error_key, 0) + 1
        
        # Send alert for critical errors
        if self.error_counts[error_key] > 5:  # 5 errors of same type
            await self.send_alert(
                f"High error frequency detected: {error_key}",
                f"Error occurred {self.error_counts[error_key]} times"
            )
    
    async def log_performance_metric(self, metric_name: str, value: float, 
                                   video_id: str = None) -> None:
        """Log a performance metric."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO performance_metrics 
            (metric_name, metric_value, video_id)
            VALUES (?, ?, ?)
        ''', (metric_name, value, video_id))
        
        conn.commit()
        conn.close()
    
    async def perform_quality_checks(self, video_id: str, video_path: str) -> Dict[str, bool]:
        """Perform quality checks on generated video."""
        results = {}
        
        # Check 1: Video duration
        duration = await self._get_video_duration(video_path)
        duration_ok = self.quality_thresholds['min_video_duration'] <= duration <= self.quality_thresholds['max_video_duration']
        results['duration'] = duration_ok
        await self._log_quality_check(video_id, 'duration', 'seconds', duration, duration_ok)
        
        # Check 2: File size
        file_size_mb = Path(video_path).stat().st_size / (1024 * 1024)
        size_ok = file_size_mb <= self.quality_thresholds['max_file_size_mb']
        results['file_size'] = size_ok
        await self._log_quality_check(video_id, 'file_size', 'MB', file_size_mb, size_ok)
        
        # Check 3: Video resolution
        resolution = await self._get_video_resolution(video_path)
        resolution_ok = resolution['height'] >= self.quality_thresholds['min_resolution_height']
        results['resolution'] = resolution_ok
        await self._log_quality_check(video_id, 'resolution', 'height', resolution['height'], resolution_ok)
        
        # Check 4: Audio quality
        audio_quality = await self._get_audio_quality(video_path)
        audio_ok = audio_quality >= self.quality_thresholds['min_audio_quality']
        results['audio_quality'] = audio_ok
        await self._log_quality_check(video_id, 'audio_quality', 'sample_rate', audio_quality, audio_ok)
        
        # Check 5: Video corruption
        corruption_check = await self._check_video_corruption(video_path)
        results['not_corrupted'] = corruption_check
        await self._log_quality_check(video_id, 'corruption', 'boolean', 1 if corruption_check else 0, corruption_check)
        
        # Overall quality score
        passed_checks = sum(results.values())
        total_checks = len(results)
        quality_score = passed_checks / total_checks
        
        await self.log_performance_metric('quality_score', quality_score, video_id)
        
        # Alert if quality is too low
        if quality_score < 0.8:  # 80% threshold
            await self.send_alert(
                f"Low quality video detected: {video_id}",
                f"Quality score: {quality_score:.2f}, Failed checks: {[k for k, v in results.items() if not v]}"
            )
        
        return results
    
    async def _log_quality_check(self, video_id: str, check_name: str, 
                               unit: str, value: float, passed: bool) -> None:
        """Log individual quality check result."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO quality_checks 
            (video_id, check_name, check_result, check_value, passed)
            VALUES (?, ?, ?, ?, ?)
        ''', (video_id, check_name, f"{value} {unit}", value, passed))
        
        conn.commit()
        conn.close()
    
    async def _get_video_duration(self, video_path: str) -> float:
        """Get video duration using ffprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_entries', 'format=duration', video_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                data = json.loads(stdout.decode())
                return float(data['format']['duration'])
        except Exception as e:
            logger.warning(f"Could not get video duration: {e}")
        
        return 0.0
    
    async def _get_video_resolution(self, video_path: str) -> Dict[str, int]:
        """Get video resolution using ffprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_entries', 'stream=width,height', video_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                data = json.loads(stdout.decode())
                stream = data['streams'][0]
                return {'width': stream['width'], 'height': stream['height']}
        except Exception as e:
            logger.warning(f"Could not get video resolution: {e}")
        
        return {'width': 0, 'height': 0}
    
    async def _get_audio_quality(self, video_path: str) -> float:
        """Get audio sample rate using ffprobe."""
        try:
            cmd = [
                'ffprobe', '-v', 'quiet', '-print_format', 'json',
                '-show_entries', 'stream=sample_rate', '-select_streams', 'a:0',
                video_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                data = json.loads(stdout.decode())
                if data['streams']:
                    return float(data['streams'][0]['sample_rate'])
        except Exception as e:
            logger.warning(f"Could not get audio quality: {e}")
        
        return 0.0
    
    async def _check_video_corruption(self, video_path: str) -> bool:
        """Check if video file is corrupted."""
        try:
            cmd = [
                'ffmpeg', '-v', 'error', '-i', video_path,
                '-f', 'null', '-'
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            # If ffmpeg can process the entire file without errors, it's not corrupted
            return process.returncode == 0 and not stderr
        except Exception as e:
            logger.warning(f"Could not check video corruption: {e}")
            return False
    
    async def send_alert(self, subject: str, message: str) -> None:
        """Send alert notification."""
        webhook_url = self.config.get('webhook_url')
        
        if webhook_url:
            try:
                alert_data = {
                    'subject': subject,
                    'message': message,
                    'timestamp': datetime.now().isoformat(),
                    'severity': 'warning'
                }
                
                async with aiohttp.ClientSession() as session:
                    async with session.post(webhook_url, json=alert_data) as response:
                        if response.status == 200:
                            logger.info(f"Alert sent: {subject}")
                        else:
                            logger.warning(f"Failed to send alert: {response.status}")
            except Exception as e:
                logger.error(f"Error sending alert: {e}")
        
        # Always log the alert
        logger.warning(f"ALERT: {subject} - {message}")
    
    async def generate_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate performance report for the last N hours."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        since_time = datetime.now() - timedelta(hours=hours)
        
        # Video generation stats
        cursor.execute('''
            SELECT status, COUNT(*) 
            FROM video_generations 
            WHERE start_time > ? 
            GROUP BY status
        ''', (since_time,))
        
        status_counts = dict(cursor.fetchall())
        
        # Error stats
        cursor.execute('''
            SELECT component, error_type, COUNT(*) 
            FROM pipeline_errors 
            WHERE timestamp > ? 
            GROUP BY component, error_type
        ''', (since_time,))
        
        error_stats = cursor.fetchall()
        
        # Quality stats
        cursor.execute('''
            SELECT AVG(metric_value) 
            FROM performance_metrics 
            WHERE metric_name = 'quality_score' AND timestamp > ?
        ''', (since_time,))
        
        avg_quality = cursor.fetchone()[0] or 0
        
        conn.close()
        
        report = {
            'period_hours': hours,
            'video_stats': status_counts,
            'total_videos': sum(status_counts.values()),
            'success_rate': status_counts.get('completed', 0) / sum(status_counts.values()) if status_counts else 0,
            'error_stats': error_stats,
            'average_quality_score': round(avg_quality, 3),
            'generated_at': datetime.now().isoformat()
        }
        
        return report
    
    def cleanup_old_data(self, days: int = 30) -> None:
        """Clean up old monitoring data."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        tables = ['video_generations', 'pipeline_errors', 'performance_metrics', 'quality_checks']
        
        for table in tables:
            cursor.execute(f'DELETE FROM {table} WHERE timestamp < ?', (cutoff_date,))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Cleaned up monitoring data older than {days} days")