import google.generativeai as genai
import requests
import os
import json
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
LOCAL_MODEL = "llama3.2:latest"

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


def query_gemini(messages, schema_info):
    system_prompt = f"""Convert the user question into a SQLite SQL query.
    
    Table name: dataset_table
    
    Available columns:
    {schema_info}
    
    Return ONLY the SQL query without any backticks or explanation."""
    
    try:
        model = genai.GenerativeModel('gemini-2.0-flash', system_instruction=system_prompt)
        last_message = messages[-1]["content"]
        response = model.generate_content(last_message)
        return response.text.strip().strip("```sql").strip("```").strip()
    except Exception as e:
        print(f"DEBUG: Gemini Error: {e}")
        return None

def query_llama(messages, schema_info):
    system_prompt = f"""Convert the user question into a SQLite SQL query.
    
    Table name: dataset_table
    
    Available columns:
    {schema_info}
    
    Return ONLY the SQL query without any backticks or explanation."""
    
    ollama_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": messages[-1]["content"]}
    ]
        
    try:
        response = requests.post(OLLAMA_CHAT_URL, json={
            "model": LOCAL_MODEL,
            "messages": ollama_messages,
            "stream": False
        }, timeout=120)
        content = response.json().get("message", {}).get("content", "")
        return content.strip().strip("```sql").strip("```").strip()
    except Exception as e:
        print(f"DEBUG: Ollama Error: {e}")
        return None
