# STAT2030 성적 조회 앱

Pandas로 CSV/Excel 성적을 검증하고 점수·등급·순위를 계산한 뒤 SQLite에 저장하며, Streamlit으로 분포 및 성적 조회 화면을 제공합니다.

## 1. 환경 설정 (WSL Ubuntu)

프로젝트 디렉터리에서 `uv init`으로 이미 생성한 프로젝트를 사용합니다. 가상환경 디렉터리는 `.venv`로 두며, 환경 이름은 프로젝트 이름 `grading`입니다.

```bash
cd /home/kilroy/prj/grading
uv sync
```

처음부터 직접 만들 때의 최소 순서는 다음과 같습니다. 이미 `pyproject.toml`이 있다면 다시 `uv init`하지 않아도 됩니다.

```bash
mkdir -p /home/kilroy/prj/grading/data
cd /home/kilroy/prj/grading
uv init --name grading --package
uv add streamlit pandas openpyxl xlrd
uv add --dev pytest
uv sync
```

`sqlite3`는 Python 표준 라이브러리이므로 `uv add sqlite3`를 실행하지 않습니다. pandas가 CSV, XLS 및 XLSX를 읽도록 `xlrd`와 `openpyxl`을 포함합니다.

## 2. 입력 파일 및 DB 적재

기본 원본 경로는 `/home/kilroy/prj/grading/data/scr.csv`입니다. CSV 파일뿐 아니라 실제 파일 내용이 XLS 또는 XLSX 형식인 입력도 자동 감지해 읽습니다. 학번 앞자리 0을 보존하도록 sid를 문자열로 읽습니다. CSV는 UTF-8/BOM 및 CP949 인코딩을 지원합니다.

필수 열은 다음 7개입니다: `sid, name, dept, mid, fin, absent, hw`. 이름으로 조회 본인 확인이 필요하므로 `name` 열과 값은 필수이며, 이름 누락 시 적재가 거부됩니다. 추가 열은 무시되며 원본에 `att` 열이 있어도 absent 기준으로 다시 계산합니다.

```bash
uv run python -m grading_app.ingest
```

다른 경로를 적재하려면:

```bash
uv run python -m grading_app.ingest /path/to/scr.xlsx
uv run python -m grading_app.ingest /path/to/scores.csv --db /path/to/stat2030.db
```

필수 열, 빈 값, 중복 학번, 숫자 형식, 점수 범위와 결석 횟수를 검증합니다. 오류에는 원본 행과 원인이 표시됩니다. 전체 데이터의 검증이 성공하기 전에는 기존 DB 데이터를 지우지 않습니다. 성공한 적재는 단일 SQLite 트랜잭션으로 `students` 테이블을 전체 교체합니다. DB 경로는 기본적으로 `data/stat2030.db`입니다.

- `sid`, `name`, `dept`는 공백을 제거한 비어 있지 않은 문자열이어야 합니다. 중복 학번은 허용하지 않습니다.
- `mid`, `fin`: 0~40, `hw`: 0~10, `absent`: 0 이상의 정수.
- SQLite는 Python 내장 `sqlite3`를 사용합니다.

## 3. 계산 규칙

- 결석 0~1회: att 10점, 2~3회: 8점, 4~5회: 6점, 6회 이상: 0점.
- total = mid + fin + att + hw.
- 정렬 기준은 total 내림차순, 동점이면 sid 문자열 오름차순입니다. 이 순서로 rank를 1부터 부여합니다.
- 학생 수 N에 대해 `floor(N×0.30)`, `floor(N×0.70)`, `floor(N×0.95)`를 누적 경계로 사용해 A, B, C, 하위 F를 배정합니다. 동점 경계도 sid 오름차순으로 나누며 작은 학급에서는 구간이 비어 있을 수 있습니다.
- att가 0이거나 hw가 0이면 무조건 F입니다. 이 강제 F 예외로 F 비율은 하위 5%를 넘을 수 있습니다.

## Streamlit 실행

앱은 밝은 민트·스카이블루 팔레트, 폭을 제한한 세로 막대, 명확한 0–100점 구간 라벨, 카드형 조회 결과로 표시됩니다.

```bash
uv run streamlit run app.py
```

터미널에 표시되는 URL(일반적으로 `http://localhost:8501`)을 Windows 브라우저에서 엽니다. 앱은 DB가 없으면 테이블을 자동 생성합니다. 원본 파일이 없거나 DB가 비어 있으면 데이터 적재 안내를 표시합니다.

초기 화면에 등급별 분포 및 총점 히스토그램과 학번·이름 조회 입력란이 표시됩니다. 조회는 저장된 sid와 name이 모두 일치할 때만 성공합니다. 이름 오류/학번 오류에서는 성적을 표시하지 않습니다. 조회 완료 버튼은 결과와 입력값을 초기화합니다.

## 5. 검증

```bash
uv run pytest -q
uv run python -m compileall -q app.py src tests
```
