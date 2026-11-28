import os
from contextlib import AsyncExitStack

from agents import Agent, OpenAIChatCompletionsModel, Runner, Tool, trace
from dotenv import load_dotenv
from openai import AsyncOpenAI

from .accounts import Account
from .mcp_servers import researcher_mcp_servers, trader_mcp_servers
from .templates import (
    rebalance_message,
    research_tool,
    researcher_instructions,
    trade_message,
    trader_instructions,
)
from .tracers import make_trace_id

load_dotenv(override=True)

MAX_TURNS = 30
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def get_model(model_name: str):
    """OpenAI model names are used directly; 'provider/model' names go through OpenRouter."""
    if "/" in model_name:
        client = AsyncOpenAI(base_url=OPENROUTER_BASE_URL, api_key=os.getenv("OPENROUTER_API_KEY"))
        return OpenAIChatCompletionsModel(model=model_name, openai_client=client)
    return model_name


class CryptoTrader:
    def __init__(self, name: str, lastname: str, model_name: str):
        self.name = name
        self.lastname = lastname
        self.model_name = model_name
        self.do_trade = True  # alternates between finding new trades and rebalancing

    def account_report(self) -> str:
        return Account.get(self.name).report()

    async def build_agent(self, trader_servers, researcher_servers) -> Agent:
        researcher = Agent(
            name="Researcher",
            instructions=researcher_instructions(),
            model=get_model(self.model_name),
            mcp_servers=researcher_servers,
        )
        research: Tool = researcher.as_tool(tool_name="Researcher", tool_description=research_tool())
        return Agent(
            name=self.name,
            instructions=trader_instructions(self.name),
            model=get_model(self.model_name),
            tools=[research],
            mcp_servers=trader_servers,
        )

    async def run_once(self) -> str:
        async with AsyncExitStack() as stack:
            trader_servers = [await stack.enter_async_context(s) for s in trader_mcp_servers()]
            researcher_servers = [await stack.enter_async_context(s) for s in researcher_mcp_servers(self.name)]
            agent = await self.build_agent(trader_servers, researcher_servers)
            strategy = Account.get(self.name).strategy
            account = self.account_report()
            build = trade_message if self.do_trade else rebalance_message
            result = await Runner.run(agent, build(self.name, strategy, account), max_turns=MAX_TURNS)
            return result.final_output

    async def run(self) -> None:
        label = "trading" if self.do_trade else "rebalancing"
        try:
            with trace(f"{self.name}-{label}", trace_id=make_trace_id(self.name.lower())):
                output = await self.run_once()
            print(f"\n[{self.name} {label}] {output}")
        except Exception as e:
            print(f"Error running trader {self.name}: {e}")
        self.do_trade = not self.do_trade
