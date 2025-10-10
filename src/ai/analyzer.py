import time

from pydantic import BaseModel, Field

from src.ai.client import async_client
from src.config import prompts, settings
from src.data.models import CriteriaSet, Issue
from src.logging_ import logger


class AnalysisResponse(BaseModel):
    issues: list[Issue]
    review: str = Field(description="Текст обзора документа в формате markdown")
    accept: bool = Field(description="Принят ли документ по результатам проверки (true - принят, false - не принят)")


async def analyze_document(
    document_id_openai: str | None,
    document_text: str | None,
    criteria: CriteriaSet | None,
    additional_context: str | None = None,
) -> AnalysisResponse:
    """Analyze document using OpenAI API asynchronously."""

    if not document_id_openai and not document_text:
        raise ValueError("Document ID or document text is required")

    logger.info(f"Analyzing document with model: {settings.ai.openai_model}")

    user_prompt = prompts["user"]
    if additional_context:
        user_prompt = f"{user_prompt}\n\nДополнительные пояснения от пользователя:\n{additional_context}"

    if document_id_openai:
        user_message_content = [
            {"type": "input_text", "text": user_prompt},
            {"type": "input_file", "file_id": document_id_openai},
        ]

    elif document_text:
        user_message_content = [
            {"type": "input_text", "text": user_prompt},
            {"type": "input_text", "text": "\n\n\n\f" + document_text},
        ]
    else:
        raise ValueError("Document ID or document text is required")

    user_message = {
        "role": "user",
        "content": user_message_content,
    }

    # Add criteria file if available
    previous_response_id = None
    do_we_need_instructions = True
    if criteria:
        previous_response_id = criteria.previous_response_id
        if previous_response_id:
            response_input_items = await async_client.responses.input_items.list(response_id=previous_response_id)
            for item in response_input_items.data:
                if item.type == "message" and item.role == "system" and item.content[0].type == "input_text":
                    # check if equal to prompt
                    if item.content[0].text != prompts["system"]:
                        logger.info("System instructions in previous response are different from prompt")
                        do_we_need_instructions = True
                        break
                    else:
                        logger.info("Found system instructions in previous response, good")
                        do_we_need_instructions = False
                        break

    try:
        logger.info("Sending request to OpenAI API")
        t1 = time.monotonic()
        response = await async_client.responses.parse(
            model=settings.ai.openai_model,
            text_format=AnalysisResponse,
            instructions=prompts["system"] if do_we_need_instructions else None,
            input=[user_message],
            previous_response_id=previous_response_id,
            temperature=0.2
        )
        t2 = time.monotonic()
        logger.info(f"Time taken on api call: {t2 - t1:.2f} seconds")
        logger.info(response.usage)
        if response.output_parsed is None:
            raise ValueError("Received empty response from OpenAI API")

        analysis_result = response.output_parsed
        logger.info(f"Analysis complete. Found {len(analysis_result.issues)} issues")
        for issue in analysis_result.issues:
            if not issue.recommendation:
                issue.recommendation = ""
            if not issue.corrected_text:
                issue.corrected_text = ""
            if issue.citation == issue.corrected_text:
                issue.corrected_text = ""
        return analysis_result
    except Exception as e:
        logger.error(f"Error analyzing document: {str(e)}", exc_info=True)
        raise
