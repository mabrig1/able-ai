"""CRUD service for persistent research notes and econometric hypotheses."""

from typing import Any, Dict, List, Optional
from backend.database import get_connection


def list_notes(search: str = "", category: str = "") -> List[Dict[str, Any]]:
    sql = "SELECT * FROM research_notes WHERE 1=1"
    params: List[Any] = []
    if search:
        like = f"%{search.strip()}%"
        sql += " AND (title LIKE ? OR content LIKE ?)"
        params += [like, like]
    if category:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY updated_at DESC, id DESC"
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_note(note_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM research_notes WHERE id = ?", (note_id,)
        ).fetchone()
        return dict(row) if row else None


def create_note(title: str, category: str, content: str) -> Dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO research_notes (title, category, content)
            VALUES (?, ?, ?)
            """,
            (title.strip(), category.strip() or "General", content.strip()),
        )
        new_id = cur.lastrowid
    return get_note(new_id)


def update_note(
    note_id: int,
    title: Optional[str] = None,
    category: Optional[str] = None,
    content: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    existing = get_note(note_id)
    if not existing:
        return None

    new_title = title.strip() if title is not None else existing["title"]
    new_category = category.strip() if category is not None else existing["category"]
    new_content = content.strip() if content is not None else existing["content"]

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE research_notes
            SET title = ?, category = ?, content = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (new_title, new_category, new_content, note_id),
        )
    return get_note(note_id)


def delete_note(note_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM research_notes WHERE id = ?", (note_id,))
        return cur.rowcount > 0
