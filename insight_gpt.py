import streamlit as st
import pandas as pd
import sqlite3
import requests
import json
import plotly.express as px
import os
import google.generativeai as genai
from dotenv import load_dotenv
import uuid

# --- PAGE CONFIG ---
st.set_page_config(page_title="InsightGPT – Business Intelligence", layout="wide", page_icon="📊")

# --- CONFIGURATION ---
load_dotenv()
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_PATH = os.path.join(BASE_DIR, "2. Nykaa Digital Marketing", "Nykaa Digital Marketing.csv")
DB_PATH = os.path.join(BASE_DIR, "marketing.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
# Default fallback model
LOCAL_MODEL = "llama3.2:latest"

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# --- HELPER FUNCTIONS ---
def init_db(file_obj=None):
    if file_obj is not None:
        try:
            print("DEBUG: Processing uploaded CSV...")
            content = file_obj.getvalue()
        except Exception as e:
            st.error(f"Error reading uploaded file: {e}")
            return False
    else:
        if not os.path.exists(DATASET_PATH):
            st.error(f"Dataset not found at {DATASET_PATH}. Please upload a CSV in the sidebar.")
            return False
        with open(DATASET_PATH, 'rb') as f:
            content = f.read()

    try:
        start_index = content.find(b"Campaign_ID")
        import io
        if start_index == -1:
            print("DEBUG: Campaign_ID not found, using standard read")
            df = pd.read_csv(io.BytesIO(content), encoding='latin1', low_memory=False)
        else:
            print("DEBUG: Cleaning binary-wrapped CSV")
            cleaned_content = content[start_index:]
            df = pd.read_csv(io.BytesIO(cleaned_content), encoding='latin1', low_memory=False)
            
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date'], errors='coerce').dt.strftime('%Y-%m-%d')
            
        conn = sqlite3.connect(DB_PATH)
        df.to_sql("marketing_campaigns", conn, if_exists="replace", index=False)
        conn.close()
        return True
    except Exception as e:
        st.error(f"Initialization Error: {e}")
        return False

def get_db_stats():
    try:
        conn = sqlite3.connect(DB_PATH)
        count = pd.read_sql_query("SELECT COUNT(*) as count FROM marketing_campaigns", conn).iloc[0]['count']
        conn.close()
        return count
    except:
        return 0

def query_gemini(messages):
    schema_info = """
    Table: marketing_campaigns
    Columns: Campaign_ID, Campaign_Type, Target_Audience, Duration, Channel_Used, Impressions, Clicks, Leads, Conversions, Revenue, Acquisition_Cost, ROI, Language, Engagement_Score, Customer_Segment, Date (YYYY-MM-DD)
    """
    
    # System instruction prepended to the first message or as a system prompt if supported
    system_prompt = f"You are a data analyst. Based on schema: {schema_info}\nOnly return valid JSON with: analysis, sql_query, chart_type (line|bar|pie|scatter), x_axis, y_axis, title."
    
    try:
        model = genai.GenerativeModel('gemini-2.0-flash', system_instruction=system_prompt)
        
        # Convert streamlit messages to Gemini history format
        history = []
        for m in messages[:-1]: # All but the last one
            role = "user" if m["role"] == "user" else "model"
            history.append({"role": role, "parts": [m["content"]]})
        
        chat = model.start_chat(history=history)
        last_message = messages[-1]["content"]
        
        print(f"DEBUG: Calling Gemini with history length: {len(history)} and prompt: {last_message[:50]}...")
        response = chat.send_message(last_message)
        return response.text
    except Exception as e:
        print(f"DEBUG: Gemini Error: {e}")
        if "429" in str(e):
            st.error("Gemini Quota Exceeded! Please switch to 'Local Llama' in the sidebar.")
        else:
            st.error(f"Gemini API Error: {e}")
        return None

def query_llama(messages):
    schema_info = "Table: marketing_campaigns (Campaign_ID, Campaign_Type, Target_Audience, Duration, Channel_Used, Impressions, Clicks, Leads, Conversions, Revenue, Acquisition_Cost, ROI, Language, Engagement_Score, Customer_Segment, Date)"
    
    system_prompt = f"Schema: {schema_info}\nJSON output only with: analysis, sql_query, chart_type, x_axis, y_axis, title."
    
    # Format messages for Ollama Chat API
    ollama_messages = [{"role": "system", "content": system_prompt}]
    for m in messages:
        ollama_messages.append({"role": m["role"], "content": m["content"]})
        
    try:
        print(f"DEBUG: Calling Ollama Chat with model {LOCAL_MODEL}...")
        response = requests.post(OLLAMA_CHAT_URL, json={
            "model": LOCAL_MODEL,
            "messages": ollama_messages,
            "stream": False,
            "format": "json"
        }, timeout=120)
        res = response.json().get("message", {}).get("content")
        print(f"DEBUG: Ollama response received. Length: {len(res) if res else 0}")
        return res
    except Exception as e:
        print(f"DEBUG: Ollama Error: {e}")
        st.error(f"Ollama Error: {e}. If it is a timeout, the model might still be loading. Please ensure Ollama is running and the model '{LOCAL_MODEL}' is pulled (run `ollama pull {LOCAL_MODEL}`).")
        return None

# --- APP UI ---
# Sidebar navigation and state setup
if "chats" not in st.session_state:
    st.session_state.chats = {}
    
if "active_chat_id" not in st.session_state or not st.session_state.active_chat_id:
    # Create the first chat if none exists
    new_id = str(uuid.uuid4())
    st.session_state.chats[new_id] = {"name": "New Conversation", "messages": []}
    st.session_state.active_chat_id = new_id

with st.sidebar:
    st.title("InsightGPT")
    
    if st.button("➕ New Chat", use_container_width=True):
        new_id = str(uuid.uuid4())
        st.session_state.chats[new_id] = {"name": "New Conversation", "messages": []}
        st.session_state.active_chat_id = new_id
        st.rerun()
        
    st.subheader("Previous Sessions")
    for chat_id, chat_data in st.session_state.chats.items():
        # Truncate name for display
        display_name = chat_data["name"]
        if len(display_name) > 25:
            display_name = display_name[:22] + "..."
            
        # Highlight session if active
        btn_type = "primary" if chat_id == st.session_state.active_chat_id else "secondary"
        if st.button(display_name, key=f"btn_{chat_id}", use_container_width=True, type=btn_type):
            st.session_state.active_chat_id = chat_id
            st.rerun()
            
    st.divider()
    st.subheader("Settings")
    ai_mode = st.radio("Select AI Engine:", ["Gemini 2.0 Flash", "Local Llama (Ollama)"])
    
    st.divider()
    st.subheader("Data Source")
    uploaded_file = st.file_uploader("Upload Marketing CSV", type=["csv"], help="Upload a new dataset to analyze")
    if uploaded_file:
        if st.button("Process CSV"):
            if init_db(uploaded_file):
                st.success("Database updated successfully!")
                st.rerun()
            else:
                st.error("Failed to process CSV.")

    row_count = get_db_stats()
    st.metric("Campaigns in DB", f"{row_count:,}")
    
    if st.button("Clear All History", use_container_width=True):
        st.session_state.chats = {}
        st.session_state.active_chat_id = None
        st.rerun()

# Main Chat Area
current_chat = st.session_state.chats[st.session_state.active_chat_id]
st.subheader(f"💬 {current_chat['name']}")

# Ensure DB is initialized (fallback to default)
if not os.path.exists(DB_PATH) and not init_db():
    st.warning("Please upload a CSV file to begin analysis.")
    st.stop()

# Display current chat history
for msg in current_chat["messages"]:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if "data" in msg and msg.get("data"):
            df_plot = pd.DataFrame(msg["data"])
            if msg["chart_type"] == "line":
                fig = px.line(df_plot, x=msg["x_axis"], y=msg["y_axis"], title=msg["title"])
            elif msg["chart_type"] == "pie":
                fig = px.pie(df_plot, names=msg["x_axis"], values=msg["y_axis"], title=msg["title"])
            elif msg["chart_type"] == "scatter":
                fig = px.scatter(df_plot, x=msg["x_axis"], y=msg["y_axis"], title=msg["title"])
            else:
                fig = px.bar(df_plot, x=msg["x_axis"], y=msg["y_axis"], title=msg["title"])
            st.plotly_chart(fig, use_container_width=True)

# Chat Input
if prompt := st.chat_input("Ask a question about your marketing data..."):
    # Append user message
    with st.chat_message("user"):
        st.write(prompt)
    
    # Update chat name if it's the first message
    if not current_chat["messages"]:
        current_chat["name"] = prompt[:30] + ("..." if len(prompt) > 30 else "")
        
    current_chat["messages"].append({"role": "user", "content": prompt})

    with st.spinner(f"{ai_mode} is thinking..."):
        if ai_mode == "Gemini 2.0 Flash":
            ai_response_text = query_gemini(current_chat["messages"])
        else:
            ai_response_text = query_llama(current_chat["messages"])
            
        if ai_response_text:
            try:
                cleaned_text = ai_response_text.strip()
                if cleaned_text.startswith("```"):
                    cleaned_text = cleaned_text.split("```")[1]
                    if cleaned_text.startswith("json"):
                        cleaned_text = cleaned_text[4:]
                    cleaned_text = cleaned_text.split("```")[0].strip()
                
                res = json.loads(cleaned_text)
                
                # Database execution
                conn = sqlite3.connect(DB_PATH)
                data_df = pd.read_sql_query(res["sql_query"], conn)
                conn.close()
                
                assistant_content = f"**Analysis:** {res['analysis']}\n\n**SQL Executed:** `{res['sql_query']}`"
                
                # Append assistant response to history
                assistant_data = {
                    "role": "assistant",
                    "content": assistant_content,
                    "data": data_df.to_dict(orient='records'),
                    "chart_type": res["chart_type"],
                    "x_axis": res["x_axis"],
                    "y_axis": res["y_axis"],
                    "title": res["title"]
                }
                current_chat["messages"].append(assistant_data)
                
                # Force rerun to show assistant message instantly
                st.rerun()
                
            except Exception as e:
                st.error(f"Failed to process query. Error: {e}")
                with st.expander("Debug: Raw Model Output"):
                    st.code(ai_response_text)
        else:
            st.error(f"Failed to get a response from {ai_mode}.")
