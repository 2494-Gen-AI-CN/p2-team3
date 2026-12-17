"""The Bedrock chat model, shared by every role."""

from functools import lru_cache

from src import config


@lru_cache(maxsize=1)
def get_chat_model():
    from botocore.config import Config
    from langchain_aws import ChatBedrockConverse

    return ChatBedrockConverse(
        model=config.CHAT_MODEL_ID,
        region_name=config.AWS_REGION,
        credentials_profile_name=config.AWS_PROFILE,
        temperature=config.CHAT_TEMPERATURE,
        max_tokens=config.CHAT_MAX_TOKENS,
        config=Config(retries=config.BOTO_RETRIES),
    )


def structured(schema):
    """The chat model constrained to a Pydantic schema (Bedrock tool-use under the hood)."""
    return get_chat_model().with_structured_output(schema)
