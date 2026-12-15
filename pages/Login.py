"""Compact sign-in and account registration screen."""

import streamlit as st

from modules.authentication import AuthManager, AuthenticationError
from modules.ui_components import inject_theme


def _auth_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp { background: #080D18; }
        [data-testid="stHeader"] { background: transparent; }
        .block-container { max-width: 100%; min-height: 100vh; padding: 0 1rem 2rem; }
        .st-key-auth-card {
            max-width: 460px; margin: 7vh auto 0; padding: 2rem 2.25rem 1.75rem;
            background: #121D2E; border: 1px solid #243248; border-radius: 18px;
            box-shadow: 0 24px 70px rgba(0, 0, 0, .34);
        }
        .auth-brand { text-align: center; margin-bottom: 1.35rem; }
        .auth-brand img { width: 210px; max-width: 75%; }
        .auth-brand-name { color: #F8FAFC; font-size: 1.05rem; font-weight: 750; letter-spacing: .08em; }
        .auth-tagline { color: #94A3B8; font-size: .82rem; margin-top: .35rem; }
        .auth-heading { color: #F8FAFC; font-size: 1.45rem; font-weight: 700; margin: .2rem 0 .25rem; }
        .auth-help { color: #94A3B8; font-size: .88rem; margin-bottom: 1.15rem; }
        .auth-footer { color: #64748B; font-size: .76rem; text-align: center; margin-top: 1.25rem; }
        .st-key-auth-card .stTextInput > div > div { background: #0D1422; border-color: #243248; }
        .st-key-auth-card button[kind="primary"] { min-height: 2.65rem; }
        @media (max-width: 600px) {
            .st-key-auth-card { margin-top: 2vh; padding: 1.5rem 1.1rem 1.35rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _brand() -> None:
    st.markdown('<div class="auth-brand">', unsafe_allow_html=True)
    st.image("assets/stocksense_logo.svg", width=210)
    st.markdown(
        '<div class="auth-brand-name">STOCKSENSE AI</div><div class="auth-tagline">Intelligent Markets. Explainable Decisions.</div></div>',
        unsafe_allow_html=True,
    )


def _registration(auth: AuthManager) -> None:
    st.markdown('<div class="auth-heading">Create a new account</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-help">Set up your secure workspace to explore the market.</div>', unsafe_allow_html=True)
    full_name = st.text_input("Full name", key="register_full_name", placeholder="Aarav Sharma")
    username = st.text_input("Username", key="register_username", placeholder="aarav.sharma")
    email = st.text_input("Email", key="register_email", placeholder="you@example.com")
    password = st.text_input("Password", type="password", key="register_password", help="Use at least 8 characters.")
    confirm = st.text_input("Confirm password", type="password", key="register_confirm")
    if st.button("Create account", type="primary", use_container_width=True, key="register_submit"):
        try:
            role = "admin" if auth.user_count() == 0 else "user"
            auth.register_user(full_name, username, email, password, confirm, role=role)
            st.session_state.registration_success = True
            st.session_state.auth_view = "signin"
            st.rerun()
        except AuthenticationError as exc:
            st.error(str(exc))
    if st.button("Back to sign in", use_container_width=True, key="back_to_signin"):
        st.session_state.auth_view = "signin"
        st.rerun()


def _sign_in(auth: AuthManager) -> None:
    st.markdown('<div class="auth-heading">Welcome back</div>', unsafe_allow_html=True)
    st.markdown('<div class="auth-help">Sign in to your StockSense AI workspace.</div>', unsafe_allow_html=True)
    username = st.text_input("Username or email", key="login_username", placeholder="you@example.com")
    password = st.text_input("Password", type="password", key="login_password")
    if st.button("Sign in", type="primary", use_container_width=True, key="login_submit"):
        if not username.strip() or not password:
            st.error("Enter your username or email and password.")
        else:
            with st.spinner("Verifying credentials..."):
                user = auth.authenticate(username, password)
            if user is None:
                st.error("Invalid username or password.")
            else:
                st.session_state.authenticated = True
                st.session_state.user = user
                st.rerun()
    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)
    if st.button("Create a new account", use_container_width=True, key="open_registration"):
        st.session_state.auth_view = "register"
        st.rerun()
    st.caption("Password recovery is administrator-controlled for this local prototype.")


def render_login() -> None:
    inject_theme()
    _auth_styles()
    auth = AuthManager()
    with st.container(key="auth-card"):
        _brand()
        if st.session_state.pop("registration_success", False):
            st.success("Account created successfully. You can now sign in.")
        if st.session_state.get("auth_view", "signin") == "register":
            _registration(auth)
        else:
            _sign_in(auth)
        st.markdown('<div class="auth-footer">Local-first market research and paper trading</div>', unsafe_allow_html=True)
