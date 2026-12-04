import os
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI

# override=True makes the .env file win over any old value stuck in the terminal
load_dotenv(override=True)


def get_client() -> OpenAI:
    """Build a client from the settings in .env. Change .env to switch provider."""
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("LLM_API_KEY is missing. Add it to your .env file.")
    return OpenAI(api_key=api_key.strip(), base_url=os.getenv("LLM_BASE_URL"), max_retries=4)


def get_model() -> str:
    return os.getenv("LLM_MODEL", "openai/gpt-oss-120b")


def get_reasoning_effort() -> Optional[str]:
    """Optional. Lower values use less of the free allowance. Leave unset if the provider doesn't support it."""
    return os.getenv("LLM_REASONING_EFFORT") or None


def ask(prompt: str, system: str = "You are a helpful assistant.") -> str:
    """Send one message to the model and return its text reply."""
    client = get_client()
    response = client.chat.completions.create(
        model=get_model(),
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    print(ask("Say hello to a South African student in one friendly sentence."))