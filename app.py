import streamlit as st
import pandas as pd
import sqlite3
import json
import plotly.express as px
import os
from datetime import datetime
from utils.db_manager import (
    init_saas_db, login_user, signup_user, 
    get_user_sessions, create_session, save_message, 
    get_session_messages, get_user_stats, MARKETING_DB_PATH
)
from utils.ai_helper import query_gemini, query_llama

# --- CONSTANTS ---
BRAND_CYAN = "#00daff"
BRAND_NAVY = "#070b14"
BRAND_CARD = "#101621"

# --- APP CONFIG ---
st.set_page_config(page_title="InsightGPT | Data to Decisions", layout="wide", page_icon="⚡", initial_sidebar_state="collapsed")

# Initialize DB
init_saas_db()

# --- CUSTOM CSS ---
def local_css(file_name):
    if os.path.exists(file_name):
        with open(file_name) as f:
            st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)

local_css("assets/style.css")

# --- SESSION STATE INITIALIZATION ---
if "user" not in st.session_state:
    st.session_state.user = None
if "page" not in st.session_state:
    st.session_state.page = "Dashboard"
if "active_session_id" not in st.session_state:
    st.session_state.active_session_id = None
if "ai_model" not in st.session_state:
    st.session_state.ai_model = "Gemini 2.0"
if "dataset_schema" not in st.session_state:
    st.session_state.dataset_schema = ""
if "dataset_cols" not in st.session_state:
    st.session_state.dataset_cols = []
if "table_name" not in st.session_state:
    st.session_state.table_name = "dataset_table" # Default

