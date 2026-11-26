"""Census chat.

One process: this page runs the graph. From this folder, with the virtual environment active:

    streamlit run apps/chat.py
"""

import logging
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from census.auth import credentials_match
from census.lib.messages import escape_dollars
from census.replies import COULD_NOT_COMPLETE
from census.run import answer_of, run_turn
from census.settings import settings

log = logging.getLogger(__name__)


def remember(role: str, content: str) -> None:
    if not content:
        return
    messages = st.session_state.messages
    if messages and messages[-1]["role"] == role and messages[-1]["content"] == content:
        return
    messages.append({"role": role, "content": content})


def init_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []
        st.session_state.thread_id = None
        st.session_state.logged_in = False
        st.session_state.username = ""


def login_page() -> None:
    st.title("Census")
    if not settings.app_username or not settings.app_password:
        st.error("Set APP_USERNAME and APP_PASSWORD in .env, then restart the app.", title="Login is not configured")
        st.stop()
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in", width="stretch")
    if submitted:
        if credentials_match(username.strip(), password):
            st.session_state.logged_in = True
            st.session_state.username = username.strip()
            st.rerun()
        st.error("Those credentials are not valid.", title="Could not log in")
    st.stop()


def sidebar() -> None:
    st.sidebar.caption(f"Signed in as {st.session_state.username}")
    if st.sidebar.button("New chat", width="stretch"):
        st.session_state.messages = []
        st.session_state.thread_id = None
        st.rerun()
    if st.sidebar.button("Log out", width="stretch"):
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.messages = []
        st.session_state.thread_id = None
        st.rerun()
    if st.session_state.thread_id:
        st.sidebar.caption(f"Thread {st.session_state.thread_id}")
    else:
        st.sidebar.caption("A thread is created with the first message.")


def send_message(text: str) -> None:
    if not st.session_state.thread_id:
        st.session_state.thread_id = str(uuid.uuid4())
    state = run_turn(st.session_state.thread_id, st.session_state.username, text)
    remember("assistant", answer_of(state))


st.set_page_config(page_title="Census", page_icon=":material/forum:")
init_state()

if not st.session_state.logged_in:
    login_page()

st.title("Census")
sidebar()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(escape_dollars(message["content"]))

prompt = st.chat_input("Ask about the US census", submit_mode="disable")
if prompt:
    remember("user", prompt)
    with st.chat_message("user"):
        st.markdown(escape_dollars(prompt))
    try:
        with st.spinner("Looking through the census data"):
            send_message(prompt)
    except Exception:
        log.exception("census turn failed")
        remember("assistant", COULD_NOT_COMPLETE)
    st.rerun()
