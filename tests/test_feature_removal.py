from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_removed_pages_and_integrations_are_not_registered():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "News " + "Intelligence" not in app
    assert "Model " + "Performance" not in app
    assert "sen" + "timent_analysis" not in app
    assert "dr" + "ift_monitor" not in app
    assert not (ROOT / "pages" / ("3_" + "News" + "_Intelligence.py")).exists()
    assert not (ROOT / "pages" / ("7_" + "Model_Performance.py")).exists()


def test_no_removed_feature_modules_remain():
    assert not (ROOT / "modules" / ("sen" + "timent_analysis.py")).exists()
    assert not (ROOT / "modules" / ("dr" + "ift_monitor.py")).exists()


def test_core_navigation_contains_eight_remaining_pages():
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    for title in (
        "Executive Dashboard", "Market Overview", "Stock Explorer", "AI Stock Prediction",
        "Explainable AI", "Virtual Trading", "Backtesting", "Research Assistant",
    ):
        assert f'title="{title}"' in app


def test_research_assistant_has_no_removed_feature_dependencies():
    source = (ROOT / "modules" / "research_assistant.py").read_text(encoding="utf-8").casefold()
    assert "sen" + "timent" not in source
    assert "dr" + "ift" not in source
    assert "re" + "train" not in source
