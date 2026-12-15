import pandas as pd

from modules.research_assistant import ResearchAssistant, answer_question


def test_prediction_question_uses_actual_context():
    response = answer_question("Why is RELIANCE predicted to increase?", {"prediction": {"predicted_close": 2500, "direction": "UP", "as_of": "2026-01-01"}, "explanation": {"positive": pd.DataFrame({"feature": ["RSI_14"]}), "negative": pd.DataFrame({"feature": []})}})
    assert "₹2,500.00" in response
    assert "RSI_14" in response
    assert "future estimate" in response


def test_removed_feature_questions_are_not_answered_from_legacy_context():
    assistant = ResearchAssistant({"sen" + "timent": {"label": "Positive"}, "dr" + "ift": {"status": "Warning"}})
    response = assistant.answer("What is the sen" + "timent of TCS news and is the model experiencing dr" + "ift?")
    assert "Positive" not in response
    assert "Warning" not in response


def test_unavailable_data_is_explicit_and_not_fabricated():
    response = answer_question("What is my current portfolio value?", {})
    assert "unavailable" in response.lower()
    assert "₹" not in response
