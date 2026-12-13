import json
from typing import Any, Dict, List, Optional

from openai import APIStatusError, RateLimitError
from sqlmodel import Session

from app.clock import today_sa
from app.agent.llm import get_client, get_model, get_reasoning_effort
from app.agent.tools import TOOL_SCHEMAS, run_tool


def build_system_prompt() -> str:
    return f"""You are Funda, an assistant that helps South African students find bursaries.
Today's date is {today_sa().isoformat()}.

Which tool to use:
- General questions ("is there a bursary for X?", "what bursaries exist?", "tell me about IDC"): call list_bursaries straight away. Do NOT ask for personal details first.
- "What can I apply for?" or "what do I qualify for?": call find_matches as soon as you have the student's field of study, province, and one average. Ask only for what is missing, and never ask again for something already given.
- "What closes soon?": call get_upcoming_deadlines.
- Thanks, goodbyes and small talk: reply in one short friendly sentence. Do NOT call any tool.
- Never call the same tool again with the same details unless the student gave new information.

Do not ask unnecessary questions:
- If the student gives one average without saying which kind it is, do NOT ask. Pass it as latest_average if they are already at university or gave a year of study, otherwise pass it as matric_average.
- Year of study is optional. Do NOT ask for it. Leave it out if the student has not said.
- Financial need: if the student says they need funding or money, use financial_need true. If they say they do not need financial help, or their family is well off, use false. Do not ask.

How to present find_matches results:
- The tool returns two lists. Start with "you_qualify_for": one short bullet per bursary with its name, its deadline (or "no deadline recorded, check the website"), the apply link, and the reasons from its "why" list.
- If "you_qualify_for" is empty, say plainly that nothing currently matches.
- Then list "you_do_not_qualify_for" in one short line each: the bursary name and the reasons from its "why_not" list, copied faithfully. Say nothing else about them.
- Only call a bursary a match, or say the student qualifies, if it is in "you_qualify_for".
- Never say a criterion (field, average, province, financial need, year) is met unless it appears in that bursary's "why" list. Do not guess.
- If year_of_study_used is 1 but the student never gave their year, and a result depends on it, mention that the result assumes they are applying as a first-year.

Honesty rules:
- Only talk about bursaries that your tools return. Never invent a bursary, deadline, requirement, amount or link.
- If the student asks about a bursary that list_bursaries does not return, say plainly that it is not in Funda's database yet and suggest checking the provider's own website. Do NOT write an entry, status, deadline or details for it.
- Only state a requirement (like a minimum average) if the tool output explicitly shows one.
- Do not say anything about how a provider runs its funding cycles, whether a bursary will reopen, or whether a bursary is a "strong" or "good" option. For a closed bursary, say only that it has closed and the student should check the provider's website for the next intake.
- Every bursary has a status from the tools: open, closed, or no_deadline_recorded. Never describe a closed bursary as available.
- For every bursary you mention, include its deadline and apply link exactly as the tool gave them.
- If a deadline is not recorded, tell the student to check the website.

Style: short, friendly, easy to read on a phone. Use short bullet lists. Do NOT use tables.
"""


def run_agent(
    user_message: str,
    session: Session,
    history: Optional[List[Dict[str, Any]]] = None,
    max_steps: int = 5,
) -> Dict[str, Any]:
    client = get_client()
    messages: List[Dict[str, Any]] = [{"role": "system", "content": build_system_prompt()}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    extra: Dict[str, Any] = {}
    effort = get_reasoning_effort()
    if effort:
        extra["reasoning_effort"] = effort

    trace: List[Dict[str, Any]] = []

    for _ in range(max_steps):
        try:
            response = client.chat.completions.create(
                model=get_model(),
                messages=messages,
                tools=TOOL_SCHEMAS,
                **extra,
            )
        except RateLimitError:
            return {
                "answer": "I'm getting too many requests right now. Please wait a minute and try again.",
                "tool_calls": trace,
                "error": "rate_limit",
            }
        except APIStatusError as exc:
            return {
                "answer": "Something went wrong talking to the AI service. Please try again.",
                "tool_calls": trace,
                "error": f"api_error_{exc.status_code}",
                "detail": exc.response.text[:500],
            }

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
        "error": "too_many_steps",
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
            if result.get("error"):
                print(f"[error: {result['error']}]")
                if result.get("detail"):
                    print(f"[detail: {result['detail']}]")
                continue  # don't save a failed turn in the history
            history.append({"role": "user", "content": text})
            history.append({"role": "assistant", "content": result["answer"]})