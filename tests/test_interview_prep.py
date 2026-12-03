from cv_pipeline import interview_prep


def test_generate_technical_questions_matches_keywords():
    questions = interview_prep.generate_technical_questions(
        "We need strong Python and SQL skills, plus Docker experience."
    )
    assert any("Python" in q for q in questions)
    assert any("SQL" in q.lower() or "query" in q.lower() for q in questions)
    assert any("Docker" in q for q in questions)


def test_generate_technical_questions_no_match():
    questions = interview_prep.generate_technical_questions("We need a great communicator.")
    assert questions == []


def test_match_star_examples_ranks_by_overlap():
    examples = [
        {"title": "Built a Python data pipeline", "situation": "legacy ETL was slow",
         "task": "rebuild", "action": "used Python and Airflow", "result": "cut runtime 80%"},
        {"title": "Organized a bake sale", "situation": "fundraiser", "task": "coordinate",
         "action": "managed volunteers", "result": "raised $500"},
    ]
    matched = interview_prep.match_star_examples(examples, "We need Python data pipeline experience.")
    assert matched[0]["title"] == "Built a Python data pipeline"


def test_find_requirement_gaps():
    gaps = interview_prep.find_requirement_gaps(
        profile_keywords=["python", "sql"], posting_keywords=["python", "kubernetes"]
    )
    assert gaps == ["kubernetes"]


def test_build_prep_pack_produces_markdown():
    pack = interview_prep.build_prep_pack(
        job_title="Data Engineer", company="Acme", posting_text="Python and SQL pipeline role.",
        stage="Technical screen",
        star_examples=[{"title": "Built ETL", "result": "cut costs 30%"}],
        profile_keywords=["python", "sql"], posting_keywords=["python", "sql", "airflow"],
    )
    assert "Data Engineer" in pack.markdown
    assert "airflow" in pack.requirement_gaps_to_address
