from cuneifox.local.feynman_feedback import analyze_feynman_feedback


def test_weak_explanation_gets_deterministic_flags_and_missing_terms():
    diagnosis = analyze_feynman_feedback(
        "I do not know",
        objective="Osmosis",
        covered=["water moves across a semipermeable membrane"],
    )

    codes = [weakness["code"] for weakness in diagnosis["weaknesses"]]
    assert codes[:2] == ["too_brief", "missing_terms"]
    assert {"no_mechanism", "no_example"} <= set(codes)
    assert "Osmosis".lower() in diagnosis["missing_terms"]
    assert diagnosis["score"] < 55
    assert diagnosis["band"] == "needs_work"


def test_strong_explanation_has_no_weaknesses():
    diagnosis = analyze_feynman_feedback(
        "Osmosis is the movement of water across a semipermeable membrane. "
        "For example, water enters a cell because the solute concentration is higher outside.",
        objective="Osmosis",
        covered=["water moves across a semipermeable membrane"],
    )

    assert diagnosis["weaknesses"] == []
    assert diagnosis["score"] == 100
    assert diagnosis["band"] == "clear"


def test_diagnosis_is_deterministic():
    kwargs = {
        "objective": "Photosynthesis",
        "covered": ["light energy converts water and carbon dioxide into glucose and oxygen"],
    }
    first = analyze_feynman_feedback("Plants use sunlight because chlorophyll absorbs light.", **kwargs)
    second = analyze_feynman_feedback("Plants use sunlight because chlorophyll absorbs light.", **kwargs)

    assert first == second
    assert [item["code"] for item in first["weaknesses"]] == [
        "too_brief",
        "missing_terms",
        "no_example",
    ]


def test_cjk_markers_are_understood():
    diagnosis = analyze_feynman_feedback(
        "因为叶绿素吸收光能，所以植物把水和二氧化碳变成葡萄糖。例如，叶子在阳光下制造养分。",
        objective="光合作用",
        covered=["light energy converts water and carbon dioxide into glucose"],
    )

    codes = {item["code"] for item in diagnosis["weaknesses"]}
    assert "no_mechanism" not in codes
    assert "no_example" not in codes
    assert diagnosis["word_count"] >= 20
