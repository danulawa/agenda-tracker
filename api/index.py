import os
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, render_template, jsonify, request

# Load environment variables
load_dotenv()

# Import local db and auth helpers
from .db import (
    get_live_agenda,
    get_all_agenda_items,
    get_agenda_item,
    set_system_mode,
    set_manual_active_item,
    step_manual_item,
    create_agenda_item,
    update_agenda_item,
    delete_agenda_item
)
from .auth import require_auth

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "agendatrack-default-super-secret-key-12938")

@app.context_processor
def inject_supabase_credentials():
    return {
        "supabase_url": os.environ.get("SUPABASE_URL", ""),
        "supabase_anon_key": os.environ.get("SUPABASE_ANON_KEY", "")
    }

# --- HTML Page Routers ---

@app.route("/")
def page_user_view():
    """Serves the main public User view with the live agenda tracking."""
    return render_template("index.html")

@app.route("/login")
def page_login_view():
    """Serves the authentication portal supporting Supabase Email/Password and Google OAuth."""
    return render_template("login.html")

@app.route("/admin")
def page_admin_view():
    """Serves the Admin Panel dashboard containing mode switches and stepping triggers."""
    return render_template("admin.html")

@app.route("/admin/manage")
def page_manage_view():
    """Serves the Agenda Manager where admin users perform full CRUD operations on agenda items."""
    return render_template("manage.html")

# --- Public API Endpoints ---

@app.route("/api/live", methods=["GET"])
def api_get_live_agenda():
    """
    Public endpoint providing current active agenda item details,
    upcoming list, past list, and tracking mode. Checked regularly by the UI.
    """
    try:
        agenda = get_live_agenda()
        return jsonify(agenda), 200
    except Exception as e:
        app.logger.error(f"Error in api_get_live_agenda: {e}")
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500

# --- Authenticated Admin API Endpoints ---

@app.route("/api/admin/set-mode", methods=["POST"])
@require_auth
def api_set_mode():
    """Switch the current operational state between auto (time-aligned) and manual."""
    data = request.get_json() or {}
    mode = data.get("mode")
    
    if not mode or mode not in ("auto", "manual"):
        return jsonify({"error": "Bad Request", "message": "Mode must be 'auto' or 'manual'."}), 400
        
    try:
        new_state = set_system_mode(mode)
        return jsonify({
            "success": True,
            "message": f"System switched to {mode} mode successfully.",
            "state": new_state
        }), 200
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

@app.route("/api/admin/set-active-item", methods=["POST"])
@require_auth
def api_set_active_item():
    """Manually force active state onto a single agenda item ID (automatically triggers manual mode)."""
    data = request.get_json() or {}
    item_id = data.get("id")
    
    if item_id is None:
        return jsonify({"error": "Bad Request", "message": "Agenda item ID is required."}), 400
        
    try:
        success = set_manual_active_item(int(item_id))
        if success:
            return jsonify({
                "success": True,
                "message": f"Successfully forced active item to ID {item_id}."
            }), 200
        else:
            return jsonify({"error": "Not Found", "message": f"Agenda item with ID {item_id} does not exist."}), 444
    except ValueError:
        return jsonify({"error": "Bad Request", "message": "ID must be an integer."}), 400
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

@app.route("/api/admin/step", methods=["POST"])
@require_auth
def api_step_item():
    """Increment ('forward') or decrement ('backward') the active manual agenda session."""
    data = request.get_json() or {}
    direction = data.get("direction")
    
    if not direction or direction not in ("forward", "backward"):
        return jsonify({"error": "Bad Request", "message": "Direction must be 'forward' or 'backward'."}), 400
        
    try:
        active_item = step_manual_item(direction)
        if active_item:
            return jsonify({
                "success": True,
                "message": f"Stepped {direction} successfully.",
                "active_item": active_item
            }), 200
        else:
            return jsonify({"error": "Not Found", "message": "No agenda items available to step through."}), 404
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

# --- CRUD Operations for Agenda Items ---

@app.route("/api/admin/items", methods=["GET"])
@require_auth
def api_get_items():
    """Retrieve all agenda items (sorted chronologically)."""
    try:
        items = get_all_agenda_items()
        return jsonify(items), 200
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

@app.route("/api/admin/items", methods=["POST"])
@require_auth
def api_create_item():
    """Create a new agenda item."""
    data = request.get_json() or {}
    name = data.get("name")
    start_time_str = data.get("start_time")
    end_time_str = data.get("end_time")
    description = data.get("description")
    
    if not name or not start_time_str or not end_time_str:
        return jsonify({"error": "Bad Request", "message": "Name, start_time, and end_time are required fields."}), 400
        
    try:
        # Validate that times are logical
        start_time = datetime.fromisoformat(start_time_str.replace("Z", "+00:00"))
        end_time = datetime.fromisoformat(end_time_str.replace("Z", "+00:00"))
        
        if end_time <= start_time:
            return jsonify({"error": "Bad Request", "message": "End time must be strictly after start time."}), 400
            
        new_item = create_agenda_item(name, start_time_str, end_time_str, description)
        return jsonify({
            "success": True,
            "message": "Agenda item created successfully.",
            "item": new_item
        }), 201
    except ValueError as e:
        return jsonify({"error": "Bad Request", "message": f"Invalid ISO date format: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

@app.route("/api/admin/items/<int:item_id>", methods=["PUT"])
@require_auth
def api_update_item(item_id):
    """Update details of an existing agenda item."""
    data = request.get_json() or {}
    name = data.get("name")
    start_time_str = data.get("start_time")
    end_time_str = data.get("end_time")
    description = data.get("description")
    
    if not name or not start_time_str or not end_time_str:
        return jsonify({"error": "Bad Request", "message": "Name, start_time, and end_time are required fields."}), 400
        
    try:
        # Validate time logic
        start_time = datetime.fromisoformat(start_time_str.replace("Z", "+00:00"))
        end_time = datetime.fromisoformat(end_time_str.replace("Z", "+00:00"))
        
        if end_time <= start_time:
            return jsonify({"error": "Bad Request", "message": "End time must be strictly after start time."}), 400
            
        updated_item = update_agenda_item(item_id, name, start_time_str, end_time_str, description)
        if updated_item:
            return jsonify({
                "success": True,
                "message": "Agenda item updated successfully.",
                "item": updated_item
            }), 200
        else:
            return jsonify({"error": "Not Found", "message": f"Agenda item with ID {item_id} does not exist."}), 404
    except ValueError as e:
        return jsonify({"error": "Bad Request", "message": f"Invalid ISO date format: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

@app.route("/api/admin/items/<int:item_id>", methods=["DELETE"])
@require_auth
def api_delete_item(item_id):
    """Remove an agenda item by ID."""
    try:
        # Check if item exists first
        item = get_agenda_item(item_id)
        if not item:
            return jsonify({"error": "Not Found", "message": f"Agenda item with ID {item_id} does not exist."}), 404
            
        delete_agenda_item(item_id)
        return jsonify({
            "success": True,
            "message": f"Successfully deleted agenda item {item_id}."
        }), 200
    except Exception as e:
        return jsonify({"error": "Database Error", "message": str(e)}), 500

# Vercel Serverless requirements (direct execution runner)
if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
