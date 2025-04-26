"""
Content Generator for Cute Animal Videos
Generates scripts, facts, hooks, and video prompts about cute animals.
"""

import random
import json
from typing import Dict, List, Any
from openai import AsyncOpenAI
import asyncio

class ContentGenerator:
    def __init__(self, config):
        self.config = config
        self.openai_client = AsyncOpenAI(api_key=config.get('openai_api_key'))
        
        self.cute_animals = [
            "puppies", "kittens", "baby pandas", "baby elephants", "baby seals",
            "hamsters", "guinea pigs", "baby foxes", "baby otters", "baby koalas",
            "baby penguins", "baby dolphins", "baby deer", "baby rabbits", "baby hedgehogs",
            "baby sloths", "baby red pandas", "baby giraffes", "baby hippos", "baby polar bears"
        ]
        
        self.video_hooks = [
            "You won't believe how cute this is!",
            "This will make your day instantly better",
            "Prepare for cuteness overload!",
            "This is the most adorable thing you'll see today",
            "Warning: Extreme cuteness ahead!",
            "Your heart isn't ready for this level of cute",
            "This little one will steal your heart",
            "Pure wholesome content coming your way"
        ]
    
    async def generate_content(self, specific_animal: str = None) -> Dict[str, Any]:
        """Generate all content for a single video."""
        # Choose animal
        animal = specific_animal or random.choice(self.cute_animals)
        
        # Generate animal facts
        facts = await self._generate_animal_facts(animal)
        
        # Create engaging hook
        hook = await self._generate_hook(animal, facts)
        
        # Generate script
        script = await self._generate_script(animal, facts, hook)
        
        # Generate video prompts
        video_prompts = await self._generate_video_prompts(animal, script)
        
        return {
            'animal': animal,
            'facts': facts,
            'hook': hook,
            'script': script,
            'video_prompts': video_prompts,
            'hashtags': self._generate_hashtags(animal),
            'title': await self._generate_title(animal, hook)
        }
    
    async def _generate_animal_facts(self, animal: str) -> List[str]:
        """Generate interesting facts about the animal."""
        prompt = f"""
        Generate 5 fascinating, heartwarming, and little-known facts about {animal}.
        Focus on behaviors, abilities, or characteristics that make them especially cute or endearing.
        Keep each fact to 1-2 sentences and make them engaging for a general audience.
        Format as a JSON list of strings.
        """
        
        response = await self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8
        )
        
        try:
            facts = json.loads(response.choices[0].message.content)
            return facts[:3]  # Use top 3 facts
        except:
            # Fallback facts
            return [
                f"{animal.capitalize()} are incredibly adorable creatures.",
                f"They have unique behaviors that make them special.",
                f"Their cuteness brings joy to millions of people worldwide."
            ]
    
    async def _generate_hook(self, animal: str, facts: List[str]) -> str:
        """Generate an engaging hook for the video."""
        base_hook = random.choice(self.video_hooks)
        
        prompt = f"""
        Create an engaging 10-15 word hook for a short video about {animal}.
        Base it on this template: "{base_hook}"
        Incorporate one of these facts: {facts[0]}
        Make it exciting and click-worthy while staying truthful.
        """
        
        response = await self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.9,
            max_tokens=50
        )
        
        return response.choices[0].message.content.strip()
    
    async def _generate_script(self, animal: str, facts: List[str], hook: str) -> str:
        """Generate the narration script for the video."""
        prompt = f"""
        Write a 30-45 second narration script for a cute animal video about {animal}.
        
        Structure:
        1. Start with the hook: "{hook}"
        2. Include these facts naturally: {facts}
        3. End with a call to action for likes/follows
        
        Style: Enthusiastic, warm, family-friendly
        Length: Exactly 30-45 seconds when spoken (about 75-135 words)
        Tone: Upbeat narrator voice, like a nature documentary but more casual
        """
        
        response = await self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=200
        )
        
        return response.choices[0].message.content.strip()
    
    async def _generate_video_prompts(self, animal: str, script: str) -> List[str]:
        """Generate AI video generation prompts based on the script."""
        prompt = f"""
        Create 4-6 AI video generation prompts for a video about {animal}.
        Each prompt should be 15-25 words describing a specific cute scene.
        
        Requirements:
        - High quality, cinematic shots
        - Focus on cuteness and wholesome content
        - Varied angles and scenarios
        - Safe for all audiences
        
        Script context: {script}
        
        Format as JSON list of strings.
        Example: ["Close-up of adorable {animal} playing in sunlight, soft focus, warm lighting, heartwarming moment"]
        """
        
        response = await self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8
        )
        
        try:
            prompts = json.loads(response.choices[0].message.content)
            return prompts
        except:
            # Fallback prompts
            return [
                f"Adorable {animal} in natural habitat, soft lighting, heartwarming scene",
                f"Close-up of cute {animal} face, expressive eyes, high quality",
                f"{animal.capitalize()} playing happily, joyful moment, cinematic shot",
                f"Peaceful {animal} in beautiful setting, serene and wholesome"
            ]
    
    async def _generate_title(self, animal: str, hook: str) -> str:
        """Generate a catchy title for the video."""
        prompt = f"""
        Create a catchy, SEO-friendly title for a cute {animal} video.
        Base it on this hook: "{hook}"
        Keep it under 60 characters.
        Make it click-worthy but not clickbait.
        """
        
        response = await self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8,
            max_tokens=60
        )
        
        return response.choices[0].message.content.strip()
    
    def _generate_hashtags(self, animal: str) -> List[str]:
        """Generate relevant hashtags for the video."""
        base_tags = [
            "#cute", "#adorable", "#wholesome", "#animals", "#viral",
            "#shorts", "#fyp", "#love", "#happiness", "#smile"
        ]
        
        animal_tags = [
            f"#{animal.replace(' ', '').lower()}",
            f"#{animal.split()[0].lower()}" if ' ' in animal else None,
            "#pets" if animal in ["puppies", "kittens", "hamsters"] else "#wildlife"
        ]
        
        return base_tags + [tag for tag in animal_tags if tag]