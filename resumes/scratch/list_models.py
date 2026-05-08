import google.generativeai as genai

GEMINI_API_KEY = "AIzaSyA-jaoEfF5wlIxDiq9d3ACXJnEUdEWaDAQ"

def list_models():
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        print("Available models:")
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"- {m.name}")
    except Exception as e:
        print(f"ERROR: {str(e)}")

if __name__ == "__main__":
    list_models()
