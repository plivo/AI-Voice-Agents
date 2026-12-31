"""What the agent can do besides talk."""

import os

from loguru import logger
from pipecat.services.llm_service import FunctionCallParams
from plivo_agent import transfer_call


async def transfer_to_human(params: FunctionCallParams, reason: str, last_words: str) -> None:
    """Put the caller through to a person.

    Args:
        reason: What the caller needs, in a few words.
        last_words: The last thing you say to the caller before the person's phone rings.
    """
    logger.info(f"Putting the caller through: {reason}")
    await transfer_call(params, to=os.environ["HUMAN_NUMBER"], last_words=last_words)
