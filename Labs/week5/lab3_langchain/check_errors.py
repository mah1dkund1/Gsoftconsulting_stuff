"""Lab 3: what LangChain does by default when the model's tool call goes wrong.

A scripted fake model plays chosen replies, so each error path can be forced. No Ollama needed.
Run: python check_errors.py
"""

import agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):  # the real model is told about the tools here, the fake needs nothing
        return self


def call(name, args, call_id="1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


def play(replies, max_steps=5, catch_tool_errors=True):
    """Run the agent with scripted replies. Returns (messages, error) where error is the exception, if any."""
    model = ScriptedModel(messages=iter(replies))
    runner = agent.build_agent(max_steps=max_steps, model=model, catch_tool_errors=catch_tool_errors)
    try:
        result = runner.invoke({"messages": [{"role": "user", "content": "What tasks does Sara have?"}]})
        return result["messages"], None
    except Exception as error:
        return None, error


def tool_messages(messages):
    return [(m.status, m.content) for m in messages if m.type == "tool"]


# A: a tool that does not exist
messages, error = play([call("delete_tasks", {}), AIMessage(content="I cannot do that.")])
print("A unknown tool       ->", error or tool_messages(messages))

# B: invalid arguments, then the model corrects itself
messages, error = play(
    [call("search_tasks", {"name": "Sara"}), call("search_tasks", {"assignee": "Sara"}, "2"), AIMessage(content="Two tasks.")]
)
print("B invalid arguments  ->", error or tool_messages(messages))

# C: the tool itself raises
real_func = agent.search_tasks.func


def broken(assignee):
    raise RuntimeError("database is down")


agent.search_tasks.func = broken
try:
    script = lambda: [call("search_tasks", {"assignee": "Sara"}), AIMessage(content="Sorry, the search failed.")]  # noqa: E731
    messages, error = play(script(), catch_tool_errors=False)
    print("C tool raises, LangChain default ->", f"{type(error).__name__}: {error}" if error else tool_messages(messages))
    messages, error = play(script())
    print("C tool raises, with the middleware ->", f"{type(error).__name__}: {error}" if error else tool_messages(messages))
finally:
    agent.search_tasks.func = real_func

# D: one good and one bad request in the same reply
both = AIMessage(
    content="",
    tool_calls=[
        {"name": "search_tasks", "args": {"assignee": "Sara"}, "id": "1"},
        {"name": "search_tasks", "args": {}, "id": "2"},
    ],
)
messages, error = play([both, AIMessage(content="done")])
print("D good and bad       ->", error or tool_messages(messages))

# E: a model that keeps sending bad calls, stopped by the step limit
messages, error = play([call("search_tasks", {}, str(i)) for i in range(10)])
print("E endless bad calls  ->", f"{type(error).__name__}: {error}" if error else "no error")
