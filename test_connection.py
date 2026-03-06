"""
Test Connection to adesso-ai-hub

Verifies that the API key and endpoint are working correctly.
"""

import os
from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

print("🔍 Testing adesso-ai-hub connection...\n")

# Get credentials from .env
api_key = os.getenv("OPENAI_API_KEY")
base_url = os.getenv("OPENAI_BASE_URL")
model = os.getenv("DEFAULT_MODEL", "gemini-2.5-pro")

print(f"API Key: {api_key[:10]}..." if api_key else "❌ No API key found!")
print(f"Base URL: {base_url}")
print(f"Model: {model}\n")

if not api_key:
    print("❌ Error: OPENAI_API_KEY not found in .env")
    exit(1)

if not base_url:
    print("❌ Error: OPENAI_BASE_URL not found in .env")
    exit(1)

try:
    # Initialize the client (exactly as in your example)
    client = OpenAI(
        api_key=api_key,
        base_url=base_url
    )

    print("✅ Client initialized successfully\n")
    print("📤 Sending test request...\n")

    # Create a chat completion (exactly as in your example)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": "Hello, how are you?"
            }
        ],
        max_tokens=150,
        temperature=0.7
    )

    print("✅ Response received!\n")
    print("=" * 60)
    print("RESPONSE:")
    print("=" * 60)
    print(response.choices[0].message.content)
    print("=" * 60)
    print(f"\nModel used: {response.model}")
    print(f"Tokens used: {response.usage.total_tokens if hasattr(response, 'usage') else 'N/A'}")
    print("\n✅ Connection test successful!")

except Exception as e:
    print(f"\n❌ Error: {type(e).__name__}")
    print(f"Message: {str(e)}")
    print("\nTroubleshooting:")
    print("1. Check if API key is correct in .env")
    print("2. Check if base_url is correct in .env")
    print("3. Check if model name is correct")
    print("4. Check network connection to adesso-ai-hub")
