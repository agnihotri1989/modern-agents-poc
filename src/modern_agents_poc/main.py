import asyncio
import time
from rich.console import Console
from rich.table import Table

from modern_agents_poc.agent_pydantic import run_pydantic_agent
from modern_agents_poc.agent_openai_sdk import run_openai_sdk_agent
from modern_agents_poc.agent_google_adk import run_google_adk_agent

console = Console()


async def main() -> None:
    query = "Mera order ORD-101 abhi kahan hai aur kya mujhe refund mil sakta hai?"
    console.print(f"\n[bold cyan]Customer Query:[/bold cyan] {query}\n")

    table = Table(title="Modern Agent Frameworks (100% Free Gemini 2.5 Flash)")
    table.add_column("Framework", style="bold magenta")
    table.add_column("Output Type", style="yellow")
    table.add_column("Time", style="cyan")
    table.add_column("Agent Response", style="green")

    # 1. Pydantic AI
    t0 = time.perf_counter()
    p_res = await run_pydantic_agent(query)
    t1 = round(time.perf_counter() - t0, 2)
    table.add_row(
        "Pydantic AI",
        "Strict Pydantic Object",
        f"{t1}s",
        f"Status: {p_res.status_summary}\nRefund: {p_res.refund_eligible} | Action: {p_res.next_step}",
    )

    # 2. OpenAI Agents SDK (on Free Gemini)
    # t0 = time.perf_counter()
    # o_res = await run_openai_sdk_agent(query)
    # t2 = round(time.perf_counter() - t0, 2)
    # table.add_row("OpenAI Agents SDK", "Final Text + Tool Call", f"{t2}s", o_res)

    # # 3. Google ADK
    # t0 = time.perf_counter()
    # g_res = await run_google_adk_agent(query)
    # t3 = round(time.perf_counter() - t0, 2)
    # table.add_row("Google ADK", "Stateful Event Stream", f"{t3}s", g_res)

    console.print(table)


if __name__ == "__main__":
    asyncio.run(main())