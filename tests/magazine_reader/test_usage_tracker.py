def test_tracker_starts_empty(tmp_path):
    from magazine_reader.usage_tracker import UsageTracker
    t = UsageTracker(str(tmp_path / "usage.json"))
    stats = t.get_stats()
    assert stats["google"]["requests"] == 0
    assert stats["google"]["chars"] == 0
    assert stats["google"]["errors"] == 0


def test_tracker_records_request(tmp_path):
    from magazine_reader.usage_tracker import UsageTracker
    t = UsageTracker(str(tmp_path / "usage.json"))
    t.record("google", chars=500, error=False)
    t.record("google", chars=300, error=False)
    stats = t.get_stats()
    assert stats["google"]["requests"] == 2
    assert stats["google"]["chars"] == 800
    assert stats["google"]["errors"] == 0


def test_tracker_records_error(tmp_path):
    from magazine_reader.usage_tracker import UsageTracker
    t = UsageTracker(str(tmp_path / "usage.json"))
    t.record("google", chars=0, error=True)
    stats = t.get_stats()
    assert stats["google"]["errors"] == 1


def test_tracker_persists_and_reloads(tmp_path):
    from magazine_reader.usage_tracker import UsageTracker
    path = str(tmp_path / "usage.json")
    t1 = UsageTracker(path)
    t1.record("bailian", chars=1000)
    t2 = UsageTracker(path)
    assert t2.get_stats()["bailian"]["chars"] == 1000
