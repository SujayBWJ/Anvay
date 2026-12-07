def draft_fallback(section_title: str, input_text: str) -> str:
    title = section_title.replace("_", " ").strip().title()
    return (
        f"{title}\n\n{input_text.strip()}\n\n"
        "[student to supply: any required facts, evidence, methods, and results not present above]"
    )
