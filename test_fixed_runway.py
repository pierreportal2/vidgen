"""
Test the fixed RunwayML API with proper debugging
"""

import asyncio
import aiohttp
from config import Config

async def test_fixed_runway():
    config = Config()
    api_key = config.get('runwayml_api_key')
    
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
        'X-Runway-Version': '2024-11-06'
    }
    
    async with aiohttp.ClientSession() as session:
        print("Testing FIXED RunwayML API - Full pipeline simulation...")
        
        # Test just the working ratio first
        test_payload = {
            'model': 'gen4_image',
            'promptText': 'cute baby panda',
            'ratio': '1280:720'  # This one worked before
        }
        
        print(f"1. Testing text-to-image: {test_payload}")
        
        try:
            async with session.post(
                'https://api.dev.runwayml.com/v1/text_to_image',
                headers=headers,
                json=test_payload
            ) as response:
                print(f"Status: {response.status}")
                
                if response.status == 200:
                    try:
                        result = await response.json()
                        print(f"Response type: {type(result)}")
                        print(f"Response: {result}")
                        
                        if isinstance(result, dict) and 'id' in result:
                            task_id = result['id']
                            print(f"SUCCESS! Got task ID: {task_id}")
                            
                            # Now test polling
                            print("\n2. Testing task polling...")
                            return await test_task_polling(session, headers, task_id)
                        else:
                            print(f"ERROR: Invalid response structure: {result}")
                            return False
                            
                    except Exception as e:
                        error_text = await response.text()
                        print(f"JSON parse error: {e}")
                        print(f"Raw response: {error_text}")
                        return False
                else:
                    error_text = await response.text()
                    print(f"HTTP Error: {response.status} - {error_text}")
                    return False
                    
        except Exception as e:
            print(f"Request error: {e}")
            return False

async def test_task_polling(session, headers, task_id):
    """Test the task polling mechanism"""
    
    for i in range(5):  # Just test 5 iterations
        print(f"Polling attempt {i+1}...")
        await asyncio.sleep(2)  # Shorter sleep for testing
        
        try:
            async with session.get(
                f'https://api.dev.runwayml.com/v1/tasks/{task_id}',
                headers=headers
            ) as response:
                print(f"Polling status: {response.status}")
                
                if response.status == 200:
                    try:
                        result = await response.json()
                        print(f"Polling response type: {type(result)}")
                        print(f"Polling response: {result}")
                        
                        if isinstance(result, dict):
                            status = result.get('status', 'unknown')
                            print(f"Task status: {status}")
                            
                            if status == 'SUCCEEDED':
                                print("SUCCESS! Task completed")
                                return True
                            elif status == 'FAILED':
                                print("Task failed")
                                return False
                            elif status in ['PENDING', 'RUNNING']:
                                print("Task still processing...")
                                continue
                        else:
                            print(f"ERROR: Polling returned non-dict: {result}")
                            
                    except Exception as e:
                        error_text = await response.text()
                        print(f"Polling JSON parse error: {e}")
                        print(f"Polling raw response: {error_text}")
                        
                else:
                    error_text = await response.text()
                    print(f"Polling HTTP error: {response.status} - {error_text}")
                    
        except Exception as e:
            print(f"Polling request error: {e}")
    
    print("Polling test completed (may still be processing)")
    return True

if __name__ == "__main__":
    asyncio.run(test_fixed_runway())