from typing import Literal

from openai.types.shared.reasoning_effort import ReasoningEffort


class ModelPolicy:
    NARRATOR: Literal["gpt-6-luna"] = "gpt-6-luna"
    ACTION_PARSER: Literal["gpt-6-luna"] = "gpt-6-luna"
    SUMMARIZER: Literal["gpt-6-luna"] = "gpt-6-luna"
    CAMPAIGN_TITLE: Literal["gpt-6-luna"] = "gpt-6-luna"
    MEMORY_REFLECTION: Literal["gpt-6-luna"] = "gpt-6-luna"
    DIRECTOR: Literal["gpt-6-luna"] = "gpt-6-luna"

    NARRATOR_REASONING_EFFORT: ReasoningEffort = "medium"
    STARTER_ABILITY_REASONING_EFFORT: ReasoningEffort = "none"
    ACTION_PARSER_REASONING_EFFORT: ReasoningEffort = "none"
    SUMMARIZER_REASONING_EFFORT: ReasoningEffort = "none"
    CAMPAIGN_TITLE_REASONING_EFFORT: ReasoningEffort = "none"
    MEMORY_REFLECTION_REASONING_EFFORT: ReasoningEffort = "none"
    DIRECTOR_REASONING_EFFORT: ReasoningEffort = "none"

    @classmethod
    def narrator_model(cls) -> str:
        return cls.NARRATOR

    @classmethod
    def action_parser_model(cls) -> str:
        return cls.ACTION_PARSER

    @classmethod
    def summarizer_model(cls) -> str:
        return cls.SUMMARIZER

    @classmethod
    def campaign_title_model(cls) -> str:
        return cls.CAMPAIGN_TITLE

    @classmethod
    def memory_reflection_model(cls) -> str:
        return cls.MEMORY_REFLECTION

    @classmethod
    def director_model(cls) -> str:
        return cls.DIRECTOR

    @classmethod
    def narrator_reasoning_effort(cls) -> ReasoningEffort:
        return cls.NARRATOR_REASONING_EFFORT

    @classmethod
    def starter_ability_reasoning_effort(cls) -> ReasoningEffort:
        return cls.STARTER_ABILITY_REASONING_EFFORT

    @classmethod
    def action_parser_reasoning_effort(cls) -> ReasoningEffort:
        return cls.ACTION_PARSER_REASONING_EFFORT

    @classmethod
    def summarizer_reasoning_effort(cls) -> ReasoningEffort:
        return cls.SUMMARIZER_REASONING_EFFORT

    @classmethod
    def campaign_title_reasoning_effort(cls) -> ReasoningEffort:
        return cls.CAMPAIGN_TITLE_REASONING_EFFORT

    @classmethod
    def memory_reflection_reasoning_effort(cls) -> ReasoningEffort:
        return cls.MEMORY_REFLECTION_REASONING_EFFORT

    @classmethod
    def director_reasoning_effort(cls) -> ReasoningEffort:
        return cls.DIRECTOR_REASONING_EFFORT
