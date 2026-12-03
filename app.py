from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from grading_app.core import GRADE_ORDER, initialize_database, load_students, lookup_student

PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "data" / "stat2030.db"
SOURCE_PATH = PROJECT_DIR / "data" / "scr.csv"

st.set_page_config(page_title="성적 조회", page_icon="📘", layout="centered")
st.markdown("""
<style>
:root { --fresh-mint: #39bfa3; --fresh-blue: #5b9ee5; --fresh-ink: #20334a; }
.stApp { background: linear-gradient(180deg, #f3fbf9 0%, #f8fbff 52%, #ffffff 100%); color: var(--fresh-ink); }
h1, h2, h3 { color: #214b58; }
div[data-testid="stMetric"] { background: #ffffff; border: 1px solid #dcefeb; border-radius: 16px; padding: 16px 18px; box-shadow: 0 5px 18px rgba(37, 112, 111, .07); }
.stButton > button, .stFormSubmitButton > button { border-radius: 10px; border: 0; background: linear-gradient(90deg, #39bfa3, #55a9dc); color: white; font-weight: 700; }
</style>
""", unsafe_allow_html=True)
st.title("STAT2030 성적 조회")
st.caption("성적 분포를 확인하고, 학번과 이름으로 개인 성적을 조회하세요.")

if "query_result" not in st.session_state:
    st.session_state.query_result = None
if "query_error" not in st.session_state:
    st.session_state.query_error = None


def clear_lookup() -> None:
    st.session_state.query_result = None
    st.session_state.query_error = None
    st.session_state.sid_input = ""
    st.session_state.name_input = ""

if not DB_PATH.exists():
    initialize_database(DB_PATH)
    st.info("데이터베이스 테이블을 새로 준비했습니다.")

if not SOURCE_PATH.exists():
    st.warning(f"성적 데이터 파일이 없습니다: {SOURCE_PATH}")
    st.code("기본 원본 경로는 data/scr.csv입니다. 파일을 지정 위치에 넣은 뒤 다음 명령을 실행하세요.", language=None)
    st.code("uv run python -m grading_app.ingest", language="bash")
    st.stop()

students = load_students(DB_PATH)
if students.empty:
    st.warning("데이터베이스에 조회할 학생 성적이 없습니다. 원본 파일을 검증한 뒤 데이터를 적재해 주세요.")
    st.code("uv run python -m grading_app.ingest", language="bash")
    st.stop()

st.subheader("등급별 분포")
counts = students["grade"].value_counts().reindex(GRADE_ORDER, fill_value=0)
grade_data = pd.DataFrame({"등급": GRADE_ORDER, "학생 수": [int(counts[g]) for g in GRADE_ORDER]})
grade_chart = (
    alt.Chart(grade_data)
    .mark_bar(size=22, cornerRadiusTopLeft=7, cornerRadiusTopRight=7)
    .encode(
        x=alt.X("등급:N", sort=GRADE_ORDER, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("학생 수:Q", title="학생 수", scale=alt.Scale(domainMin=0)),
        color=alt.Color("등급:N", scale=alt.Scale(domain=GRADE_ORDER, range=["#36b99b", "#62b7c9", "#80a8df", "#f2a28c"]), legend=None),
        tooltip=["등급:N", "학생 수:Q"],
    )
    .properties(height=230)
)
st.altair_chart(grade_chart, use_container_width=True)

st.subheader("총점 분포")
bin_edges = list(range(0, 111, 10))
labels = [f"{start}–{start + 9}" for start in range(0, 100, 10)] + ["100"]
scores = pd.to_numeric(students["total"], errors="coerce")
bin_indices = (scores // 10).clip(upper=10).astype(int)
hist_data = pd.DataFrame({"총점 구간": labels, "학생 수": [int((bin_indices == i).sum()) for i in range(11)]})
hist_chart = (
    alt.Chart(hist_data)
    .mark_bar(size=24, cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#55a9dc")
    .encode(
        x=alt.X("총점 구간:N", sort=labels, title="총점 (점)", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
        y=alt.Y("학생 수:Q", title="학생 수", scale=alt.Scale(domainMin=0)),
        tooltip=["총점 구간:N", "학생 수:Q"],
    )
    .properties(height=230)
)
st.altair_chart(hist_chart, use_container_width=True)
forced_f_count = int(((students["att"] == 0) | (students["hw"] == 0)).sum())
if forced_f_count:
    st.info(f"출석점수 또는 과제 점수 0점인 {forced_f_count}명은 강제 F 처리됩니다. 이 예외로 F 비율이 하위 5% 기준을 넘을 수 있습니다.")
has_names = "name" in students.columns and students["name"].notna().all()
if not has_names:
    st.info("현재 데이터에는 name 컬럼이 없습니다. 입력한 이름은 확인용으로 저장되지 않으며 본인 확인에 사용할 수 없습니다.")

with st.form("lookup_form", clear_on_submit=False):
    sid = st.text_input("학번", key="sid_input")
    name = st.text_input("이름", key="name_input")
    submitted = st.form_submit_button("성적 조회")

if submitted:
    st.session_state.query_result = None
    st.session_state.query_error = None
    if not sid.strip() or not name.strip():
        st.session_state.query_error = "학번과 이름을 모두 입력해 주세요."
    else:
        try:
            result = lookup_student(DB_PATH, sid, name)
            if result is None:
                st.session_state.query_error = "일치하는 학번·이름 정보를 찾지 못했습니다. 입력 내용을 확인해 주세요."
            else:
                st.session_state.query_result = result
        except Exception as exc:
            st.session_state.query_error = f"성적 조회 중 오류가 발생했습니다: {exc}"

if st.session_state.query_error:
    st.error(st.session_state.query_error)

result = st.session_state.query_result
if result:
    st.subheader("조회 결과")
    display_name = result["name"] if has_names else f"{name} (입력값, 확인되지 않음)"
    st.markdown(f"### {display_name}  ·  `{result['sid']}`")

    summary_cols = st.columns([1, 1, 1.4])
    summary_cols[0].metric("등급", result["grade"])
    summary_cols[1].metric("순위", f"{result['rank']}위", help=f"전체 {len(students)}명 기준")
    summary_cols[2].metric("총점", f"{result['total']:g} / 100점")

    st.caption("과목별 성적")
    score_cols = st.columns(4)
    score_cols[0].metric("중간고사", f"{result['mid']:g}", "40점 만점")
    score_cols[1].metric("기말고사", f"{result['fin']:g}", "40점 만점")
    score_cols[2].metric("출석", f"{result['att']}", "10점 만점")
    score_cols[3].metric("과제", f"{result['hw']:g}", "10점 만점")

    encouragement = {
        "A": "훌륭한 성과예요! 꾸준히 노력한 자신을 칭찬하고, 다음 목표에도 도전해 보세요.",
        "B": "좋은 결과를 얻었어요. 지금의 학습 습관을 이어가면 더 성장할 수 있어요.",
        "C": "한 걸음씩 나아가고 있어요. 부족했던 부분을 살펴보고 다음 기회에 도전해 봐요.",
        "F": "이번 결과가 전부는 아니에요. 작은 목표부터 다시 시작하면 분명 나아질 수 있어요.",
    }
    st.success(encouragement[result["grade"]])
    if st.button("조회 완료", key="finish_lookup", on_click=clear_lookup):
        st.rerun()
