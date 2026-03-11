import streamlit as st
import pandas as pd
import sqlite3
import json
import plotly.express as px
import os
from utils.ai_helper import query_gemini, query_llama
from utils.db_manager import (
    get_user_sessions, create_session, save_message, 
    get_session_messages, MARKETING_DB_PATH
)

# --- PAGE CONFIG ---
st.set_page_config(page_title="InsightGPT Dashboard", layout="wide", page_icon="💬")

# Check Auth
if "user" not in st.session_state:
    st.warning("Please login to access the dashboard.")
    if st.button("Go to Login"):
        st.switch_page("pages/2_Login.py")
    st.stop()

user = st.session_state.user

# Sidebar - Sessions
with st.sidebar:
    st.title("InsightGPT Dashboard")
    st.write(f"Logged in as: **{user['name']}**")
    
    if st.button("➕ New Chat", use_container_width=True):
        session_id = create_session(user["id"], "New Insights Session")
        st.session_state.active_session_id = session_id
        st.rerun()
    
    st.divider()
    st.subheader("Your Sessions")
    sessions = get_user_sessions(user["id"])
    
    if not sessions:
        # Auto-create first session
        session_id = create_session(user["id"], "My First Session")
        st.session_state.active_session_id = session_id
        st.rerun()
    
    if "active_session_id" not in st.session_state:
        st.session_state.active_session_id = sessions[0][0]
    
    for sid, sname, _ in sessions:
        btn_type = "primary" if sid == st.session_state.active_session_id else "secondary"
        if st.button(f"📄 {sname}", key=f"session_{sid}", use_container_width=True, type=btn_type):
            st.session_state.active_session_id = sid
            st.rerun()
            
    st.divider()
    ai_mode = st.radio("AI Engine:", ["Gemini 2.0 Flash", "Local Llama (Ollama)"])
    
    if st.button("Logout"):
        del st.session_state.user
        st.switch_page("app.py")

# Main Area
st.subheader("📊 Conversational Business Intelligence")

# Load History
active_sid = st.session_state.active_session_id
messages = get_session_messages(active_sid)

# Display Messages
# Convert DB format to session state format
history_for_ui = []
for role, content, data_json, chart_type, x_axis, y_axis, title in messages:
    msg_data = {
        "role": role,
        "content": content,
        "data": json.loads(data_json) if data_json else None,
        "chart_type": chart_type,
        "x_axis": x_axis,
        "y_axis": y_axis,
        "title": title
    }
    history_for_ui.append(msg_data)

for msg in history_for_ui:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg["data"]:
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
    with st.chat_message("user"):
        st.write(prompt)
    
    # Save user message to DB
    save_message(active_sid, "user", prompt)
    
    # Prep history for AI (including current prompt)
    ai_history = [{"role": m["role"], "content": m["content"]} for m in history_for_ui]
    ai_history.append({"role": "user", "content": prompt})

    with st.spinner(f"{ai_mode} is thinking..."):
        if ai_mode == "Gemini 2.0 Flash":
            ai_response_text = query_gemini(ai_history)
        else:
            ai_response_text = query_llama(ai_history)
            
        if ai_response_text:
            try:
                # Basic parsing
                cleaned_text = ai_response_text.strip()
                if cleaned_text.startswith("```"):
                    cleaned_text = cleaned_text.split("```")[1]
                    if cleaned_text.startswith("json"):
                        cleaned_text = cleaned_text[4:]
                    cleaned_text = cleaned_text.split("```")[0].strip()
                
                res = json.loads(cleaned_text)
                
                # Execute SQL
                conn = sqlite3.connect(MARKETING_DB_PATH)
                data_df = pd.read_sql_query(res["sql_query"], conn)
                conn.close()
                
                analysis = f"**Analysis:** {res['analysis']}\n\n**SQL Executed:** `{res['sql_query']}`"
                
                # Save assistant response to DB
                save_message(
                    active_sid, "assistant", analysis, 
                    data_json=data_df.to_json(orient='records'),
                    chart_type=res["chart_type"], 
                    x_axis=res["x_axis"], 
                    y_axis=res["y_axis"], 
                    title=res["title"]
                )
                
                st.rerun()
                
            except Exception as e:
                st.error(f"Error: {e}")
                st.expander("Debug: Raw Output").code(ai_response_text)
        else:
            st.error("Could not get a response from AI.")
