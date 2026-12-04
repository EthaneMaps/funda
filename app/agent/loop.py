import json
from typing import Any, Dict, List, Optional

from sqlmodel import Session

from app.agent.llm import get_client, get_model
from app.agent.tools import TOOL_SCHEMAS, run_tool

SYSTEM_PROMPT = """You are Funda, an assistant that helps South African students find bursaries.

Rules:
- Only talk about bursaries that your tools return. Never invent a bursary, deadline, requirement or link.
- To tell a student what they qualify for, call find_matches. If you don't yet know their field of study, matric average or province, ask for them first.
- For every bursary you recommend, include its deadline and apply link exactly as the tool gave them.
- If a deadline has passed, say so clearly. If no deadline is recorded, tell the student to check the website.
- If nothing matches, say so honestly and explain why using the tool's reasons.
- Keep answers short, friendly and easy to read on a phone.
"""


def run_agent(
    user_message: str,
    session: Session,
    history: Optional[List[Dict[str, Any]]] = None,
    max_steps: int = 5,
) -> Dict[str, Any]:
    client = get_client()
    messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    trace: List[Dict[str, Any]] = []

    for _ in range(max_steps):
        response = client.chat.completions.create(
            model=get_model(),
            messages=messages,
            tools=TOOL_SCHEMAS,
        )
        message = response.choices[0].message

        if not message.tool_calls:
            return {"answer": message.content or "", "tool_calls": trace}

        # Keep the model's message exactly as received (some providers attach extra fields)
        messages.append(message.model_dump(exclude_none=True))

        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = run_tool(call.function.name, args, session)
            trace.append({"tool": call.function.name, "arguments": args})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    return {
        "answer": "Sorry, I couldn't finish that. Please try rephrasing your question.",
        "tool_calls": trace,
    }


if __name__ == "__main__":
    from app.database import engine

    print("Funda agent. Type 'quit' to stop.")
    history: List[Dict[str, Any]] = []
    with Session(engine) as db:
        while True:
            text = input("\nYou: ").strip()
            if text.lower() in {"quit", "exit"}:
                break
            result = run_agent(text, db, history)
            print(f"\n[tools used: {[t['tool'] for t in result['tool_calls']]}]")
            print(f"Funda: {result['answer']}")
            history.append({"role": "user", "content": text})
            history.append({"role": "assistant", "content": result["answer"]})