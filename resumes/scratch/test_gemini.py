import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

def test_gemini_fallback():
    if not GEMINI_API_KEY:
        print("ERROR: GEMINI_API_KEY not found in .env")
        return
        
    genai.configure(api_key=GEMINI_API_KEY)
    models_to_try = ["gemini-2.0-flash", "gemini-pro-latest", "gemini-pro"]
    
    for model_name in models_to_try:
        print(f"Attempting model: {model_name}...")
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content("Say 'OK'")
            if response and response.text:
                print(f"SUCCESS with {model_name}: {response.text}")
                return
        except Exception as e:
            print(f"FAILED {model_name}: {str(e)[:100]}...")
            
    print("ALL MODELS FAILED")

if __name__ == "__main__":
    test_gemini_fallback()
