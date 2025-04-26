"""
Debug RunwayML API comprehensively
"""

import asyncio
import aiohttp
from config import Config

async def debug_runway():
    config = Config()
    api_key = config.get('runwayml_api_key')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'X-Runway-Version': '2024-11-06'
    }
    
    async with aiohttp.ClientSession() as session:
        # First check account status/credits
        print("1. Checking account/organization status...")
        
        for endpoint in ['/v1/organizations', '/v1/organizations/me', '/v1/me', '/v1/account']:
            try:
                async with session.get(f'https://api.dev.runwayml.com{endpoint}', headers=headers) as response:
                    text = await response.text()
                    print(f"{endpoint}: {response.status} - {text[:200]}...")
                    if response.status == 200:
                        print("SUCCESS! Account accessible")
                        break
            except Exception as e:
                print(f"{endpoint}: Error - {e}")
        
        # Try all possible ratio formats
        print("\n2. Testing different ratio formats...")
        
        test_payloads = [
            # Decimal ratios
            {'model': 'gen4_image', 'promptText': 'cute baby panda', 'ratio': 1.77},
            {'model': 'gen4_image', 'promptText': 'cute baby panda', 'ratio': 0.56},
            
            # Width/height instead of ratio
            {'model': 'gen4_image', 'promptText': 'cute baby panda', 'width': 1280, 'height': 768},
            {'model': 'gen4_image', 'promptText': 'cute baby panda', 'size': '1280x768'},
            
            # Different model names
            {'model': 'gen-4-image', 'promptText': 'cute baby panda', 'ratio': '16:9'},
            {'model': 'runway-gen4', 'promptText': 'cute baby panda', 'ratio': '16:9'},
        ]
        
        for i, payload in enumerate(test_payloads):
            print(f"\nTesting payload {i+1}: {payload}")
            
            # Try with different headers
            for header_variant in [headers, {k: v for k, v in headers.items() if k != 'X-Runway-Version'}]:
                try:
                    async with session.post(
                        'https://api.dev.runwayml.com/v1/text_to_image',
                        headers=header_variant,
                        json=payload
                    ) as response:
                        text = await response.text()
                        version_info = "with version" if 'X-Runway-Version' in header_variant else "without version"
                        print(f"  {version_info}: {response.status} - {text}")
                        
                        if response.status == 200:
                            print("SUCCESS!")
                            return
                            
                except Exception as e:
                    print(f"  Error: {e}")

if __name__ == "__main__":
    asyncio.run(debug_runway())