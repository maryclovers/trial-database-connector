"""talks to the connector the way Claude does, over MCP. handy for trying it without Claude.

python ask.py                                   shows the tools
python ask.py missing_readings test=WEIGHT      calls one
"""
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(tool=None, **values):
    here = Path(__file__).parent
    async with stdio_client(StdioServerParameters(command=sys.executable, args=[str(here / "server.py")])) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            if tool is None:
                return "\n".join(f"{t.name}: {t.description.splitlines()[0]}" for t in (await session.list_tools()).tools)
            answer = await session.call_tool(tool, values)
            return "\n".join(part.text for part in answer.content)


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else None
    print(asyncio.run(call(name, **dict(pair.split("=", 1) for pair in sys.argv[2:]))))
