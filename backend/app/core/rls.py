"""Transaction-scoped PostgreSQL Row Level Security (RLS) context helper.

Sets PostgreSQL transaction-local role and identity variables via SET LOCAL / set_config(..., true)
so pooled connections automatically reset identity at transaction commit or rollback.
Active when settings.enforce_db_rls is True and connected to PostgreSQL.
"""
from sqlalchemy import Connection, event, text
from sqlalchemy.orm import Session, SessionTransaction

from app.core.config import settings


def _exec_local_rls(conn: Connection, user_id: str, role: str) -> None:
    if conn.dialect.name != "postgresql":
        return
    conn.execute(text("SET LOCAL ROLE ecotrace_app"))
    conn.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": str(user_id)},
    )
    conn.execute(
        text("SELECT set_config('app.current_user_role', :role, true)"),
        {"role": str(role)},
    )


@event.listens_for(Session, "after_begin")
def _apply_rls_on_transaction_begin(
    session: Session, _transaction: SessionTransaction, connection: Connection
) -> None:
    if not settings.enforce_db_rls:
        return
    uid = session.info.get("rls_user_id")
    role = session.info.get("rls_role")
    if uid and role:
        _exec_local_rls(connection, uid, role)


def apply_rls_context(db: Session, user_id: str, role: str) -> bool:
    """Bind user identity to the current and subsequent transactions on this Session."""
    db.info["rls_user_id"] = str(user_id)
    db.info["rls_role"] = str(role)

    if not settings.enforce_db_rls:
        return False

    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return False

    conn = db.connection()
    _exec_local_rls(conn, str(user_id), str(role))
    return True
