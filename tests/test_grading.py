import pandas as pd
import pytest

from grading_app.core import DataValidationError, prepare_grades


def rows():
    return pd.DataFrame([
        {"sid": "003", "dept": "A", "mid": 40, "fin": 40, "absent": 0, "hw": 10, "name": "나"},
        {"sid": "001", "dept": "A", "mid": 40, "fin": 40, "absent": 0, "hw": 10, "name": "가"},
        {"sid": "002", "dept": "B", "mid": 20, "fin": 20, "absent": 6, "hw": 0, "name": "다"},
        {"sid": "004", "dept": "B", "mid": 30, "fin": 30, "absent": 2, "hw": 8, "name": "라"},
    ])


def test_att_rank_and_grade_caps_with_forced_fail():
    result = prepare_grades(rows()).set_index("sid")
    assert result.loc["001", "rank"] == 1
    assert result.loc["003", "rank"] == 2
    assert result.loc["002", "att"] == 0
    assert result.loc["002", "grade"] == "F"
    assert result.loc["001", "grade"] == "A"
    assert result.loc["004", "grade"] == "C"
    assert result.loc["003", "grade"] == "B"


def test_validation_identifies_bad_rows_and_duplicate_sid():
    bad = rows()
    bad.loc[1, "sid"] = "003"
    bad.loc[2, "mid"] = 41
    with pytest.raises(DataValidationError) as error:
        prepare_grades(bad)
    message = str(error.value)
    assert "중복" in message
    assert "mid" in message


def test_name_column_is_required_and_preserved():
    with pytest.raises(DataValidationError, match="name"):
        prepare_grades(rows().drop(columns="name"))
    assert "name" in prepare_grades(rows()).columns


def test_small_cohort_floor_boundaries_and_tie_order():
    data = pd.DataFrame([
        {"sid": str(i), "name": f"학생{i}", "dept": "x", "mid": 20, "fin": 20, "absent": 0, "hw": 5}
        for i in range(1, 21)
    ])
    result = prepare_grades(data)
    assert result["grade"].value_counts().to_dict() == {"B": 8, "C": 5, "A": 6, "F": 1}
    assert result.iloc[0]["sid"] == "1"
    assert result.iloc[0]["rank"] == 1
