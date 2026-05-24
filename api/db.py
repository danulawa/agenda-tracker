import os
from contextlib import contextmanager
import psycopg2
from psycopg2.pool import SimpleConnectionPool
from psycopg2.extras import RealDictCursor

# Initialize database pool. In serverless environment, pool size should be small.
db_url = os.environ.get("DATABASE_URL")
if not db_url:
    # Try a local default if not set, but raise warning
    db_url = "postgresql://postgres:NextPG18@localhost:5432/postgres"

try:
    # pool minconns=1, maxconns=10 to manage serverless connection spikes safely
    pool = SimpleConnectionPool(1, 10, dsn=db_url)
except Exception as e:
    print(f"Error initializing connection pool: {e}")
    pool = None

@contextmanager
def get_db_connection():
    """Context manager to check out a connection from the pool and return it, ensuring safe return."""
    if not pool:
        # Fallback direct connection if pool failed to initialize
        conn = psycopg2.connect(db_url)
        try:
            yield conn
        finally:
            conn.close()
        return

    conn = pool.getconn()
    try:
        # Enforce search path and commit automatically
        conn.autocommit = True
        with conn.cursor() as cursor:
            cursor.execute("SET search_path TO agendatrack, public;")
        yield conn
    except Exception:
        # If transaction was in progress and failed, rollback
        if conn and not conn.closed:
            conn.rollback()
        raise
    finally:
        if conn and not conn.closed:
            pool.putconn(conn)

def get_system_state():
    """Retrieve the current single-row system state."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT mode, manual_active_item_id FROM state WHERE id = 1 LIMIT 1;")
            state = cur.fetchone()
            if not state:
                # If row is missing, insert and return default
                cur.execute("INSERT INTO state (id, mode) VALUES (1, 'auto') ON CONFLICT DO NOTHING;")
                cur.execute("SELECT mode, manual_active_item_id FROM state WHERE id = 1 LIMIT 1;")
                state = cur.fetchone()
            return dict(state)

def get_all_agenda_items():
    """Retrieve all agenda items sorted chronologically by start time."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name, start_time, end_time, description FROM agenda_items ORDER BY start_time ASC;")
            return [dict(row) for row in cur.fetchall()]

def get_agenda_item(item_id):
    """Retrieve a single agenda item by ID."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name, start_time, end_time, description FROM agenda_items WHERE id = %s;", (item_id,))
            row = cur.fetchone()
            return dict(row) if row else None

def get_auto_active_item(cur):
    """Internal helper to calculate the current time-aligned active item."""
    # Find item where current time is between start and end
    cur.execute(
        "SELECT id, name, start_time, end_time, description FROM agenda_items "
        "WHERE CURRENT_TIMESTAMP >= start_time AND CURRENT_TIMESTAMP <= end_time "
        "ORDER BY start_time ASC LIMIT 1;"
    )
    current = cur.fetchone()
    if current:
        return dict(current)
    return None

def get_live_agenda():
    """
    Get the complete live agenda view including:
    - current_item: active session details (either by auto clock or manual override)
    - upcoming_items: future sessions
    - past_items: finished sessions
    - state: the system mode and settings
    """
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # 1. Get system state
            cur.execute("SELECT mode, manual_active_item_id FROM state WHERE id = 1 LIMIT 1;")
            state_row = cur.fetchone()
            if not state_row:
                # Ensure row exists
                cur.execute("INSERT INTO state (id, mode) VALUES (1, 'auto') ON CONFLICT DO NOTHING;")
                state_row = {"mode": "auto", "manual_active_item_id": None}
            
            mode = state_row["mode"]
            manual_id = state_row["manual_active_item_id"]
            
            current_item = None
            
            # 2. Determine Current Active Item
            if mode == 'manual' and manual_id is not None:
                cur.execute("SELECT id, name, start_time, end_time, description FROM agenda_items WHERE id = %s;", (manual_id,))
                current_item = cur.fetchone()
                if current_item:
                    current_item = dict(current_item)
            
            # If manual item wasn't found or mode is auto, fall back to auto calculation
            if not current_item:
                current_item = get_auto_active_item(cur)
                # If we are in manual mode but the pointer was invalid, sync it to current auto item
                if mode == 'manual' and current_item:
                    cur.execute("UPDATE state SET manual_active_item_id = %s WHERE id = 1;", (current_item["id"],))
            
            # 3. Retrieve Upcoming and Past lists based on active item boundaries
            if current_item:
                # Upcoming: items starting at or after the current item's end time, ordered chronologically
                cur.execute(
                    "SELECT id, name, start_time, end_time, description FROM agenda_items "
                    "WHERE start_time >= %s AND id != %s ORDER BY start_time ASC;",
                    (current_item["end_time"], current_item["id"])
                )
                upcoming = [dict(row) for row in cur.fetchall()]
                
                # Past: items ending at or before current item's start time, ordered reverse chronologically
                cur.execute(
                    "SELECT id, name, start_time, end_time, description FROM agenda_items "
                    "WHERE end_time <= %s AND id != %s ORDER BY start_time DESC;",
                    (current_item["start_time"], current_item["id"])
                )
                past = [dict(row) for row in cur.fetchall()]
            else:
                # No active item (break or empty database)
                # Upcoming: all sessions starting in the future
                cur.execute(
                    "SELECT id, name, start_time, end_time, description FROM agenda_items "
                    "WHERE start_time > CURRENT_TIMESTAMP ORDER BY start_time ASC;"
                )
                upcoming = [dict(row) for row in cur.fetchall()]
                
                # Past: all sessions that ended in the past
                cur.execute(
                    "SELECT id, name, start_time, end_time, description FROM agenda_items "
                    "WHERE end_time < CURRENT_TIMESTAMP ORDER BY start_time DESC;"
                )
                past = [dict(row) for row in cur.fetchall()]

            return {
                "current_item": current_item,
                "upcoming_items": upcoming,
                "past_items": past,
                "state": {
                    "mode": mode,
                    "manual_active_item_id": manual_id
                }
            }

def set_system_mode(mode):
    """Switch the tracker operational mode ('auto' or 'manual')."""
    if mode not in ('auto', 'manual'):
        raise ValueError("Mode must be 'auto' or 'manual'")
        
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if mode == 'manual':
                # Set manual active item to current auto active item so the transition is seamless
                current_auto = get_auto_active_item(cur)
                manual_id = current_auto["id"] if current_auto else None
                
                # If no auto active, select the first chronological item as default
                if not manual_id:
                    cur.execute("SELECT id FROM agenda_items ORDER BY start_time ASC LIMIT 1;")
                    first_item = cur.fetchone()
                    if first_item:
                        manual_id = first_item["id"]
                        
                cur.execute("UPDATE state SET mode = %s, manual_active_item_id = %s WHERE id = 1;", (mode, manual_id))
            else:
                # Switch to auto
                cur.execute("UPDATE state SET mode = %s, manual_active_item_id = NULL WHERE id = 1;", (mode,))
                
            return {"mode": mode, "manual_active_item_id": manual_id if mode == 'manual' else None}

def set_manual_active_item(item_id):
    """Set a specific agenda item as manually active. Automatically forces mode to 'manual'."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # Verify item exists
            cur.execute("SELECT id FROM agenda_items WHERE id = %s;", (item_id,))
            if not cur.fetchone():
                return False
            
            cur.execute("UPDATE state SET mode = 'manual', manual_active_item_id = %s WHERE id = 1;", (item_id,))
            return True

