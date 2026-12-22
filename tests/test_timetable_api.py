def test_timetable_groups_usual_week_by_weekday(client):
    d = client.get("/api/timetable").json()
    assert set(d["days"]) == {str(i) for i in range(7)}
    assert d["types"] == ["CrossFit", "Hyrox", "Spé"]  # Open Gym and Intro are not pickable types by default
    tue = {r["time"]: r for r in d["days"]["1"]}
    cf = next(c for c in tue["07:00"]["classes"] if c["type"] == "CrossFit")
    assert cf["names"] == ["CrossFit"] and cf["capacity"] == 14 and not cf["hidden_by_default"]
    assert any(c["hidden_by_default"] for r in d["days"]["1"] for c in r["classes"])  # Open Gym still listed, flagged
    assert [r["time"] for r in d["days"]["1"]] == sorted(r["time"] for r in d["days"]["1"])
    assert d["days"]["6"] and not any(r["time"] == "07:00" for r in d["days"]["6"])
