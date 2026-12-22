import os
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from modern_agents_poc.shared import check_order_status


load_dotenv()

os.environ.setdefault("GOOGLE_API_KEY", os.environ["GEMINI_API_KEY"])


adk_agent = Agent(
    name="order_support_adk_agent",
    model="gemini-3.5-flash-lite",
    description="Handles customer order status and refund questions.",
    instruction=(
        "Tum ek helpful Indian e-commerce support agent ho. "
        "Order check karne ke liye `check_order_status` tool use karo aur 2 concise lines mein jawab do."
    ),
    tools=[check_order_status],
)


async def run_google_adk_agent(query: str) -> str:
    app_name = "order_support_poc"
    user_id = "user_01"
    session_id = "session_01"

    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )

    runner = Runner(
        agent=adk_agent,
        app_name=app_name,
        session_service=session_service,
    )

    user_message = types.Content(role="user", parts=[types.Part(text=query)])
    final_answer = ""

    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=user_message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_answer = event.content.parts[0].text or ""

    return final_answer.strip()


