import streamlit as st
from utils.db_manager import login_user, signup_user

st.set_page_config(page_title="InsightGPT - Login", layout="centered", page_icon="🔐")

st.title("🔐 Join InsightGPT")

tab1, tab2 = st.tabs(["Login", "Sign Up"])

with tab1:
    st.header("Welcome Back")
    login_email = st.text_input("Email", key="l_email")
    login_password = st.text_input("Password", type="password", key="l_pass")
    
    if st.button("Login", type="primary", use_container_width=True):
        user = login_user(login_email, login_password)
        if user:
            st.session_state.user = user
            st.success(f"Welcome, {user['name']}!")
            st.switch_page("pages/1_Chatbot.py")
        else:
            st.error("Invalid email or password.")

with tab2:
    st.header("Create Account")
    new_name = st.text_input("Full Name")
    new_email = st.text_input("Email", key="s_email")
    new_password = st.text_input("Password", type="password", key="s_pass")
    confirm_password = st.text_input("Confirm Password", type="password")
    
    if st.button("Sign Up", type="primary", use_container_width=True):
        if not new_name or not new_email or not new_password:
            st.error("Please fill in all fields.")
        elif new_password != confirm_password:
            st.error("Passwords do not match.")
        else:
            success, msg = signup_user(new_name, new_email, new_password)
            if success:
                st.success("Account created! You can now log in.")
            else:
                st.error(msg)
