"""What the receptionist can do besides talk."""

from loguru import logger
from pipecat.services.llm_service import FunctionCallParams


async def book_trial(params: FunctionCallParams, name: str, day: str, time: str) -> None:
    """Book a free trial class.

    Args:
        name: The caller's name.
        day: The day of the class, such as "Thursday".
        time: Either "7 AM" or "6 PM".
    """
    logger.info(f"Trial booked: {name}, {day} at {time}")  # your booking system goes here
    await params.result_callback({"booked": True})