def get_active_table_info():
    """
    Detects which table to use and refreshes schema in session state.
    Skips corrupted tables (e.g. ones with binary junk like 'bplist').
    """
    if not os.path.exists(MARKETING_DB_PATH):
        return "dataset_table", []
        
    conn = sqlite3.connect(MARKETING_DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [t[0] for t in cursor.fetchall()]
    
    valid_tables = []
    # Try dataset_table first, then marketing_campaigns
    for t in ["dataset_table", "marketing_campaigns"]:
        if t in tables:
            cursor.execute(f"PRAGMA table_info({t})")
            cols = [c[1] for c in cursor.fetchall()]
            if len(cols) >= 1: # Allow even single-column tables
                valid_tables.append((t, cols))
    
    conn.close()
    
    if valid_tables:
        table_name, cols = valid_tables[0]
        st.session_state.table_name = table_name
        st.session_state.dataset_cols = cols
        st.session_state.dataset_schema = f"Table: {table_name}, Columns: {', '.join(cols)}"
        return table_name, cols
    
    # Fallback/Default
    st.session_state.table_name = "dataset_table"
    return "dataset_table", []

@st.cache_data(ttl=600)
def get_cached_full_df(table_name):
    """
    Load and optimize the full dataset from SQLite with caching.
    """
    if not os.path.exists(MARKETING_DB_PATH):
        return pd.DataFrame()
        
    conn = sqlite3.connect(MARKETING_DB_PATH)
    try:
        df = pd.read_sql(f"SELECT * FROM {table_name}", conn)
        df = df.infer_objects()
        for col in df.columns:
            if df[col].dtype == 'object':
                # Try numeric first
                try:
                    df[col] = pd.to_numeric(df[col])
                    continue
                except:
                    pass
                
                # Try datetime if name looks like date/time
                col_lower = col.lower()
                if any(k in col_lower for k in ['date', 'time', 'timestamp', 'year', 'month', 'day']):
                    try:
                        df[col] = pd.to_datetime(df[col], errors='ignore')
                    except:
                        pass
        return df
    except:
        return pd.DataFrame()
    finally:
        conn.close()

# Run on start/refresh
get_active_table_info()

# --- NAVIGATION INJECTOR ---
def render_top_nav():
    # Hide sidebar via CSS (redundant but safe)
    st.markdown("""
        <style>
        [data-testid="stSidebar"] { display: none; }
        .top-nav-dummy {
            height: 60px;
            background: #0d1117;
            border-bottom: 1px solid #30363d;
            display: flex;
            align-items: center;
            padding: 0 20px;
            margin-bottom: 20px;
        }
        </style>
    """, unsafe_allow_html=True)
    
    # Using columns to create the interactive navbar
    cols = st.columns([2, 1, 1, 1, 1, 3, 1])
    
    with cols[0]:
        st.markdown(f'<div class="nav-logo" style="color:white;">⚡ InsightGPT</div>', unsafe_allow_html=True)
    
    # Helper to style active button
    def nav_btn(label, target):
        is_active = st.session_state.page == target
        btn_key = f"nav_{target}"
        # We use a custom style injection for the active button color if needed, 
        # but for now standard st.button with type is okay
        if st.button(label, key=btn_key, width="stretch", type="primary" if is_active else "secondary"):
            st.session_state.page = target
            st.rerun()

    with cols[1]: nav_btn("Dashboard", "Dashboard")
    with cols[2]: nav_btn("Chatbot", "Chatbot")
    with cols[3]: nav_btn("Datasets", "Datasets")
    with cols[4]: nav_btn("Analytics", "Analytics")
    
    with cols[5]:
        st.write("") # Spacer
    
    with cols[6]:
        # Simple dropdown simulation
        if st.button(f"👤 {st.session_state.user['name'][:10]}"):
            st.session_state.page = "Profile"
            st.rerun()

    st.markdown("<hr style='margin-top:0; margin-bottom:30px; border-color: #30363d;'>", unsafe_allow_html=True)

def view_login():
    st.markdown("<br><br>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.title("Welcome to InsightGPT")
        tab1, tab2 = st.tabs(["Login", "Register"])
        
        with tab1:
            email = st.text_input("Email", key="login_email")
            password = st.text_input("Password", type="password", key="login_pass")
            if st.button("Log In", type="primary"):
                user = login_user(email, password)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Invalid credentials")
                    
        with tab2:
            name = st.text_input("Name", key="reg_name")
            email = st.text_input("Email", key="reg_email")
            password = st.text_input("Password", type="password", key="reg_pass")
            if st.button("Create Account"):
                success, msg = signup_user(name, email, password)
                if success:
                    st.success("Account created! Please log in.")
                else:
                    st.error(msg)

def get_best_chart(df):
    """
    Deterministic chart selection based on SQL result structure.
    Rules:
    1. First col is Date/Time -> Line chart.
    2. Proportions (only 2 cols, one is categorical) -> Pie chart.
    3. Categorical + Numeric -> Bar chart.
    4. Two Numeric -> Scatter plot.
    """
    if df.empty:
        return "bar", None, None, "No data found."
    
    cols = list(df.columns)
    types = df.dtypes.to_dict()
    
    # 1. Date/Time Check
    first_col = cols[0]
    if 'date' in str(types[first_col]).lower() or 'time' in str(types[first_col]).lower() or 'date' in first_col.lower():
        if len(cols) > 1:
            return "line", first_col, cols[1], f"Analysis of {cols[1]} over {first_col}"
    
    # 2. Proportion Check (Pie)
    if len(cols) == 2:
        cat_col = next((c for c in cols if df[c].dtype == 'object'), None)
        num_col = next((c for c in cols if df[c].dtype != 'object'), None)
        if cat_col and num_col and len(df[cat_col].unique()) <= 10:
            return "pie", cat_col, num_col, f"Proportional breakdown of {num_col} by {cat_col}"

    # 3. Categorical + Numeric (Bar)
    cat_cols = [c for c in cols if df[c].dtype == 'object']
    num_cols = [c for c in cols if df[c].dtype != 'object' and 'int' in str(df[c].dtype).lower() or 'float' in str(df[c].dtype).lower()]
    
    if cat_cols and num_cols:
        return "bar", cat_cols[0], num_cols[0], f"{num_cols[0]} by {cat_cols[0]}"
    
    # 4. Two Numeric (Scatter)
    if len(num_cols) >= 2:
        return "scatter", num_cols[0], num_cols[1], f"Relationship: {num_cols[0]} vs {num_cols[1]}"
        
    # Fallback
    x = cols[0]
    y = cols[1] if len(cols) > 1 else cols[0]
    return "bar", x, y, f"Visualization of {y}"

def view_dashboard():
    table_name, _ = get_active_table_info()
    st.title("Data Overview")
    st.caption(f"Visualizing active dataset: `{table_name}`")
    if not os.path.exists(MARKETING_DB_PATH):
        st.warning("Please upload a dataset first.")
        return
        
    conn = sqlite3.connect(MARKETING_DB_PATH)
    try:
        table_name, _ = get_active_table_info()
        df = get_cached_full_df(table_name)
        if df.empty or len(df.columns) <= 1:
            st.warning("Active dataset is empty or invalid.")
            return
            
        # Dynamic KPIs: Search for specific marketing metrics first
        num_cols = df.select_dtypes(include=['number']).columns.tolist()
        cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
        date_cols = [c for c in df.columns if 'date' in c.lower() or 'time' in c.lower()]
        
        # Prioritize "Clicks" and "ROI" for metrics
        priority_metrics = ["Clicks", "ROI", "Conversions", "Spend", "Revenue"]
        found_metrics = [c for c in num_cols if any(p.lower() in c.lower() for p in priority_metrics)]
        display_metrics = (found_metrics + [c for c in num_cols if c not in found_metrics])[:3]

        cols = st.columns(len(display_metrics) if display_metrics else 1)
        for i, col_name in enumerate(display_metrics):
            total = df[col_name].sum()
            cols[i].metric(f"Total {col_name}", f"{total:,.2f}" if isinstance(total, float) else f"{total:,}")
            
        st.divider()
        
        # 1. Performance Trend (Line Chart) if Date exists
        if date_cols and found_metrics:
            metric_target = found_metrics[0]
            fig_df = df.groupby(date_cols[0])[metric_target].sum().reset_index()
            fig = px.line(fig_df, x=date_cols[0], y=metric_target, 
                         title=f"Trend: {metric_target} over time", 
                         template="plotly_dark",
                         color_discrete_sequence=[BRAND_CYAN])
            fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")
            st.divider()

        # 2. Performance by Category (Bar Chart)
        if cat_cols and found_metrics:
            cat_target = cat_cols[0]
            metric_target = found_metrics[0] if found_metrics else num_cols[0]
            fig_df = df.groupby(cat_target)[metric_target].sum().reset_index().sort_values(by=metric_target, ascending=False).head(10)
            fig = px.bar(fig_df, x=cat_target, y=metric_target, 
                         title=f"{metric_target} by {cat_target} (Top 10)", 
                         template="plotly_dark",
                         color_discrete_sequence=[BRAND_CYAN])
            fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")
        elif cat_cols and num_cols:
            # Fallback to generic
            fig_df = df.groupby(cat_cols[0])[num_cols[0]].sum().reset_index()
            fig = px.bar(fig_df, x=cat_cols[0], y=num_cols[0], 
                         title=f"{num_cols[0]} by {cat_cols[0]}", 
                         template="plotly_dark",
                         color_discrete_sequence=[BRAND_CYAN])
            fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Upload a dataset with categorical and numeric columns to see charts.")
            
    except Exception as e:
        st.error(f"Error loading dashboard: {e}")
    finally:
        conn.close()

def view_chatbot():
    st.title("AI Conversational Analyst")
    
    # Sidebar-like column within the main page
    side_col, main_col = st.columns([1, 4])
    
    with side_col:
        st.subheader("Sessions")
        sessions = get_user_sessions(st.session_state.user["id"])
        if st.button("➕ New Chat"):
            st.session_state.active_session_id = create_session(st.session_state.user["id"], "New Analysis")
            st.rerun()
        
        if not sessions:
            st.session_state.active_session_id = create_session(st.session_state.user["id"], "My First Session")
            st.rerun()
            
        if not st.session_state.active_session_id:
            st.session_state.active_session_id = sessions[0][0]
            
        for sid, sname, _ in sessions:
            btn_type = "primary" if sid == st.session_state.active_session_id else "secondary"
            if st.button(sname, key=f"chat_{sid}", type=btn_type):
                st.session_state.active_session_id = sid
                st.rerun()

    with main_col:
        # Model selection toggle at the top of the chat area
        m_col1, m_col2 = st.columns([3, 2])
        with m_col2:
            st.session_state.ai_model = st.radio(
                "AI Analyst Model:",
                ["Gemini 2.0", "Local Llama"],
                index=0 if st.session_state.ai_model == "Gemini 2.0" else 1,
                horizontal=True,
                label_visibility="collapsed"
            )
            st.caption(f"Powering your insights with {st.session_state.ai_model}")

        # Chat history
        messages = get_session_messages(st.session_state.active_session_id)
        chat_placeholder = st.container()
        
        with chat_placeholder:
            for role, content, data_json, chart_type, x_axis, y_axis, title in messages:
                with st.chat_message(role):
                    st.write(content)
                    if data_json:
                        df = pd.DataFrame(json.loads(data_json))
                        if chart_type == "line":
                            fig = px.line(df, x=x_axis, y=y_axis, title=title, template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                        elif chart_type == "pie":
                            fig = px.pie(df, names=x_axis, values=y_axis, title=title, template="plotly_dark")
                        elif chart_type == "scatter":
                            fig = px.scatter(df, x=x_axis, y=y_axis, title=title, template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                        else: # bar
                            fig = px.bar(df, x=x_axis, y=y_axis, title=title, template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                        
                        fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
                        st.plotly_chart(fig, width="stretch")
        
        if prompt := st.chat_input("Ask about your data..."):
            with st.chat_message("user"): st.write(prompt)
            save_message(st.session_state.active_session_id, "user", prompt)
            
            with st.spinner(f"{st.session_state.ai_model} is analyzing..."):
                ctx = [{"role": role, "content": content} for role, content, *_ in messages]
                ctx.append({"role": "user", "content": prompt})
                
                # Refresh table info to be sure
                table_name, _ = get_active_table_info()
                
                # Model switching logic
                if st.session_state.ai_model == "Gemini 2.0":
                    ai_resp = query_gemini(ctx, st.session_state.dataset_schema)
                    if not ai_resp:
                        st.warning("Gemini limit reached! Falling back to Llama.")
                        ai_resp = query_llama(ctx, st.session_state.dataset_schema)
                else:
                    ai_resp = query_llama(ctx, st.session_state.dataset_schema)
                
                if ai_resp:
                    try:
                        sql_query = ai_resp.strip()
                        if "select" not in sql_query.lower():
                            st.error(f"AI returned non-SQL response: {sql_query}")
                            return

                        conn = sqlite3.connect(MARKETING_DB_PATH)
                        # Ensure the query uses the detected table name
                        if table_name not in sql_query.lower() and "dataset_table" in sql_query.lower():
                            sql_query = sql_query.replace("dataset_table", table_name)
                            
                        df_res = pd.read_sql(sql_query, conn)
                        conn.close()
                        
                        if df_res.empty:
                            st.info("Query returned no data.")
                            return

                        # Dynamic Charting
                        chart_type, x_axis, y_axis, title = get_best_chart(df_res)
                        
                        analysis = f"**SQL Executed:** `{sql_query}`"
                        save_message(st.session_state.active_session_id, "assistant", analysis,
                                     data_json=df_res.to_json(orient="records"),
                                     chart_type=chart_type, x_axis=x_axis, y_axis=y_axis, title=title)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to process query: {e}")

def view_datasets():
    st.title("Data Management")
    st.subheader("Upload Any CSV Dataset")
    uploaded_file = st.file_uploader("Upload CSV", type=["csv"])
    
    if uploaded_file:
        if st.button("Process & Import Data"):
            try:
                # 1. ATTEMPT TO READ (Smart Scan)
                # Use latin1 encoding which is more permissive
                import io
                content = uploaded_file.read()
                # Determine encoding and handle bytes
                text_content = content.decode('latin1', errors='ignore')
                lines = text_content.splitlines()
                
                # Find the "real" start of the CSV by looking for a line with multiple commas
                # or a common header keyword like 'date', 'id', 'name'
                start_index = 0
                for i, line in enumerate(lines[:100]): # Scan first 100 lines
                    if ',' in line and any(k in line.lower() for k in ['date', 'id', 'name', 'camp', 'clicks']):
                        start_index = i
                        break
                
                # Re-parse from the identified start
                csv_text = "\n".join(lines[start_index:])
                uploaded_file.seek(0) # Reset just in case
                
                df = pd.read_csv(io.StringIO(csv_text), encoding='latin1', on_bad_lines='skip', sep=',')
                
                if df.empty or len(df.columns) <= 1:
                    # Fallback to standard read if smart scan yields nothing better
                    uploaded_file.seek(0)
                    df = pd.read_csv(uploaded_file, encoding='latin1', on_bad_lines='skip')

                if df.empty:
                    st.error("Uploaded CSV is empty or not a valid CSV format.")
                    return
                
                # Show warning if binary signatures are detected in the original content
                if "bplist00" in text_content[:100]:
                    st.warning("⚠️ This file contains Apple binary metadata (WebArchive). I have attempted to skip the junk and extract the data columns for you.")

                # Clean column names for SQL safety
                import re
                def clean_column_name(name):
                    clean = re.sub(r'[^a-zA-Z0-9_]', '_', str(name)).strip('_')
                    if not clean or clean[0].isdigit():
                        clean = 'col_' + clean
                    return clean

                df.columns = [clean_column_name(c) for c in df.columns]
                
                if len(df.columns) == 0:
                    st.error("No valid columns found after cleaning. Please ensure headers are text-based.")
                    return

                # 2. SUCCESS - NOW REPLACE (Atomic Write)
                conn = sqlite3.connect(MARKETING_DB_PATH)
                # Drop existing to ensure fresh start
                try:
                    conn.execute("DROP TABLE IF EXISTS marketing_campaigns")
                    conn.execute("DROP TABLE IF EXISTS dataset_table")
                except: 
                    pass
                
                df.to_sql("dataset_table", conn, if_exists="replace", index=False)
                conn.commit()
                conn.close()
                st.cache_data.clear() # Clear performance cache for new data
                st.success(f"Successfully imported {len(df)} rows. Dataset is now active.")
                st.rerun()
            except Exception as e:
                st.error(f"Import Error: {e}")
                
    st.divider()
    
    # Recovery option
    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.subheader("Current Data Preview")
    with col_b:
        if st.button("Restore Default Data", help="Recover sample titanic data"):
            sample_data = {
                'Survived': [0, 1, 1, 1, 0, 0],
                'Pclass': [3, 1, 3, 1, 3, 3],
                'Name': ['Braund', 'Cumings', 'Heikkinen', 'Futrelle', 'Allen', 'Moran'],
                'Sex': ['male', 'female', 'female', 'female', 'male', 'male'],
                'Age': [22, 38, 26, 35, 35, 27],
                'Fare': [7.25, 71.28, 7.92, 53.1, 8.05, 8.46]
            }
            df_sample = pd.DataFrame(sample_data)
            conn = sqlite3.connect(MARKETING_DB_PATH)
            df_sample.to_sql("marketing_campaigns", conn, if_exists="replace", index=False)
            conn.close()
            st.cache_data.clear() # Clear performance cache for new data
            st.success("Default data restored!")
            st.rerun()

    if os.path.exists(MARKETING_DB_PATH):
        conn = sqlite3.connect(MARKETING_DB_PATH)
        try:
            table_name, _ = get_active_table_info()
            df_view = pd.read_sql(f"SELECT * FROM {table_name} LIMIT 10", conn)
            st.dataframe(df_view, width="stretch")
            if not st.session_state.dataset_schema:
                # Re-sync if session cleared
                st.session_state.dataset_cols = list(df_view.columns)
                st.session_state.dataset_schema = f"Table: {table_name}, Columns: {', '.join(st.session_state.dataset_cols)}"
        except:
            st.info("No valid data table found. Please upload a dataset.")
        finally:
            conn.close()
    else:
        st.info("No database found.")

def view_analytics():
    table_name, _ = get_active_table_info()
    st.title("Deep Dive Analytics")
    st.caption(f"Analyzing dataset: `{table_name}`")
    if not os.path.exists(MARKETING_DB_PATH):
        st.warning("Please upload a dataset first.")
        return
        
    conn = sqlite3.connect(MARKETING_DB_PATH)
    try:
        df = get_cached_full_df(table_name)
        if df.empty:
            st.warning("Active dataset is empty.")
            return

        # 1. Filter technical columns
        exclude_cols = ['websource', 'mimetype', 'filetype', 'index', 'id', 'serial']
        plot_cols = [c for c in df.columns if c.lower() not in exclude_cols]
        
        # 2. Detect column types
        num_cols = df[plot_cols].select_dtypes(include=['number']).columns.tolist()
        cat_cols = df[plot_cols].select_dtypes(include=['object', 'category']).columns.tolist()
        # Some columns might still be strings but represent dates
        date_cols = df[plot_cols].select_dtypes(include=['datetime']).columns.tolist()
        
        if not date_cols:
            # Simple heuristic for date columns missed by auto-detection
            date_cols = [c for c in plot_cols if any(k in c.lower() for k in ['date', 'time', 'timestamp'])]

        # --- TOP METRICS ---
        st.subheader("📊 Key Metrics")
        m_cols = st.columns(4)
        m_cols[0].metric("Total Records", f"{len(df):,}")
        
        # Add averages/sums for first few numeric columns
        for i, col in enumerate(num_cols[:3]):
            try:
                avg_val = df[col].mean()
                # Format nicely
                if i+1 < 4:
                    label = f"Average {col}"
                    if avg_val > 1000000:
                        val_str = f"{avg_val/1000000:.1f}M"
                    elif avg_val > 1000:
                        val_str = f"{avg_val:,.0f}"
                    else:
                        val_str = f"{avg_val:.2f}"
                    m_cols[i+1].metric(label, val_str)
            except:
                pass

        st.divider()

        # --- DISTRIBUTIONS (Numeric) ---
        if num_cols:
            st.subheader("📈 Numeric Distributions")
            d_cols = st.columns(2)
            for i, col in enumerate(num_cols[:4]):
                with d_cols[i % 2]:
                    fig = px.histogram(df, x=col, title=f"Distribution of {col}", 
                                       template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", 
                                      xaxis_title=col, yaxis_title="Frequency")
                    st.plotly_chart(fig, use_container_width=True)
            st.divider()

        # --- CATEGORICAL INSIGHTS ---
        if cat_cols:
            st.subheader("🗂️ Top Categories")
            c_cols = st.columns(2)
            for i, col in enumerate(cat_cols[:4]):
                with c_cols[i % 2]:
                    # Value counts
                    counts = df[col].value_counts().reset_index().head(10)
                    counts.columns = [col, 'Count']
                    fig = px.bar(counts, x=col, y='Count', title=f"Value Counts: {col} (Top 10)", 
                                 template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                      xaxis_title=col, yaxis_title="Count")
                    st.plotly_chart(fig, use_container_width=True)
            st.divider()

        # --- TIME TRENDS ---
        # Try to find a real date column if date_cols heuristic failed
        real_date_col = None
        for col in date_cols:
            try:
                temp_series = pd.to_datetime(df[col], errors='coerce')
                if temp_series.notnull().any():
                    real_date_col = col
                    break
            except:
                continue

        if real_date_col:
            st.subheader("📅 Time Trends")
            df_time = df.copy()
            df_time[real_date_col] = pd.to_datetime(df_time[real_date_col], errors='coerce')
            df_time = df_time.dropna(subset=[real_date_col])
            
            if not df_time.empty:
                # Group by date for record counts
                df_time['DateOnly'] = df_time[real_date_col].dt.date
                trend = df_time.groupby('DateOnly').size().reset_index(name='Records')
                fig = px.line(trend, x='DateOnly', y='Records', title=f"Activity Trend over {real_date_col}", 
                              template="plotly_dark", color_discrete_sequence=[BRAND_CYAN])
                fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                  xaxis_title="Date", yaxis_title="Number of Records")
                st.plotly_chart(fig, use_container_width=True)
        elif not num_cols and not cat_cols:
            st.info("No numeric or categorical columns found for visualization.")

    except Exception as e:
        st.error(f"Analytics Error: {e}")
    finally:
        conn.close()

def view_profile():
    st.title("User Profile")
    stats = get_user_stats(st.session_state.user["id"])
    st.write(f"**Name:** {st.session_state.user['name']}")
    st.write(f"**Email:** {st.session_state.user['email']}")
    st.write(f"**Joined:** {stats['joined'].split('T')[0]}")
    st.metric("Total Sessions", stats["sessions"])

# --- MAIN ROUTER ---
if not st.session_state.user:
    view_login()
else:
    render_top_nav()
    
    if st.session_state.page == "Dashboard":
        view_dashboard()
    elif st.session_state.page == "Chatbot":
        view_chatbot()
    elif st.session_state.page == "Datasets":
        view_datasets()
    elif st.session_state.page == "Analytics":
        view_analytics()
    elif st.session_state.page == "Profile":
        view_profile()
