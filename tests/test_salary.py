from cv_pipeline import salary


def test_load_benchmarks_missing_file_returns_empty(tmp_path):
    assert salary.load_benchmarks(tmp_path / "nope.json") == []


def test_load_and_lookup_exact_match(tmp_path):
    data = [{"role": "Data Engineer", "location": "Riyadh", "currency": "SAR",
             "p25": 8000, "p50": 10000, "p75": 13000}]
    path = tmp_path / "benchmarks.json"
    import json
    path.write_text(json.dumps(data))
    benchmarks = salary.load_benchmarks(path)
    result = salary.lookup_benchmark(benchmarks, "Data Engineer", "Riyadh")
    assert result is not None
    assert result.p50 == 10000


def test_lookup_falls_back_to_role_only_match():
    benchmarks = [salary.SalaryBenchmark("Data Engineer", "Jeddah", "SAR", 8000, 10000, 13000)]
    result = salary.lookup_benchmark(benchmarks, "Data Engineer", "Riyadh")
    assert result is not None
    assert result.location == "Jeddah"


def test_lookup_no_match():
    benchmarks = [salary.SalaryBenchmark("Data Engineer", "Jeddah", "SAR", 8000, 10000, 13000)]
    assert salary.lookup_benchmark(benchmarks, "ML Engineer", "Riyadh") is None


def test_assess_offer_skipped_with_no_benchmark():
    result = salary.assess_offer(None, 9000)
    assert result["status"] == "skipped"


def test_assess_offer_skipped_with_no_offer():
    benchmark = salary.SalaryBenchmark("Data Engineer", "Riyadh", "SAR", 8000, 10000, 13000)
    result = salary.assess_offer(benchmark, None)
    assert result["status"] == "skipped"


def test_assess_offer_below_market():
    benchmark = salary.SalaryBenchmark("Data Engineer", "Riyadh", "SAR", 8000, 10000, 13000)
    result = salary.assess_offer(benchmark, 7000)
    assert "below market" in result["verdict"]


def test_assess_offer_above_75th():
    benchmark = salary.SalaryBenchmark("Data Engineer", "Riyadh", "SAR", 8000, 10000, 13000)
    result = salary.assess_offer(benchmark, 14000)
    assert "above the 75th percentile" in result["verdict"]
