import streamlit as st

def apply_custom_css():
    st.markdown("""
        <style>
        .stChatMessage { border-radius: 20px; margin-bottom: 15px; }
        [data-testid="stSidebar"] { background-color: #f0f2f6; border-right: 1px solid #ddd; }
        .stMarkdown h1 { color: #1E3A8A; }
        </style>
    """, unsafe_allow_html=True)