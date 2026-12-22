"""The app answers requests on several threads at once: every answer must stay complete and correct."""
import concurrent.futures as cf
from conftest import sign_in

def test_parallel_requests_stay_consistent(services):
    c = sign_in(services)
    c.post("/api/rules", json={"weekday": 2, "time": "07:00", "type": "CrossFit"})
    bad = []
    def hit(p):
        r = c.get(p)
        return p, r.status_code, (len(r.json().get("days", [])) if p == "/api/week" and r.status_code == 200 else None)
    for _ in range(40):
        with cf.ThreadPoolExecutor(5) as ex:
            for p, code, n in ex.map(hit, ["/api/rules", "/api/pause", "/api/week", "/api/timetable", "/api/health"]):
                if code != 200 or (p == "/api/week" and not n):
                    bad.append((p, code, n))
    assert not bad
