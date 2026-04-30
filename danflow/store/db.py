"""DBStore — reads session data from PostgreSQL.

Data is written by sync push endpoints; this store only reads.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from ..models import Identity, Message, Project, Session
from ..state_engine import ACTIVE_THRESHOLD, compute_session_state
from ..timefmt import iso_from_datetime, normalize_message_ts


class DBStore:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self._sf = session_factory
        self._dismissed: set[str] = set()

    async def startup(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass

    async def get_sessions(self, *, identity_filter: str | None = None) -> list[dict]:
        async with self._sf() as db:
            query = (
                select(Session)
                .where(Session.parent_session_id.is_(None))
                .options(
                    selectinload(Session.identity),
                    selectinload(Session.project),
                    selectinload(Session.children).selectinload(Session.identity),
                )
            )
            if identity_filter:
                query = query.join(Session.identity).where(
                    func.lower(Identity.name) == identity_filter.lower()
                )
            result = await db.execute(query)
            sessions = result.scalars().unique().all()

            items = []
            for sess in sessions:
                msgs = await self._msg_summary(sess.id, db)
                state_info = compute_session_state(msgs, sess.last_updated)

                children_items = []
                for child in sess.children:
                    child_msgs = await self._msg_summary(child.id, db)
                    child_state = compute_session_state(child_msgs, child.last_updated)
                    children_items.append({
                        "id": str(child.id),
                        "key": child.file_path,
                        "source": child.source,
                        "state": child_state["state"],
                        "snippet": child_state["snippet"],
                        "inputType": child_state["inputType"],
                        "msgCount": child.msg_count,
                        "ageSec": _age_sec(child.last_updated),
                        "turns": sum(1 for m in child_msgs if m.get("role") == "user"),
                        "lastModified": child.last_updated.timestamp() if child.last_updated else 0,
                        "lastUpdatedIso": iso_from_datetime(child.last_updated),
                    })

                if state_info["state"] == "waiting_input" and sess.file_path in self._dismissed:
                    state_info["state"] = "idle"
                    state_info["inputType"] = None

                active = _age_sec(sess.last_updated) < ACTIVE_THRESHOLD
                items.append({
                    "id": str(sess.id),
                    "key": sess.file_path,
                    "source": sess.source,
                    "project": sess.project.canonical_name if sess.project else "unknown",
                    "turns": sum(1 for m in msgs if m.get("role") == "user"),
                    "msgCount": sess.msg_count,
                    "active": active,
                    "lastModified": sess.last_updated.timestamp() if sess.last_updated else 0,
                    "ageSec": _age_sec(sess.last_updated),
                    "lastUpdatedIso": iso_from_datetime(sess.last_updated),
                    "firstSeenIso": iso_from_datetime(sess.first_seen),
                    "state": state_info["state"],
                    "snippet": state_info["snippet"],
                    "phase": state_info["phase"],
                    "inputType": state_info["inputType"],
                    "identity": {
                        "name": sess.identity.name,
                        "callSign": sess.identity.call_sign,
                    } if sess.identity else None,
                    "children": sorted(children_items, key=lambda x: -x["lastModified"]),
                    "subCount": len(children_items),
                })

            items.sort(key=lambda x: (not x["active"], -x["lastModified"]))
            return items

    async def get_session_detail(self, session_id: str) -> dict | None:
        """Resolve session by UUID (``Session.id``) or by ``file_path``.

        The web UI navigates with ``key`` from ``GET /api/sessions``, which for
        DBStore is the synced ``file_path``, not the database id — so both must work.
        """
        async with self._sf() as db:
            sess = None
            try:
                uid = uuid.UUID(session_id)
            except ValueError:
                uid = None
            if uid is not None:
                result = await db.execute(
                    select(Session)
                    .where(Session.id == uid)
                    .options(
                        selectinload(Session.identity),
                        selectinload(Session.project),
                    )
                )
                sess = result.scalar_one_or_none()
            if sess is None:
                # ``file_path`` is unique per identity, not globally; disambiguate by latest activity.
                result = await db.execute(
                    select(Session)
                    .where(Session.file_path == session_id)
                    .options(
                        selectinload(Session.identity),
                        selectinload(Session.project),
                    )
                    .order_by(Session.last_updated.desc())
                    .limit(1)
                )
                sess = result.scalars().first()
            if not sess:
                return None

            msg_result = await db.execute(
                select(Message)
                .where(Message.session_id == sess.id)
                .order_by(Message.seq)
            )
            messages = msg_result.scalars().all()

            return {
                "id": str(sess.id),
                "source": sess.source,
                "project": sess.project.canonical_name if sess.project else "unknown",
                "lastUpdatedIso": iso_from_datetime(sess.last_updated),
                "firstSeenIso": iso_from_datetime(sess.first_seen),
                "identity": {
                    "name": sess.identity.name,
                    "callSign": sess.identity.call_sign,
                } if sess.identity else None,
                "messages": [
                    {
                        "role": m.role,
                        "text": m.content,
                        "ts": m.timestamp,
                        "tsIso": normalize_message_ts(m.timestamp),
                        "tool_name": m.tool_name,
                        "has_hard_input": m.has_hard_input,
                        "hard_question": m.hard_question,
                    }
                    for m in messages
                ],
            }

    async def get_projects(self) -> list[dict]:
        async with self._sf() as db:
            result = await db.execute(
                select(Project).options(
                    selectinload(Project.sessions).selectinload(Session.identity)
                )
            )
            projects = result.scalars().unique().all()

            items = []
            for proj in projects:
                if not proj.sessions:
                    continue
                identity_map: dict[str, dict] = {}
                active_count = 0
                last_activity = 0.0
                main_count = 0

                for sess in proj.sessions:
                    if sess.parent_session_id:
                        continue
                    main_count += 1
                    ts = sess.last_updated.timestamp() if sess.last_updated else 0
                    if ts > last_activity:
                        last_activity = ts
                    if _age_sec(sess.last_updated) < ACTIVE_THRESHOLD:
                        active_count += 1
                    if sess.identity:
                        iname = sess.identity.name
                        if iname not in identity_map:
                            identity_map[iname] = {
                                "name": iname,
                                "callSign": sess.identity.call_sign,
                                "sessions": 0,
                            }
                        identity_map[iname]["sessions"] += 1

                items.append({
                    "name": proj.canonical_name,
                    "gitRemote": proj.git_remote,
                    "sessionCount": main_count,
                    "activeCount": active_count,
                    "lastActivity": last_activity,
                    "identities": list(identity_map.values()),
                })

            items.sort(key=lambda x: -x["lastActivity"])
            return items

    async def dismiss_session(self, session_key: str) -> None:
        self._dismissed.add(session_key)

    # ── Internal ─────────────────────────────────────────────────

    @staticmethod
    async def _msg_summary(session_id, db: AsyncSession) -> list[dict]:
        result = await db.execute(
            select(Message.role, Message.content, Message.has_hard_input)
            .where(Message.session_id == session_id)
            .order_by(Message.seq)
        )
        return [{"role": r[0], "text": r[1], "has_hard_input": r[2]} for r in result.all()]


def _age_sec(dt: datetime | None) -> int:
    if dt is None:
        return 999999
    return int(time.time() - dt.timestamp())
