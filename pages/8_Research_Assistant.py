"""Local research assistant page renderer."""

import streamlit as st

from modules.research_assistant import ResearchAssistant


def render_research_assistant(context: dict) -> None:
    st.markdown('<div class="terminal-eyebrow">Local research copilot</div>', unsafe_allow_html=True)
    st.title("AI Stock Research Assistant")
    st.caption("Rule-based local assistant using only available StockSense AI data. It is not financial advice and does not use a paid LLM.")
    if "assistant_messages" not in st.session_state:
        st.session_state.assistant_messages = []
    chips = st.columns(4)
    suggested = ["How reliable is this prediction?", "What market regime is active?", "What is my portfolio worth?", "Which backtest strategy performed best?"]
    for column, prompt in zip(chips, suggested):
        if column.button(prompt, key=f"assistant_chip_{prompt}"):
            st.session_state.assistant_question = prompt
    question = st.text_input("Ask a research question", placeholder="Why is this stock predicted to increase?", key="assistant_question")
    clear = st.button("Clear chat", key="assistant_clear")
    if clear:
        st.session_state.assistant_messages = []
        st.rerun()
    if st.button("Ask assistant", type="primary"):
        prompt = question.strip()
        if not prompt:
            st.warning("Enter a question or choose an example.")
        else:
            answer = ResearchAssistant(context).answer(prompt)
            st.session_state.assistant_messages.extend([{"role": "user", "content": prompt}, {"role": "assistant", "content": answer}])
    for message in st.session_state.assistant_messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])


def main() -> None:
    render_research_assistant({})
