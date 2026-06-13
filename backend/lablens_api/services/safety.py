FORBIDDEN_PHRASES = {
    "you have ",
    "you are diagnosed",
    "take this medicine",
    "stop taking",
    "prescription",
    "cure ",
}

SAFETY_NOTICE = (
    "LabLens AI is for education only. It does not diagnose, prescribe, or replace "
    "a licensed medical professional."
)


def enforce_educational_safety(text: str) -> str:
    lowered = text.lower()
    for phrase in FORBIDDEN_PHRASES:
        if phrase in lowered:
            return (
                "This result should be discussed with a licensed medical professional. "
                "Lab values need clinical context and cannot be used alone for diagnosis."
            )
    return text

