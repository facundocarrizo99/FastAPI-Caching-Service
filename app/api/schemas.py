"""Pydantic schemas for request/response validation.

Validation happens at the API boundary — domain logic trusts its inputs.
"""

from pydantic import BaseModel, model_validator


class PayloadRequest(BaseModel):
    list_1: list[str]
    list_2: list[str]

    @model_validator(mode="after")
    def lists_must_be_equal_length(self):
        if len(self.list_1) != len(self.list_2):
            raise ValueError(
                f"list_1 (length {len(self.list_1)}) and list_2 "
                f"(length {len(self.list_2)}) must be of equal length"
            )
        return self


class PayloadResponse(BaseModel):
    """Shared response schema for both create and read endpoints.

    Identical structure — separated aliases exist only for OpenAPI clarity.
    """

    id: int
    result: list[str]


# Aliases for OpenAPI documentation — distinct operation names, same shape
PayloadCreateResponse = PayloadResponse
PayloadReadResponse = PayloadResponse
