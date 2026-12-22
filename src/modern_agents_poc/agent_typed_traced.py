import asyncio
import os
import time
from dotenv import load_dotenv
from openai import AsyncOpenAI
from rich.console import Console
from rich.panel import Panel

from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    Runner,
    function_tool,
)
from agents.tracing import TracingProcessor, set_trace_processors, trace
from modern_agents_poc.shared import SupportReply, check_order_status

load_dotenv()
console = Console()


# =========================================================
# 1. CUSTOM LOCAL TRACER (Zero OpenAI Key, Full X-Ray Vision)
# =========================================================
class ConsoleTraceProcessor(TracingProcessor):
    """OpenAI cloud ke bajaye har Agent, LLM, aur Tool step ko terminal mein live dikhata hai."""

    def __init__(self) -> None:
        self._starts: dict[str, float] = {}

    def on_trace_start(self, trace_obj) -> None:
        console.print(f"\n[bold magenta]▶ TRACE START:[/bold magenta] {trace_obj.name}")

    def on_trace_end(self, trace_obj) -> None:
        console.print(f"[bold magenta]■ TRACE END:[/bold magenta]   {trace_obj.name}\n")

    def on_span_start(self, span) -> None:
        self._starts[span.span_id] = time.perf_counter()

    def on_span_end(self, span) -> None:
        elapsed_ms = (time.perf_counter() - self._starts.pop(span.span_id, time.perf_counter())) * 1000
        span_type = getattr(span.span_data, "type", "unknown")
        label = (
            getattr(span.span_data, "name", None)
            or getattr(span.span_data, "model", None)
            or "step"
        )
        console.print(
            f"   ├─ [cyan][{span_type.upper():<10}][/cyan] "
            f"[white]{label:<24}[/white] [yellow]{elapsed_ms:>6.1f} ms[/yellow]"
        )

    def shutdown(self) -> None:
        pass

    def force_flush(self) -> None:
        pass

# Default OpenAI cloud tracer ko apne local tracer se replace kar diya
# (Isse OPENAI_API_KEY ki warning nahi aayegi aur 100% tracing ON rahegi!)
set_trace_processors([ConsoleTraceProcessor()])

# =========================================================
# 2. @function_tool DECORATOR (Auto JSON Schema from Type Hints)
# =========================================================
@function_tool
def lookup_order(order_id: str) -> str:
    """
    Order ID (jaise 'ORD-101') ke basis par delivery status aur refund eligibility check karta hai.
    """
    return check_order_status(order_id)

# =========================================================
# 3. TYPED AGENT (Free Gemini 2.5 Flash + Strict Pydantic Output)
# =========================================================
gemini_client = AsyncOpenAI(
    api_key=os.environ["GEMINI_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)


typed_agent = Agent(
    name="OrderSupportTypedAgent",
    instructions=(
        "Tum ek helpful Indian e-commerce support agent ho. "
        "Order details check karne ke liye hamesha `lookup_order` tool call karo, "
        "aur apna final jawab strictly `SupportReply` schema mein do."
    ),
    model=OpenAIChatCompletionsModel(
        model="gemini-3.5-flash-lite",
        openai_client=gemini_client,
    ),
    tools=[lookup_order],
    output_type=SupportReply,  # <-- Guarantee: Output hamesha valid SupportReply object hoga!
)


# =========================================================
# 4. RUNNER.RUN WITH NAMED TRACE & MAX_TURNS GUARDRAIL
# =========================================================
async def main() -> None:
    query = "Mera order ORD-101 kahan atka hai aur kya mujhe refund mil sakta hai?"
    console.print(f"[bold cyan]Customer Query:[/bold cyan] {query}")

    # `with trace(...)` saare LLM + Tool spans ko ek workflow mein group kar deta hai
    with trace("OrderSupportWorkflow"):
        result = await Runner.run(
            typed_agent,
            query,
            max_turns=5,  # Safety lock: agent kabhi infinite loop mein nahi phasega
        )

    # Type-safe Pydantic object extraction (IDE autocomplete + runtime check)
    reply: SupportReply = result.final_output_as(SupportReply)

    console.print(
        Panel.fit(
            f"[bold green]✔ Validated SupportReply Object (OpenAI SDK + Free Gemini)[/bold green]\n"
            f"Order ID:        {reply.order_id}\n"
            f"Status Summary:  {reply.status_summary}\n"
            f"Refund Eligible: {reply.refund_eligible}\n"
            f"Next Step:       {reply.next_step}",
            border_style="green",
        )
    )

if __name__ == "__main__":
    asyncio.run(main())