def step_manual_item(direction):
    """
    Step the active item forward or backward through the agenda in manual mode.
    Returns the new active item details.
    """
    if direction not in ('forward', 'backward'):
        raise ValueError("Direction must be 'forward' or 'backward'")
        
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # 1. Fetch all items in order
            cur.execute("SELECT id, name, start_time, end_time, description FROM agenda_items ORDER BY start_time ASC;")
            items = [dict(row) for row in cur.fetchall()]
            
            if not items:
                return None
                
            # 2. Get current manual active item ID
            cur.execute("SELECT manual_active_item_id FROM state WHERE id = 1 LIMIT 1;")
            state_row = cur.fetchone()
            current_id = state_row["manual_active_item_id"] if state_row else None
            
            # If no manual active set, find current auto or default to first
            current_index = -1
            if current_id is not None:
                for idx, item in enumerate(items):
                    if item["id"] == current_id:
                        current_index = idx
                        break
            
            if current_index == -1:
                # Try finding time-aligned auto item index
                current_auto = get_auto_active_item(cur)
                if current_auto:
                    for idx, item in enumerate(items):
                        if item["id"] == current_auto["id"]:
                            current_index = idx
                            break
            
            # Determine target index
            if direction == 'forward':
                target_index = current_index + 1
                if target_index >= len(items):
                    target_index = len(items) - 1 # Stay at last
            else:
                target_index = current_index - 1
                if target_index < 0:
                    target_index = 0 # Stay at first
                    
            if current_index == -1 and direction == 'backward':
                target_index = 0
            elif current_index == -1 and direction == 'forward':
                target_index = 0
                
            target_item = items[target_index]
            
            # Update database
            cur.execute("UPDATE state SET mode = 'manual', manual_active_item_id = %s WHERE id = 1;", (target_item["id"],))
            return target_item

def create_agenda_item(name, start_time, end_time, description=None):
    """Create a new agenda item."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "INSERT INTO agenda_items (name, start_time, end_time, description) "
                "VALUES (%s, %s, %s, %s) RETURNING id, name, start_time, end_time, description;",
                (name, start_time, end_time, description)
            )
            return dict(cur.fetchone())

def update_agenda_item(item_id, name, start_time, end_time, description=None):
    """Update an existing agenda item."""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "UPDATE agenda_items SET name = %s, start_time = %s, end_time = %s, description = %s "
                "WHERE id = %s RETURNING id, name, start_time, end_time, description;",
                (name, start_time, end_time, description, item_id)
            )
            row = cur.fetchone()
            return dict(row) if row else None

def delete_agenda_item(item_id):
    """Delete an agenda item."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM agenda_items WHERE id = %s;", (item_id,))
            return True
