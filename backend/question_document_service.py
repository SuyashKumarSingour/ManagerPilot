from question_schemas import ClarificationQuestion, QuestionLists, RequirementsSummary

EM_FILENAME = "em_questions.txt"
CLIENT_FILENAME = "client_questions.txt"
FINALIZED_FILENAME = "requirements_finalized.txt"
DRAFT_NOTICE = "AI-generated draft. Please review before sharing."


def format_questions(
    title: str,
    questions: list[ClarificationQuestion],
) -> str:
    lines = [title, ""]

    if not questions:
        lines.append("No questions generated.")
    else:
        for number, item in enumerate(questions, start=1):
            lines.append(f"{number}. {item.question}")
            lines.append(f"   Why this matters: {item.reason}")
            lines.append("")

    return "\n".join(lines)


def prepare_question_documents(questions: QuestionLists) -> dict[str, str]:
    return {
        "em": format_questions("EM Questions", questions.em_questions),
        "client": format_questions("Client Questions", questions.client_questions),
    }


def _numbered(items: list[str], empty_message: str) -> list[str]:
    if not items:
        return [empty_message, ""]
    lines = []
    for number, item in enumerate(items, start=1):
        lines.append(f"{number}. {item}")
    lines.append("")
    return lines


def format_final_summary(
    summary: RequirementsSummary,
    *,
    project_name: str,
    finalized_by: str,
    finalized_at: str,
) -> str:
    """Build the downloadable document saved when the EM finalizes requirements."""
    lines = [
        DRAFT_NOTICE,
        "",
        "Requirements Review - Finalized",
        "",
        f"Project: {project_name}",
        f"Finalized by: {finalized_by}",
        f"Finalized at: {finalized_at}",
        "",
        "Summary",
        summary.summary,
        "",
        "Decisions recorded in this conversation",
    ]
    lines.extend(_numbered(summary.decisions, "None recorded."))
    lines.append("Open items at finalization")
    lines.extend(_numbered(summary.open_items, "None recorded."))
    lines.append("Assumptions to confirm")
    lines.extend(_numbered(summary.assumptions, "None recorded."))
    lines.append(
        "Reminder: this summary was drafted by AI from the conversation. "
        "Confirm it against the source requirements before sharing it."
    )
    return "\n".join(lines)