import pandas as pd
import pytest

from grading_app.core import DataValidationError, lookup_student, replace_database


def valid_rows():
    return pd.DataFrame([
        {"sid": "s1", "dept": "컴퓨터", "mid": 35, "fin": 36, "absent": 0, "hw": 9, "name": "홍길동"},
        {"sid": "s2", "dept": "컴퓨터", "mid": 30, "fin": 31, "absent": 1, "hw": 8, "name": "김학생"},
    ])


def test_lookup_requires_matching_saved_name(tmp_path):
    db = tmp_path / "stat2030.db"
    replace_database(valid_rows(), db)
    assert lookup_student(db, "s1", "홍길동")["sid"] == "s1"
    assert lookup_student(db, "s1", "다른 이름") is None
    assert lookup_student(db, "없는학번", "홍길동") is None


def test_invalid_reimport_keeps_existing_database_unchanged(tmp_path):
    db = tmp_path / "stat2030.db"
    replace_database(valid_rows(), db)
    bad = valid_rows()
    bad.loc[0, "hw"] = 11
    with pytest.raises(DataValidationError):
        replace_database(bad, db)
    assert lookup_student(db, "s1", "홍길동") is not None
    assert lookup_student(db, "s2", "김학생") is not None


def test_lookup_without_name_column_does_not_expose_record(tmp_path):
    import sqlite3

    db = tmp_path / "stat2030.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE students (sid TEXT PRIMARY KEY, dept TEXT, mid REAL, fin REAL, absent INTEGER, att INTEGER, hw REAL, total REAL, rank INTEGER, grade TEXT)")
        conn.execute("INSERT INTO students VALUES ('s1', '컴퓨터', 35, 36, 0, 10, 9, 90, 1, 'A')")
    assert lookup_student(db, "s1", "입력한 임의 이름") is None
