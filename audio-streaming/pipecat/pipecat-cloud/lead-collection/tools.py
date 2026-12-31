"""What the agent can do besides talk."""

from loguru import logger
from pipecat.services.llm_service import FunctionCallParams


async def save_lead(params: FunctionCallParams, name: str, need: str, phone: str, call_back: str) -> None:
    """Save the caller's details, so an adviser can call them back.

    Args:
        name: The caller's name.
        need: What they need, in a few words.
        phone: Their phone number, in digits.
        call_back: The best time to call, such as "tomorrow morning".
    """
    logger.info(f"New lead: {name}, {phone}, {need}, call back {call_back}")  # your CRM goes here
    await params.result_callback({"saved": True})
