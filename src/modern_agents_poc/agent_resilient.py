import asyncio
import os
from typing import Literal
from dotenv import load_dotenv
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from rich.console import Console
from rich.panel import Panel

from agents import Agent, OpenAIChatCompletionsModel, Runner, function_tool
from agents.tracing import set_trace_processors, trace
from modern_agents_poc.agent_typed_traced import ConsoleTraceProcessor

from modern_agents_poc.resilient_tools import(
    FlakyShippingAPI,
    SimpleCircuitBreaker,
    fetch_order_with_resilience
)

load_dotenv()
console = Console()
set_trace_processors([ConsoleTraceProcessor()])


class ResilientSupportReply(BaseModel):
    """Typed output jo fallback state ko bhi cleanly represent karta hai."""
    order_id: str
    status_summary: str
    used_fallback: bool = Field(description="True agar live API down thi aur fallback use hua")
    next_step: Literal["offer_refund", "track_only", "ask_order_id", "escalate_to_human"]


# Shared runtime state (PoC demo ke liye; production mein Dependency Injection / Context use hota hai)
shipping_api = FlakyShippingAPI(mode="healthy")
circuit_breaker = SimpleCircuitBreaker(failure_threshold=3, cooldown_sec=10.0)


@function_tool
async def lookup_order_resilient(order_id: str) -> str:
    """
    Order ID (jaise 'ORD-101') ka status resilient tarike se (Retry + Circuit Breaker + Fallback) laata hai.
    """
    return await fetch_order_with_resilience(order_id, shipping_api, circuit_breaker)


gemini_client = AsyncOpenAI(
    api_key=os.environ["GEMINI_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

resilient_agent = Agent(
    name="ResilientOrderSupportAgent",
    instructions=(
        "Tum ek helpful Indian e-commerce support agent ho. "
        "Order check karne ke liye `lookup_order_resilient` tool call karo. "
        "Agar tool `[FALLBACK MODE ...]` return kare, toh bilkul jhooth mat bolo — "
        "`used_fallback=True` aur `next_step='escalate_to_human'` set karke customer ko honest update do."
    ),
    model=OpenAIChatCompletionsModel(
        model="gemini-2.5-flash",
        openai_client=gemini_client,
    ),
    tools=[lookup_order_resilient],
    output_type=ResilientSupportReply,
)


async def run_scenario(title: str, query: str) -> None:
    console.rule(f"[bold cyan]{title}[/bold cyan]")
    with trace(title):
        result = await Runner.run(resilient_agent, query, max_turns=5)

    reply = result.final_output_as(ResilientSupportReply)
    border = "yellow" if reply.used_fallback else "green"
    console.print(
        Panel.fit(
            f"Order ID:      {reply.order_id}\n"
            f"Used Fallback: [bold]{reply.used_fallback}[/bold]\n"
            f"Next Step:     [bold]{reply.next_step}[/bold]\n"
            f"Summary:       {reply.status_summary}",
            border_style=border,
        )
    )


async def main() -> None:
    # SCENARIO 1: Temporary Glitch -> Retries succeed on Attempt #3!
    shipping_api.mode = "transient"
    shipping_api.call_count = 0
    await run_scenario(
        "Scenario 1: Transient Glitch (Retries Recover)",
        "Order ORD-101 ka status aur refund batao.",
    )

    # SCENARIO 2: Full Outage -> 3 Failures -> Circuit TRIPS -> Graceful Fallback!
    shipping_api.mode = "down"
    await run_scenario(
        "Scenario 2: Full API Outage (Circuit Trips + Fallback)",
        "Order ORD-102 ka live status check karo.",
    )

    # SCENARIO 3: Next Customer arrives while Circuit is OPEN -> 0ms Fail-Fast!
    await run_scenario(
        "Scenario 3: Circuit Already OPEN (0ms Fail-Fast Fallback)",
        "Mera order ORD-101 abhi kahan pahuncha hai?",
    )


if __name__ == "__main__":
    asyncio.run(main())