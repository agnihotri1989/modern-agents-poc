import os
from dotenv import load_dotenv
from openai import AsyncOpenAI
from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    Runner,
    function_tool,
    set_tracing_disabled,
)
from modern_agents_poc.shared import check_order_status

load_dotenv()

# Zaroori: OpenAI cloud tracing off karein kyunki hum free Gemini use kar rahe hain
set_tracing_disabled(True)

# Gemini ka official OpenAI-compatible endpoint
gemini_client = AsyncOpenAI(
    api_key=os.environ["GEMINI_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

gemini_model = OpenAIChatCompletionsModel(
    model="gemini-3.5-flash-lite",
    openai_client=gemini_client,
)

# Shared tool ko OpenAI Agents SDK ke @function_tool se wrap kiya
order_lookup_tool = function_tool(check_order_status)

openai_sdk_agent = Agent(
    name="OrderSupportAgent",
    instructions=(
        "Tum ek helpful Indian e-commerce support agent ho. "
        "Order details ke liye `check_order_status` tool call karo aur 2 concise lines mein jawab do."
    ),
    model=gemini_model,
    tools=[order_lookup_tool],
)


async def run_openai_sdk_agent(query: str) -> str:
    result = await Runner.run(openai_sdk_agent, query)
    return str(result.final_output)


