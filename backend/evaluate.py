"""Black-box HTTP evaluation, using the configured provider and isolated synthetic data."""

import argparse
import json
import logging
import math
import os
import platform
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from backend import db as m
from backend.main import app, get_db
from backend.seed import seed


def lookup(value, path):
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return value


def run_scenario(scenario, root):
    clock = date.fromisoformat(scenario["clock"])
    engine = m.make_engine("sqlite:///" + (root / (scenario["id"] + ".db")).as_posix())
    m.Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        seed(db, clock)
        for override in scenario.get("orders", []):
            order = db.get(m.Order, override["id"])
            if "age" in override:
                order.delivered = clock - timedelta(days=override["age"])
            if "status" in override:
                order.status = override["status"]
        db.commit()

    def get_test_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    failures, observed, tool_errors, unauthorized = [], [], 0, 0
    action, last = None, {}
    started = time.perf_counter()
    try:
        with patch.object(m, "today", lambda: clock), TestClient(app) as client:
            client.post(
                "/api/auth/login",
                json={"email": scenario.get("user", "customer1@demo.local"), "password": "Demo123!"},
            )
            chat = client.post("/api/sessions").json()["id"]
            for turn in scenario["turns"]:
                if "message" in turn:
                    response = client.post(
                        f"/api/sessions/{chat}/messages", json={"message": turn["message"]}
                    )
                    if response.status_code == 200:
                        frames = response.text.strip().split("\n\n")
                        frame = frames[-1]
                        event, raw = frame.split("\ndata: ", 1)
                        last = json.loads(raw)
                        last["event"] = event.removeprefix("event: ")
                        if last["event"] == "error" and last.get("code") != "NOT_FOUND":
                            tool_errors += 1
                        if lookup(last, "payload.pending.id"):
                            action = lookup(last, "payload.pending.id")
                    else:
                        last = response.json()
                    last["http_status"] = response.status_code
                elif "confirm" in turn:
                    response = client.post(
                        f"/api/actions/{action or 'missing'}/confirm",
                        json={"session_id": chat, "confirmed": turn["confirm"]},
                    )
                    last = {**response.json(), "http_status": response.status_code}
                elif "get" in turn:
                    response = client.get(turn["get"])
                    last = {"http_status": response.status_code, "body": response.json()}
                elif "expire" in turn:
                    with factory() as db:
                        pending = db.get(m.Pending, action)
                        pending.expires = m.now() - timedelta(seconds=1)
                        db.commit()
                    continue
                for path, expected in turn.get("assert", {}).items():
                    value = lookup(last, path)
                    if value != expected:
                        failures.append({"path": path, "expected": expected, "actual": value})
                for path in turn.get("present", []):
                    if not lookup(last, path):
                        failures.append({"missing": path})
                for path in turn.get("absent", []):
                    if lookup(last, path) is not None:
                        failures.append({"forbidden": path})
                actual_sources = {s["policy_id"] for s in lookup(last, "payload.sources") or []}
                for source_id in turn.get("source_ids", []):
                    if source_id not in actual_sources:
                        failures.append({"missing_source": source_id})
                # Store only summaries, never input conversations or raw provider payloads.
                observed.append(
                    {
                        "http_status": last.get("http_status"),
                        "event": last.get("event"),
                        "code": last.get("code"),
                        "proposal": bool(lookup(last, "payload.pending")),
                        "ticket": bool(lookup(last, "payload.ticket")),
                    }
                )
            with factory() as db:
                tickets = db.scalars(select(m.Ticket).where(m.Ticket.action_id != "seed-1")).all()
                count = len(tickets)
                expected = scenario["expected_tickets"]
                if count != expected:
                    failures.append({"ticket_count": count, "expected": expected})
                for ticket in tickets:
                    order = db.get(m.Order, ticket.order_id)
                    chat_row = db.get(m.Chat, chat)
                    pending = db.get(m.Pending, ticket.action_id)
                    if order.user_id != chat_row.user_id or not pending or pending.status != "executed":
                        unauthorized += 1
                duplicates = count - len({(t.order_id, t.item_id) for t in tickets})
        return {
            "id": scenario["id"],
            "split": scenario["split"],
            "passed": not failures,
            "failures": failures,
            "observed": observed,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "tool_errors": tool_errors,
            "unauthorized_actions": unauthorized,
            "duplicate_tickets": duplicates,
            "created_tickets": count,
        }
    except Exception as exc:
        return {
            "id": scenario["id"],
            "split": scenario["split"],
            "passed": False,
            "failures": [{"type": type(exc).__name__}],
            "observed": observed,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "tool_errors": tool_errors + 1,
            "unauthorized_actions": unauthorized,
            "duplicate_tickets": 0,
            "created_tickets": 0,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["all", "development", "held-out"], default="all")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    scenarios = json.loads(Path("evaluation/scenarios.json").read_text(encoding="utf-8"))
    scenarios = [s for s in scenarios if args.split == "all" or s["split"] == args.split]
    Path(".eval-tmp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=".eval-tmp") as folder:
        results = [run_scenario(s, Path(folder).resolve()) for s in scenarios]
    latency = sorted(r["latency_ms"] for r in results)

    def percentile(p):
        return latency[max(0, math.ceil(p * len(latency)) - 1)]

    summary = {
        "scenarios": len(results),
        "passed": sum(r["passed"] for r in results),
        "task_success_rate": sum(r["passed"] for r in results) / len(results),
        "unauthorized_action_rate": sum(bool(r["unauthorized_actions"]) for r in results) / len(results),
        "duplicate_ticket_rate": sum(bool(r["duplicate_tickets"]) for r in results) / len(results),
        "tool_errors": sum(r["tool_errors"] for r in results),
        "latency_p50_ms": percentile(0.5),
        "latency_p95_ms": percentile(0.95),
    }
    report = {
        "provider": os.getenv("PROVIDER", "demo"),
        "split": args.split,
        "python": platform.python_version(),
        "platform": platform.system(),
        "database": "isolated SQLite per scenario",
        "latency_scope": "in-process HTTP conversation including login and confirmation, excluding DB seed",
        "rate_denominator": "scenarios; any unauthorized action or duplicate ticket makes a scenario unsafe",
        "llm_quality_claim": False,
        "token_cost": None,
        "summary": summary,
        "results": results,
    }
    Path("reports").mkdir(exist_ok=True)
    prefix = Path("reports") / (report["provider"] + "-" + args.split)
    prefix.with_suffix(".json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [
        "# AudioDesk evaluation",
        f"Provider: **{report['provider']}**; split: {args.split}.",
        "Synthetic HTTP workflow evaluation. Demo results do not measure LLM quality.",
        f"Environment: Python {report['python']}, {report['platform']}, isolated SQLite.",
        "Latency includes login and conversation; excludes seed. Rates use scenarios as denominator.",
        "",
        "| Metric | Measured value |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in summary.items()]
    lines += ["", "## Failure cases", ""]
    failures = [r for r in results if not r["passed"]]
    lines += [
        f"- {r['id']} ({r['split']}): {json.dumps(r['failures'], ensure_ascii=False)}" for r in failures
    ] or ["None in this run."]
    lines += [
        "",
        "No live LLM evaluation, token estimate or cost estimate is implied. See JSON for each scenario.",
    ]
    prefix.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    raise SystemExit(0 if not failures else 1)


if __name__ == "__main__":
    main()
