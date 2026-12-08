from question_schemas import ClarificationQuestion, QuestionLists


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