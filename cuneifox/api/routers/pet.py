"""Cross-device pet-fox sleep state.

Mounted at ``/api/cuneifox/pet`` via ``cuneifox/modules/manifests/server.json``
with the ``learning`` auth policy; the existing ``/api/cuneifox`` learner-surface
mapping already covers the whole prefix. The state is one boolean plus the
server time it changed, persisted in the account-owned settings directory by
:mod:`cuneifox.local.pet`. No model calls and no user content are involved.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from cuneifox.local import pet as cuneifox_pet

router = APIRouter()


class PetStateUpdate(BaseModel):
    """Only the sleep flag can be written; reject anything else outright."""

    model_config = ConfigDict(extra="forbid")

    asleep: StrictBool


class PetStateResponse(BaseModel):
    schema_version: int
    asleep: bool
    updated_at: str | None


@router.get("", response_model=PetStateResponse)
async def get_pet_state(response: Response) -> dict[str, Any]:
    """Return the account's pet sleep state.

    Before the first write this is ``asleep: false`` with ``updated_at: null``;
    clients use the null timestamp to tell "no server preference yet" apart
    from "the server says awake", which is what lets them migrate an existing
    browser-local preference exactly once.
    """

    response.headers["Cache-Control"] = "no-store"
    return cuneifox_pet.get_pet_state()


@router.put("", response_model=PetStateResponse)
async def put_pet_state(
    payload: PetStateUpdate, response: Response
) -> dict[str, Any]:
    """Persist the account's pet sleep flag and return the stored state."""

    response.headers["Cache-Control"] = "no-store"
    return cuneifox_pet.set_pet_state(payload.asleep)
