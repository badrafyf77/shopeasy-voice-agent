import argparse
import json

from shopeasy.evals.plan import plan_slots
from shopeasy.evals.run import rescore, run
from shopeasy.evals.scenarios import save
from shopeasy.evals.split import locked_hash, split
from shopeasy.shop.db import connect


async def test_fake_run_scores_real_calls_and_writes_the_report(shop_db, tmp_path, monkeypatch):
    monkeypatch.setenv("SHOPEASY_DB_PATH", str(shop_db))
    monkeypatch.setenv("SHOPEASY_SEARCH_CACHE_DIR", str(tmp_path / "cache" / "search"))
    scenarios = [s.to_scenario(f"words {s.id}", f"request {s.id}") for s in plan_slots(connect(shop_db))]
    dataset = tmp_path / "brain_scenarios.yaml"
    save(scenarios, dataset)
    splits = split(scenarios)
    (tmp_path / "brain_scenarios_splits.json").write_text(
        json.dumps(splits | {"test_sha256": locked_hash(scenarios, splits["test"])})
    )

    args = argparse.Namespace(dataset=dataset, split="val", ids=None, fake=True, judges=False, limit=6, concurrency=3,
                              reports=tmp_path / "reports")  # fmt: skip
    out = await run(args)

    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert len(rows) == 6 and {r["split"] for r in rows} == {"val"}
    assert all(r["supervisor_calls"] and 0 <= r["score"]["overall"] <= 1 for r in rows)
    summary = json.loads((out / "summary.json").read_text())
    assert summary["model"] == "fake" and summary["summary"]["all"]["n"] == 6
    assert "# Brain eval" in (out / "report.md").read_text()

    before = json.loads((out / "summary.json").read_text())["summary"]
    assert rescore(out, dataset) == before  # same metrics → same scores, without calling a model
