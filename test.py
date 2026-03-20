import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client()

print("Fetching allowed models for your exact API key...")
try:
    for model in client.models.list():
        print(model.name)
except Exception as e:
    print(f"Error fetching models: {e}")