"""StockSense AI multipage application shell."""

from __future__ import annotations

import importlib
from datetime import date, timedelta

import streamlit as st

from config import SUPPORTED_MARKETS, SUPPORTED_STOCKS, ensure_directories
from modules.authentication import AuthManager, is_authenticated, logout
from modules.confidence_engine import ConformalIntervalEngine
from modules.model_workflow import next_day_prediction, train_workflow
from modules.page_context import current_market_data, selected_symbol
from modules.regime_detection import detect_market_regime
from modules.ui_components import inject_theme
from modules.virtual_trading import VirtualTradingEngine

ensure_directories()
st.set_page_config(page_title="StockSense AI", page_icon="assets/stocksense_icon.svg", layout="wide", initial_sidebar_state="expanded")
inject_theme()

market_overview = importlib.import_module("pages.1_Market_Overview").render_market_overview
explainable_ai = importlib.import_module("pages.4_Explainable_AI").render_explainable_ai
virtual_trading = importlib.import_module("pages.5_Virtual_Trading").render_virtual_trading
backtesting = importlib.import_module("pages.6_Backtesting").render_backtesting
research_assistant = importlib.import_module("pages.8_Research_Assistant").render_research_assistant
executive_dashboard = importlib.import_module("pages.0_Executive_Dashboard").render_executive_dashboard
stock_explorer = importlib.import_module("pages.Stock_Explorer").render_stock_explorer
render_login = importlib.import_module("pages.Login").render_login

SYMBOLS = SUPPORTED_STOCKS + SUPPORTED_MARKETS


def _show_data_error(metadata: dict) -> bool:
    if metadata.get("status") == "error":
        st.error(f"{metadata.get('source', 'Market data')} unavailable: {metadata.get('error', 'unknown error')}")
        st.info("Use Data Center to upload a real CSV with Date, Open, High, Low, Close and Volume columns.")
        return True
    if metadata.get("status") == "fallback":
        st.warning(f"Using {metadata.get('source', 'local fallback')}: {metadata.get('error', 'live retrieval was unavailable.')}")
    return False


def _workflow_or_message(frame):
    if frame is None or frame.empty:
        st.info("A real historical dataset is required for model analysis.")
        return None
    if len(frame) < 80:
        st.info("At least 80 clean rows are recommended before training the model comparison.")
        return None
    with st.spinner("Training chronological models..."):
        return train_workflow(frame[["Open", "High", "Low", "Close", "Volume"]])


def _market_page():
    frame, metadata = current_market_data()
    if not _show_data_error(metadata):
        market_overview(selected_symbol(), frame)


def _executive_page():
    frame, metadata = current_market_data()
    if not _show_data_error(metadata):
        executive_dashboard(selected_symbol(), frame, SYMBOLS)


def _explorer_page():
    frame, metadata = current_market_data()
    if not _show_data_error(metadata):
        stock_explorer(selected_symbol(), frame, SYMBOLS)


def _prediction_page():
    frame, metadata = current_market_data()
    if _show_data_error(metadata):
        return
    workflow = _workflow_or_message(frame)
    if workflow:
        importlib.import_module("pages.2_AI_Prediction").render_ai_prediction(selected_symbol(), frame, workflow)


def _explanation_page():
    frame, metadata = current_market_data()
    if _show_data_error(metadata):
        return
    explainable_ai(selected_symbol(), frame, None)


def _trading_page():
    frame, metadata = current_market_data()
    if not _show_data_error(metadata):
        virtual_trading(selected_symbol(), frame, SYMBOLS)


def _backtest_page():
    frame, metadata = current_market_data()
    if not _show_data_error(metadata):
        backtesting(selected_symbol(), frame)


def _assistant_page():
    frame, metadata = current_market_data()
    if _show_data_error(metadata):
        return
    workflow = _workflow_or_message(frame)
    if not workflow:
        research_assistant({})
        return
    prediction = next_day_prediction(workflow, frame[["Open", "High", "Low", "Close", "Volume"]])
    regime = detect_market_regime(frame)
    latest_price = float(frame["Close"].iloc[-1])
    portfolio = VirtualTradingEngine().snapshot({selected_symbol(): latest_price})
    interval = None
    model = workflow["regression_models"].get(workflow["best_regression"])
    engine = ConformalIntervalEngine(0.90)
    if model is not None and engine.try_fit(model, workflow["split"]["X_validation"], workflow["split"]["y_close_validation"])["status"] == "success":
        lower, upper = engine.predict_interval(prediction["predicted_close"])
        interval = {"lower": lower, "upper": upper, "coverage": 0.90}
    research_assistant({"prediction": {**prediction, "as_of": str(frame.index[-1])[:10]}, "regime": regime, "portfolio": portfolio, "interval": interval})


def _sidebar():
    st.sidebar.image("assets/stocksense_logo.svg", use_container_width=True)
    user = st.session_state.get("user", {})
    st.sidebar.caption(f"Signed in as {user.get('username', 'user')}")
    default = st.session_state.get("selected_symbol", "RELIANCE.NS")
    selected = st.sidebar.selectbox("Active instrument", SYMBOLS, index=SYMBOLS.index(default) if default in SYMBOLS else 0, key="instrument_selector")
    st.session_state.selected_symbol = selected
    st.session_state.start_date = st.sidebar.date_input("History start", value=st.session_state.get("start_date", date.today() - timedelta(days=365 * 5)), key="history_start")
    st.session_state.end_date = st.sidebar.date_input("History end", value=st.session_state.get("end_date", date.today()), key="history_end")
    st.session_state.refresh_data = st.sidebar.checkbox("Ignore fresh cache", value=False, key="refresh_selector")
    st.session_state.experience_mode = st.sidebar.radio("Experience mode", ["Beginner", "Advanced"], index=0, key="experience_mode_selector", help="Beginner mode explains results in plain English. Advanced mode exposes detailed calculations.")
    upload = st.sidebar.file_uploader("Real CSV fallback", type=["csv"], key="market_upload")
    if upload is not None:
        st.session_state.uploaded_csv_bytes = upload.getvalue()
    st.sidebar.divider()
    if st.sidebar.button("Log out", use_container_width=True):
        logout()
        st.rerun()


def main() -> None:
    AuthManager()
    if not is_authenticated():
        navigation = st.navigation([st.Page(render_login, title="Sign in", url_path="login")], position="hidden")
        navigation.run()
        return
    _sidebar()
    navigation = st.navigation({
        "HOME": [st.Page(_executive_page, title="Executive Dashboard", url_path="executive-dashboard")],
        "MARKETS": [st.Page(_market_page, title="Market Overview", url_path="market-overview"), st.Page(_explorer_page, title="Stock Explorer", url_path="stock-explorer")],
        "INTELLIGENCE": [st.Page(_prediction_page, title="AI Stock Prediction", url_path="ai-prediction"), st.Page(_explanation_page, title="Explainable AI", url_path="explainable-ai")],
        "PORTFOLIO": [st.Page(_trading_page, title="Virtual Trading", url_path="virtual-trading")],
        "RESEARCH": [st.Page(_backtest_page, title="Backtesting", url_path="backtesting"), st.Page(_assistant_page, title="Research Assistant", url_path="research-assistant")],
    })
    navigation.run()


main()
