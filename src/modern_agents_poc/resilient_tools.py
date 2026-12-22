import asyncio
import random
import time
from rich.console import Console
from modern_agents_poc.shared import check_order_status

console = Console()

# =========================================================
# 1. FLAKY SHIPPING API SIMULATOR (Real Production Outages)
# =========================================================
class FlakyShippingAPI:
    """
    3 real-world API states simulate karta hai:
    - 'transient': Pehle 2 calls fail honge, 3rd call par succeed (Retry proof)
    - 'down':      Hamesha fail hoga (Circuit Breaker + Fallback proof)
    - 'healthy':   Pehli baar mein hi succeed
    """

    def __init__(self, mode: str = "healthy") -> None:
        self.mode = mode
        self.call_count = 0

    async def fetch_live_order(self, order_id: str) -> str:
        self.call_count += 1
        await asyncio.sleep(0.15)  # Network call latency

        if self.mode == "down":
            raise ConnectionError("503 Service Unavailable: Shipping Partner API is DOWN")

        if self.mode == "transient" and self.call_count <= 2:
            raise TimeoutError(f"504 Gateway Timeout (Temporary glitch #{self.call_count})")

        return check_order_status(order_id)

# =========================================================
# 2. CIRCUIT BREAKER (Aapka Digital MCB Switch)
# =========================================================
class SimpleCircuitBreaker:
    """Lagatar N failures ke baad circuit OPEN kar deta hai taaki fail-fast ho."""

    def __init__(self, failure_threshold: int = 3, cooldown_sec: float = 10.0) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_sec = cooldown_sec
        self.failures = 0
        self.state = "CLOSED"  # CLOSED (Normal) | OPEN (Tripped) | HALF_OPEN (Testing)
        self.opened_at = 0.0

    def allow_request(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            # Cooldown khatam hone par 1 test request allow karo (HALF_OPEN)
            if time.monotonic() - self.opened_at >= self.cooldown_sec:
                self.state = "HALF_OPEN"
                console.print("   [yellow]⚡ Circuit HALF_OPEN: API recovery test kar rahe hain...[/yellow]")
                return True
            return False
        return True

    def record_success(self) -> None:
        self.failures = 0
        self.state = "CLOSED"

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.state = "OPEN"
            self.opened_at = time.monotonic()
            console.print(
                f"   [bold red]🔌 CIRCUIT TRIPPED (OPEN)![/bold red] "
                f"{self.failures} failures ke baad {self.cooldown_sec}s ke liye API calls block."
            )

# =========================================================
# 3. RESILIENT WRAPPER: CIRCUIT BREAKER + RETRY + FALLBACK
# =========================================================
async def fetch_order_with_resilience(
    order_id: str,
    api: FlakyShippingAPI,
    breaker: SimpleCircuitBreaker,
    max_retries: int = 3,
) -> str:
    # LAYER 1: Circuit Breaker Gate (0ms Fail-Fast agar MCB tripped hai)
    if not breaker.allow_request():
        console.print("   [bold yellow]🛡️ Circuit OPEN -> Skipping API & Retries (0ms Fail-Fast!)[/bold yellow]")
        return _graceful_fallback(order_id, reason="Shipping API circuit breaker is OPEN")

    # LAYER 2: Retries with Exponential Backoff + Jitter
    last_error = ""
    for attempt in range(1, max_retries + 1):
        try:
            data = await api.fetch_live_order(order_id)
            breaker.record_success()
            console.print(f"   [green]✔ API Success on Attempt #{attempt}[/green]")
            return f"[LIVE API DATA] {data}"
        except (TimeoutError, ConnectionError) as exc:
            last_error = str(exc)
            breaker.record_failure()
            console.print(f"   [yellow]⚠ Attempt #{attempt} failed:[/yellow] {last_error}")

            if attempt < max_retries and breaker.allow_request():
                wait_sec = (0.4 * (2 ** (attempt - 1))) + random.uniform(0.05, 0.2)
                console.print(f"   [dim]⏳ Backing off for {wait_sec:.2f}s before retry...[/dim]")
                await asyncio.sleep(wait_sec)

    # LAYER 3: Graceful Fallback (Agent kabhi crash nahi hoga!)
    return _graceful_fallback(order_id, reason=last_error)


def _graceful_fallback(order_id: str, reason: str) -> str:
    """Raw stacktrace ke bajaye LLM ko safe, actionable fallback context deta hai."""
    return (
        f"[FALLBACK MODE - LIVE API UNAVAILABLE] Order {order_id} ka live tracking abhi down hai "
        f"(Reason: {reason}). Cached note: Order dispatch ho chuka hai, par exact refund/hub status "
        "confirm nahi ho sakta. Customer ko politely inform karo aur `escalate_to_human` set karo."
    )