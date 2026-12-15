import pandas as pd

from pages.Stock_Explorer import normalize_row_range, visible_row_slice


def _frame(rows):
    return pd.DataFrame({"Close": range(rows)}, index=pd.date_range("2026-01-01", periods=rows, freq="D"))


def test_visible_row_slice_returns_selected_inclusive_range():
    frame = _frame(100)
    result = visible_row_slice(frame, (21, 40))
    assert len(result) == 20
    assert result.iloc[0]["Close"] == 20
    assert result.iloc[-1]["Close"] == 39


def test_visible_row_slice_handles_small_data_and_clamps_bounds():
    frame = _frame(10)
    result = visible_row_slice(frame, (0, 50))
    assert len(result) == 10
    assert visible_row_slice(frame, None).equals(frame)


def test_visible_row_slice_handles_empty_data():
    frame = _frame(0)
    result = visible_row_slice(frame, (1, 2))
    assert result.empty


def test_visible_row_slice_handles_one_row_data():
    frame = _frame(1)
    result = visible_row_slice(frame, (1, 1))
    assert len(result) == 1


def test_visible_row_slice_handles_two_row_data():
    frame = _frame(2)
    result = visible_row_slice(frame, (2, 2))
    assert len(result) == 1
    assert result.iloc[0]["Close"] == 1


def test_visible_row_slice_handles_large_data():
    frame = _frame(1_000)
    result = visible_row_slice(frame, (751, 1_000))
    assert len(result) == 250
    assert result.iloc[0]["Close"] == 750


def test_range_slider_value_is_a_bounded_tuple():
    assert normalize_row_range((10, 3), 20) == (3, 10)
    assert normalize_row_range((0, 99), 20) == (1, 20)


def test_legacy_single_value_session_state_is_converted_to_range():
    assert normalize_row_range(7, 20) == (1, 7)
    assert normalize_row_range(7, 1) == (1, 1)
