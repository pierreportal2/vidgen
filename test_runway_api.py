"""
Test script to debug RunwayML API authentication and endpoints
"""

import asyncio
import aiohttp
from config import Config

async def test_runway_api():
    """Test RunwayML API authentication and endpoints."""
    
    config = Config()
    api_key = config.get('runwayml_api_key')
    
    if not api_key:
        print("ERROR: No RunwayML API key found")
        return
    
    print(f"Testing RunwayML API with key: {api_key[:20]}...")
    
    async with aiohttp.ClientSession() as session:
        # Test 1: Check API key with a simple request
        print("\n1. Testing API authentication...")
        
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
            'X-Runway-Version': '2024-11-06'
        }
        
        # Try to get organization info (if available)
        try:
            async with session.get(
                'https://api.dev.runwayml.com/v1/me',
                headers=headers
            ) as response:
                print(f"Organization info response: {response.status}")
                if response.status == 200:
                    result = await response.json()
                    print(f"SUCCESS: API key is valid")
                    print(f"Result: {result}")
                else:
                    error_text = await response.text()
                    print(f"Organization endpoint error: {response.status} - {error_text}")
        except Exception as e:
            print(f"Organization endpoint error: {e}")
        
        # Test 2: Try text-to-image generation first
        print("\n2. Testing text-to-image generation endpoint...")
        
        test_prompt = "A cute baby panda playing in bamboo forest"
        
        # Try different model names based on the docs
        payloads = [
            {
                'model': 'gen4_turbo',
                'promptText': test_prompt,
                'ratio': '1280:768'
            },
            {
                'model': 'gen4_image',
                'promptText': test_prompt,
                'ratio': '1280:768'
            },
            {
                'model': 'gen4_turbo',
                'promptText': test_prompt,
                'ratio': '768:1280'  # Try vertical
            },
            {
                'model': 'gen4_turbo',
                'promptText': test_prompt
                # No ratio - let it use default
            }
        ]
        
        for i, payload in enumerate(payloads):
            print(f"\n2.{i+1} Testing payload: {payload}")
            
            try:
                async with session.post(
                    'https://api.dev.runwayml.com/v1/text_to_image',
                    headers=headers,
                    json=payload
                ) as response:
                    print(f"Response: {response.status}")
                    
                    if response.status == 200:
                        result = await response.json()
                        print(f"SUCCESS with payload {i+1}!")
                        print(f"Task ID: {result.get('id', 'No ID')}")
                        return result.get('id')
                    else:
                        error_text = await response.text()
                        print(f"Error with payload {i+1}: {response.status}")
                        print(f"Details: {error_text}")
                        
            except Exception as e:
                print(f"Exception with payload {i+1}: {e}")
        

if __name__ == "__main__":
    asyncio.run(test_runway_api())