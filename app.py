import streamlit as st
from utils.llm_handler import TalentScoutBot

st.set_page_config(page_title="TalentScout AI", page_icon="🎯", layout="wide")

# Ensure bot is initialized only once
if "bot" not in st.session_state:
    try:
        st.session_state.bot = TalentScoutBot()
        st.session_state.messages = []
        # Initial Greeting
        initial_msg = st.session_state.bot.process_input("")
        st.session_state.messages.append({"role": "assistant", "content": initial_msg})
    except Exception as e:
        st.error(f"Failed to connect to OpenAI: {e}")
        st.info("Check if your API key is correct and you have credits in your OpenAI account.")
        st.stop()

st.title("💼 TalentScout Hiring Assistant")

# Sidebar logic remains mostly same, but add a safety check
with st.sidebar:
    st.header("Progress")
    for field, value in st.session_state.bot.candidate.items():
        if field == "tech_stack":
            completed = any(v for v in value.values() if v)
        else:
            completed = value is not None
        st.write(f"{'✅' if completed else '⚪'} {field.replace('_', ' ').title()}")

# Chat display
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User Input
if prompt := st.chat_input("Type here..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        # Wrap in try/except to catch mid-conversation quota issues
        try:
            response = st.session_state.bot.process_input(prompt)
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})
        except Exception as e:
            st.error(f"An error occurred: {e}")