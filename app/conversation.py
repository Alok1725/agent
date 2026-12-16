"""One turn of a conversation, shared by the terminal chat, the web chat and voice."""


async def ask(agent, config, text: str) -> str:
    result = await agent.ainvoke({"messages": [("user", text)]}, config)
    return result["messages"][-1].text
