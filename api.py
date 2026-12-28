import os
import hashlib
from flask import Flask, request, jsonify
from flask_cors import CORS
from db import (
    init_db, get_user, create_user, add_balance, deduct_balance,
    get_agent, get_all_agents, add_points, deduct_points,
    add_deposit, get_deposit, get_pending_deposits,
    approve_deposit, reject_deposit, get_user_deposits,
    add_purchase, get_pending_purchases, approve_purchase, reject_purchase,
    add_message, get_open_messages, reply_message,
    get_setting, set_setting, get_stats
)

app = Flask(__name__)
CORS(app)

OWNER_ID = 8697347468

def is_owner(tg_id):
    return int(tg_id) == OWNER_ID

def is_agent(tg_id):
    a = get_agent(int(tg_id))
    return a is not None

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"})

@app.route('/api/register', methods=['POST'])
def api_register():
    d = request.json
    u = create_user(d["tg_id"], d.get("username",""), d.get("first_name",""))
    return jsonify({"tg_id": u["tg_id"], "user_id": u["user_id"], "status": u["status"]})

@app.route('/api/user/<int:tg_id>', methods=['GET'])
def api_get_user(tg_id):
    u = get_user(tg_id)
    if not u:
        return jsonify({"error": "not found"}), 404
    return jsonify({
        "tg_id": u["tg_id"], "username": u["username"], "first_name": u["first_name"],
        "user_id": u["user_id"], "balance": u["balance"],
        "total_deposits": u["total_deposits"], "blocked": u["blocked"]
    })

@app.route('/api/agents', methods=['GET'])
def api_agents():
    a = get_all_agents()
    return jsonify([{"tg_id": x["tg_id"], "username": x["username"], "name": x["name"]} for x in a if x["role"] == "admin"])

@app.route('/api/deposit', methods=['POST'])
def api_deposit():
    d = request.json
    tg_id = int(d["tg_id"])
    agent_tg_id = int(d["agent_tg_id"])
    agent_username = d.get("agent_username", "")
    amount = float(d["amount"])
    method = d.get("method", "Telebirr")
    min_dep = float(get_setting("min_deposit", "50"))
    max_dep = float(get_setting("max_deposit", "15000"))
    if amount < min_dep:
        return jsonify({"error": f"min_deposit_{min_dep}"}), 400
    if amount > max_dep:
        return jsonify({"error": f"max_deposit_{max_dep}"}), 400
    did, ref = add_deposit(tg_id, agent_tg_id, agent_username, amount, method)
    return jsonify({"deposit_id": did, "ref": ref, "status": "pending"})

@app.route('/api/user/<int:tg_id>/deposits', methods=['GET'])
def api_user_deposits(tg_id):
    ds = get_user_deposits(tg_id)
    return jsonify([{
        "id": d["id"], "ref": d["ref"], "amount": d["amount"],
        "method": d["method"], "agent": d["agent_username"], "status": d["status"],
        "created_at": d["created_at"]
    } for d in ds])

@app.route('/api/agent/<int:tg_id>/dashboard', methods=['GET'])
def api_agent_dashboard(tg_id):
    if not is_agent(tg_id):
        return jsonify({"error": "unauthorized"}), 403
    a = get_agent(tg_id)
    pending = get_pending_deposits()
    return jsonify({
        "agent": {"tg_id": a["tg_id"], "username": a["username"], "name": a["name"],
                  "points": a["points"], "total_deposits_approved": a["total_deposits_approved"]},
        "pending_deposits": [{
            "id": d["id"], "ref": d["ref"], "amount": d["amount"],
            "user_tg_id": d["user_tg_id"], "status": d["status"]
        } for d in pending]
    })

@app.route('/api/agent/approve', methods=['POST'])
def api_agent_approve():
    d = request.json
    agent_tg_id = int(d["agent_tg_id"])
    if not is_agent(agent_tg_id):
        return jsonify({"error": "unauthorized"}), 403
    result = approve_deposit(int(d["deposit_id"]), agent_tg_id)
    if not result:
        return jsonify({"error": "not found or already processed"}), 404
    return jsonify({"ok": True, "deposit": result})

@app.route('/api/agent/reject', methods=['POST'])
def api_agent_reject():
    d = request.json
    agent_tg_id = int(d["agent_tg_id"])
    if not is_agent(agent_tg_id):
        return jsonify({"error": "unauthorized"}), 403
    result = reject_deposit(int(d["deposit_id"]))
    if not result:
        return jsonify({"error": "not found"}), 404
    return jsonify({"ok": True})

@app.route('/api/owner/<int:tg_id>/dashboard', methods=['GET'])
def api_owner_dashboard(tg_id):
    if not is_owner(tg_id):
        return jsonify({"error": "unauthorized"}), 403
    stats = get_stats()
    agents = get_all_agents()
    pending = get_pending_purchases()
    return jsonify({
        "stats": stats,
        "agents": [{
            "tg_id": a["tg_id"], "username": a["username"], "name": a["name"],
            "role": a["role"], "points": a["points"], "total_purchased": a["total_purchased"]
        } for a in agents],
        "pending_purchases": [{
            "id": p["id"], "ref": p["ref"], "amount": p["amount"],
            "agent_tg_id": p["agent_tg_id"], "status": p["status"]
        } for p in pending]
    })

@app.route('/api/owner/purchase', methods=['POST'])
def api_owner_purchase():
    d = request.json
    agent_tg_id = int(d["agent_tg_id"])
    amount = float(d["amount"])
    min_p = float(get_setting("min_purchase", "25000"))
    if amount < min_p:
        return jsonify({"error": f"min_purchase_{min_p}"}), 400
    pid, ref = add_purchase(agent_tg_id, amount)
    return jsonify({"purchase_id": pid, "ref": ref, "status": "pending"})

@app.route('/api/owner/approve_purchase', methods=['POST'])
def api_owner_approve_purchase():
    d = request.json
    owner_tg_id = int(d["owner_tg_id"])
    if not is_owner(owner_tg_id):
        return jsonify({"error": "unauthorized"}), 403
    result = approve_purchase(int(d["purchase_id"]), owner_tg_id)
    if not result:
        return jsonify({"error": "not found"}), 404
    return jsonify({"ok": True, "purchase": result})

@app.route('/api/owner/reject_purchase', methods=['POST'])
def api_owner_reject_purchase():
    d = request.json
    owner_tg_id = int(d["owner_tg_id"])
    if not is_owner(owner_tg_id):
        return jsonify({"error": "unauthorized"}), 403
    result = reject_purchase(int(d["purchase_id"]))
    if not result:
        return jsonify({"error": "not found"}), 404
    return jsonify({"ok": True})

@app.route('/api/support/send', methods=['POST'])
def api_support_send():
    d = request.json
    mid = add_message(int(d["user_tg_id"]), d["message"])
    return jsonify({"message_id": mid})

@app.route('/api/support/list', methods=['GET'])
def api_support_list():
    msgs = get_open_messages()
    return jsonify([{
        "id": m["id"], "user_tg_id": m["user_tg_id"], "message": m["message"],
        "status": m["status"], "created_at": m["created_at"]
    } for m in msgs])

@app.route('/api/support/reply', methods=['POST'])
def api_support_reply():
    d = request.json
    reply_message(int(d["message_id"]), d["reply"])
    return jsonify({"ok": True})

if __name__ == '__main__':
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
