from eval.run_eval import run


def test_matching_accuracy_does_not_regress():
    result = run()
    assert result["exact"] / result["n_cases"] >= 0.9 