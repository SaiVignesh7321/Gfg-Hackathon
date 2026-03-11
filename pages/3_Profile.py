import streamlit as st
from utils.db_manager import get_user_stats

st.set_page_config(page_title="InsightGPT - Profile", layout="wide", page_icon="👤")

if "user" not in st.session_state:
    st.warning("Please login to view your profile.")
    st.stop()

user = st.session_state.user
stats = get_user_stats(user["id"])

st.title("👤 My Profile")

col1, col2 = st.columns([1, 2])

with col1:
    st.image("https://ui-avatars.com/api/?name=" + user["name"] + "&background=random&size=128", caption="User Avatar")
    st.markdown(f"### {user['name']}")
    st.write(f"📧 {user['email']}")
    if st.button("Logout", type="primary"):
        del st.session_state.user
        st.switch_page("app.py")

with col2:
    st.subheader("Account Statistics")
    m_col1, m_col2 = st.columns(2)
    m_col1.metric("Total Chat Sessions", stats["sessions"])
    m_col2.metric("Joined Since", stats["joined"].split("T")[0])
    
    st.divider()
    st.subheader("Security")
    st.info("Password updates and security settings will be available in the next version.")
    
    st.divider()
    st.subheader("Data Export")
    st.button("Export All Chat History (JSON)", disabled=True)
    st.caption("Exporting data is coming soon.")
