"""What the agent can do besides talk."""

from loguru import logger
from pipecat.services.llm_service import FunctionCallParams


async def save_answer(params: FunctionCallParams, answer: str) -> None:
    """Save the patient's answer.

    Args:
        answer: "coming", "stop calling", or the day that suits them better.
    """
    logger.info(f"Patient's answer: {answer}")  # your booking system goes here
    await params.result_callback({"saved": True})
