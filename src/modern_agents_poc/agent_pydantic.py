from dotenv import load_dotenv
from pydantic_ai import Agent
from modern_agents_poc.shared import SupportReply, check_order_status

load_dotenv()

# Agent se yahan ek ready-made AI Agent banane ka provision mil rha hain
pydantic_agent = Agent(
    # yahan brain diya jaa rha hain n
    model="google:gemini-3.5-flash-lite",
    output_type=SupportReply, # yahan Agent se ek fixed jawab manga jaa rha hain
    instructions=(
        "Tum ek helpful Indian e-commerce support agent ho. "
        "Order check karne ke liye hamesha `check_order_status` tool use karo."
    ),
)
# yahan Agent ko ek tool diya jaa rha hain
pydantic_agent.tool_plain(check_order_status)

async def run_pydantic_agent(query: str) -> SupportReply:
    result = await pydantic_agent.run(query)
    return result.output




