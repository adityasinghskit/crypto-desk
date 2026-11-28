"""Push notifications through Pushover. Without PUSHOVER_USER and PUSHOVER_TOKEN, messages are only printed."""

import os

import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

load_dotenv(override=True)

PUSHOVER_URL = "https://api.pushover.net/1/messages.json"

mcp = FastMCP("push_server")


class PushModelArgs(BaseModel):
    message: str = Field(description="A brief message to push")


@mcp.tool()
def push(args: PushModelArgs) -> str:
    """Send a push notification with this brief message"""
    user, token = os.getenv("PUSHOVER_USER"), os.getenv("PUSHOVER_TOKEN")
    if not (user and token):
        return "Push notifications are not configured; message not sent"
    requests.post(PUSHOVER_URL, data={"user": user, "token": token, "message": args.message}, timeout=15)
    return "Push notification sent"


if __name__ == "__main__":
    mcp.run(transport="stdio")
