"""Research notes and hypotheses endpoints."""

from fastapi import APIRouter, HTTPException, Query

from backend.schemas import NOTE_CATEGORIES, NoteCreate, NoteUpdate
from backend.services import notes_service

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("")
def list_notes(q: str = Query(default="", max_length=200), category: str = Query(default="", max_length=60)):
    return {"notes": notes_service.list_notes(q, category), "categories": NOTE_CATEGORIES}


@router.post("", status_code=201)
def create_note(payload: NoteCreate):
    return {"note": notes_service.create_note(payload.title, payload.category, payload.content)}


@router.get("/{note_id}")
def get_note(note_id: int):
    note = notes_service.get_note(note_id)
    if not note:
        raise HTTPException(status_code=404, detail="Research note not found.")
    return {"note": note}


@router.put("/{note_id}")
def update_note(note_id: int, payload: NoteUpdate):
    updated = notes_service.update_note(note_id, title=payload.title, category=payload.category, content=payload.content)
    if not updated:
        raise HTTPException(status_code=404, detail="Research note not found.")
    return {"note": updated}


@router.delete("/{note_id}")
def delete_note(note_id: int):
    if not notes_service.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Research note not found.")
    return {"deleted": True, "id": note_id}
