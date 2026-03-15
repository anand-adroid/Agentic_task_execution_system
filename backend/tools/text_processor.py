"""Text transformation and analysis (uppercase, lowercase, word count, etc.)."""

import re

from .base import BaseTool, ToolResult


class TextProcessorTool(BaseTool):
    name = "TextProcessorTool"
    description = (
        "Performs text operations: uppercase, lowercase, title case, "
        "word count, character count, reverse, and sentence count."
    )
    keywords = [
        "uppercase", "lowercase", "title case", "title", "word count",
        "character count", "reverse", "text", "count words",
        "count characters", "capitalize", "upper", "lower",
        "sentence count", "sentences", "convert",
    ]

    # Operation name -> handler method name.
    # Checked longest-first so "upper case" matches before "upper".
    OPERATIONS = {
        "uppercase": "_to_uppercase",
        "upper case": "_to_uppercase",
        "upper": "_to_uppercase",
        "lowercase": "_to_lowercase",
        "lower case": "_to_lowercase",
        "lower": "_to_lowercase",
        "title case": "_to_title_case",
        "title": "_to_title_case",
        "capitalize": "_to_title_case",
        "word count": "_word_count",
        "count words": "_word_count",
        "character count": "_char_count",
        "count characters": "_char_count",
        "char count": "_char_count",
        "reverse": "_reverse",
        "sentence count": "_sentence_count",
        "count sentences": "_sentence_count",
    }

    def execute(self, task_input: str) -> ToolResult:
        if not task_input or not task_input.strip():
            return ToolResult(
                success=False,
                output=None,
                error="Empty input provided. Please provide text and an operation.",
            )

        operation, text = self._parse_input(task_input)

        if not text:
            return ToolResult(
                success=False,
                output=None,
                error=(
                    f"No text provided to process. "
                    f"Example: 'convert hello world to uppercase'"
                ),
            )

        handler_name = self.OPERATIONS.get(operation)
        if handler_name is None:
            # Default to uppercase if no explicit operation is detected
            handler_name = "_to_uppercase"
            operation = "uppercase"

        handler = getattr(self, handler_name)
        result = handler(text)
        return ToolResult(
            success=True,
            output=result,
            metadata={"operation": operation, "original_text": text},
        )

    # Parsing

    def _parse_input(self, task_input: str) -> tuple[str, str]:
        """Pull out the operation keyword and the text to operate on."""
        lower = task_input.lower()
        detected_op = ""

        # Check longest operation names first so "upper case" matches
        # before "upper", and "word count" matches before partial hits.
        for op in sorted(self.OPERATIONS, key=len, reverse=True):
            if op in lower:
                detected_op = op
                break

        # Strip the operation phrase and command words to isolate target text
        text = task_input
        if detected_op:
            # Strip the operation keyword and common filler phrases
            pattern = (
                rf"(?i)"
                rf"(convert\s+to\s+|make\s+it\s+|change\s+to\s+|to\s+)?"
                rf"{re.escape(detected_op)}"
                rf"(\s+of\s+|\s+)?"
            )
            text = re.sub(pattern, " ", text).strip().strip("'\"")
            # Strip leftover command verbs at the start
            text = re.sub(
                r"(?i)^(convert|make|change|transform|get|find|do)\s+",
                "", text,
            ).strip()

        return detected_op, text.strip()

    # Operation handlers

    @staticmethod
    def _to_uppercase(text: str) -> str:
        return text.upper()

    @staticmethod
    def _to_lowercase(text: str) -> str:
        return text.lower()

    @staticmethod
    def _to_title_case(text: str) -> str:
        return text.title()

    @staticmethod
    def _word_count(text: str) -> int:
        return len(text.split())

    @staticmethod
    def _char_count(text: str) -> int:
        return len(text)

    @staticmethod
    def _reverse(text: str) -> str:
        return text[::-1]

    @staticmethod
    def _sentence_count(text: str) -> int:
        sentences = re.split(r"[.!?]+", text.strip())
        # Filter out empty strings from the split
        return len([s for s in sentences if s.strip()])
