"""Local load test simulating 100 simultaneous EcoTrace pickup submissions.
Run against a locally running FastAPI backend:
  python tests/load_test_100_pickups.py --base-url http://localhost:8000/api --email cust@test.dev --password YourPassword
NOTE: Prints actual measured latency & success counts — never fabricates results.
"""
import argparse
import concurrent.futures
import time
from datetime import date, timedelta

import httpx


def main():
    parser = argparse.ArgumentParser(description="EcoTrace 100-concurrent-booking load test")
    parser.add_argument("--base-url", default="http://localhost:8000/api")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()

    with httpx.Client(timeout=20.0) as client:
        login = client.post(
            f"{args.base_url}/auth/login",
            json={"email": args.email, "password": args.password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}
    tomorrow = str(date.today() + timedelta(days=1))

    def submit_one(idx: int):
        t0 = time.perf_counter()
        payload = {
            "category": "Laptop" if idx % 2 == 0 else "Smartphone",
            "item_name": f"LoadTest Device #{idx}",
            "quantity": 1,
            "address_line": f"{10 + idx} Anna Salai Test Street",
            "city": "Chennai",
            "latitude": 13.04 + (idx * 0.0005),
            "longitude": 80.24 + (idx * 0.0005),
            "preferred_date": tomorrow,
            "preferred_time_slot": "11:00 - 13:00",
        }
        try:
            with httpx.Client(timeout=30.0) as c:
                r = c.post(
                    f"{args.base_url}/pickups?process_immediately=false",
                    json=payload,
                    headers=headers,
                )
            return r.status_code, (time.perf_counter() - t0) * 1000
        except Exception:
            return 0, (time.perf_counter() - t0) * 1000

    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=25) as pool:
        results = list(pool.map(submit_one, range(args.count)))
    total_s = time.perf_counter() - start

    ok = [lat for code, lat in results if code == 201]
    failed = len(results) - len(ok)
    ok_sorted = sorted(ok)
    p95 = ok_sorted[int(len(ok_sorted) * 0.95)] if ok_sorted else 0.0

    print(f"Submitted: {args.count} requests in {total_s:.2f}s")
    print(f"HTTP 201 OK: {len(ok)} | Failed: {failed}")
    print(f"Avg latency: {(sum(ok)/len(ok)) if ok else 0:.1f} ms | P95: {p95:.1f} ms")


if __name__ == "__main__":
    main()
