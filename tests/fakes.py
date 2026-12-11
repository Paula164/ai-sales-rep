import json
from types import SimpleNamespace


def tool_call(name: str, /, **arguments) -> SimpleNamespace:
    """What the model returns when it asks us to run a tool.

    The `/` makes `name` positional-only, so a tool argument can also be called `name`.
    """
    return SimpleNamespace(
        type="function_call",
        name=name,
        arguments=json.dumps(arguments),
        call_id=f"call_{name}",
    )


class FakeEmbeddingsAPI:
    """Stands in for client.embeddings: returns `vector` for every text it gets."""

    def __init__(self):
        self.vector = None  # each test sets the query vector it wants
        self.inputs = []  # every text we were asked to embed

    def create(self, model, input):
        self.inputs.extend(input)
        return SimpleNamespace(data=[SimpleNamespace(embedding=self.vector) for _ in input])


class FakeOpenAI:
    """Stands in for the OpenAI client and replays a script of model outputs.

    Each step in the script is one model response:
    - a str: the model answers with that text
    - a list of tool_call(...): the model asks to run those tools
    - an Exception: the OpenAI call fails with it
    """

    def __init__(self):
        self.responses = self  # so our code can call client.responses.create(...)
        self.embeddings = FakeEmbeddingsAPI()  # and client.embeddings.create(...)
        self.steps = []
        self.requests = []

    def script(self, *steps):
        self.steps.extend(steps)

    def create(self, **kwargs):
        self.requests.append(kwargs)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            return SimpleNamespace(output=[SimpleNamespace(type="message")], output_text=step)
        return SimpleNamespace(output=step, output_text="")

    def tool_results(self, request: int = -1) -> list[dict]:
        """Tool results our code sent back to the model in one request (the latest by default)."""
        items = self.requests[request]["input"]
        return [
            json.loads(item["output"])
            for item in items
            if isinstance(item, dict) and item.get("type") == "function_call_output"
        ]
