"""Offline demonstration. No network, tokens or model calls."""
from decimal import Decimal
from sdk.client import Client
from sdk.monitor import Monitor
from sdk.resume import Run, Output


class Console:
    event = staticmethod(Client.event)

    def send(self, event):
        if event["event_type"] == "finish":
            print(event["agent_id"], event["status"])
        return True


monitor = Monitor(Console())
attempts = iter([False, True])


@monitor
def research(topic):
    return Output([topic], Decimal("0.12"))


@monitor
def plan(items):
    return Output(items + ["verify"], Decimal("0.08"))


@monitor
def coding(items):
    if not next(attempts):
        raise TimeoutError("Simulated first attempt")
    return Output("Draft ready", Decimal("0.05"))


if __name__ == "__main__":
    run = Run("example", [research, plan, coding])
    execute = monitor(run.resume)
    try:
        execute()
    except TimeoutError:
        print("Retrying from last completed step")
        value, count, estimate = execute()
        print(f"{value}. Reused {count} steps. Estimated avoided cost USD {estimate}.")
