import logging
import os

from google import genai
from a2a_kit.contracts import Failed, Final, Progress, TaskInput
from a2a_kit.errors import public_error

log = logging.getLogger(__name__)


class GeminiResearchAgent:

    def __init__(self):
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    async def handle(self, task: TaskInput):
        question = task.text.strip()

        if not question:
            yield Failed("Please provide a research question.")
            return

        yield Progress("Gemini is researching your question...")

        try:
            async with genai.Client().aio as client:
                response = await client.models.generate_content(
                    model=self.model,
                    contents=question
                )

            answer = response.text

            if not answer:
                yield Failed("Gemini returned an empty response.")
                return

            yield Final(
                text=answer,
                data={
                    "agent": "Gemini Research Agent",
                    "model": self.model
                }
            )

        except Exception as e:
            log.exception("Gemini request failed")
            yield Failed(f"Gemini request failed: {public_error(e)}")
