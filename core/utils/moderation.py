import os
from openai import OpenAI
from rest_framework.exceptions import ValidationError

_api_key = os.getenv("OPENAI_API_KEY")
_test_mode = os.getenv("DJANGO_TEST_MODE") == "1"
client = OpenAI(api_key=_api_key) if _api_key and not _test_mode else None

CATEGORY_LABELS = {
    "harassment": "harassing language",
    "harassment_threatening": "threatening language",
    "harassment/threatening": "threatening language",
    "hate": "hate speech",
    "hate_threatening": "threatening hate speech",
    "hate/threatening": "threatening hate speech",
    "violence": "violent content",
    "violence_graphic": "graphic violent content",
    "violence/graphic": "graphic violent content",
    "sexual": "sexual content",
    "sexual_minors": "sexual content involving minors",
    "sexual/minors": "sexual content involving minors",
    "self_harm": "self-harm content",
    "self_harm_intent": "self-harm intent",
    "self-harm/intent": "self-harm intent",
    "self_harm_instructions": "self-harm instructions",
    "self-harm/instructions": "self-harm instructions",
    "illicit": "illegal activity",
    "illicit_violent": "violent illegal activity",
    "illicit/violent": "violent illegal activity",
}

def check_text(text: str) -> dict:
    """
    Send text to OpenAI moderation model.
    Returns dict: flagged (bool), categories (list of flagged category names)
    """
    if not text.strip() or client is None:
        return {"flagged": False, "categories": []}

    response = client.moderations.create(
        model="omni-moderation-latest",
        input=text
    )
    result = response.results[0]

    # Extract only categories that are actually flagged
    flagged_categories = [
        name for name, is_flagged in result.categories.model_dump().items()
        if is_flagged
    ]

    return {
        "flagged": result.flagged,
        "categories": flagged_categories,
    }


def validate_no_bad_content(text: str):
    result = check_text(text)
    if result["flagged"]:
        cats = result["categories"]
        labels = [CATEGORY_LABELS.get(c, c.replace("_", " ")) for c in cats]
        label = ", ".join(labels) if labels else "inappropriate content"
        raise ValidationError({"detail": f"Message blocked: {label}."})