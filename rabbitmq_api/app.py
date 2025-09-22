from flask import Flask, request, jsonify, make_response
import subprocess
import os
from flask_cors import CORS
from functools import wraps
import time
import json
import jwt
import datetime

with open("config.json","r") as f:
    config=json.load(f)

USERS=config["users"]
SECRET_KEY=config["secret_key"]

app = Flask(__name__)
# In app.py
CORS(app, resources={
    r"/*": {
        "origins": "*",
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization", "Cache-Control", "Pragma"]
    }
})

def tokn_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        print("Inside token required")

        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
                print("Token is ", token)
        if not token:
            return jsonify({"error": "Token is missing!"}), 401
        try:
            data = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            current_user = data["username"]
            print("Data is ", data)
            print("Current user is ", current_user)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token Expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid Token"}), 401
        # FIX: Call and return the wrapped function!
        return f(*args, **kwargs)
    return decorated
@app.route("/login",methods=["POST"])
def login():
    data=request.get_json()
    username=data.get("username")
    password=data.get("password")

    valid_user=next(
        (user for user in USERS if user["username"]==username and user["password"]==password),
        None
    )
    if valid_user:
        token=jwt.encode(
            {
                "username":username,
                "exp":datetime.datetime.utcnow() + datetime.timedelta(hours=1)
            },
            SECRET_KEY,
            algorithm="HS256"

        )
        return jsonify({"token": token})
    return jsonify({"error":"Invalid username or password"}),401

def add_cache_headers(view_function):
    @wraps(view_function)
    def decorated_function(*args, **kwargs):
        response = make_response(view_function(*args, **kwargs))
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
    return decorated_function

def run_rabbitmqctl(command, vhost, queue_name=None):
    base_cmd = ['sudo','rabbitmqctl']
    if command == 'list_queues':
        base_cmd += ['list_queues', '-p', vhost, 'name', 'messages']
    elif command == 'purge_queue' and queue_name:
        base_cmd += ['purge_queue', '-p', vhost, queue_name]
    else:
        raise ValueError("Invalid command or missing queue_name")
    result = subprocess.run(
        base_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    return result

def get_vhosts():
    base_cmd = ['sudo', 'rabbitmqctl', 'list_vhosts']
    result = subprocess.run(
        base_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        return None, result.stderr.strip()
    lines = result.stdout.strip().split('\n')
    vhosts = []
    print(lines)
    for line in lines:
        if line.strip() == '' or line.startswith('Listing') or line.strip() == 'name':
            continue
        vhosts.append(line.strip())
    print(vhosts)
    return vhosts, None

@app.route('/queues', methods=['GET'])
@tokn_required
def list_queues():
    vhost = request.args.get('vhost')
    print("Request vhosts",vhost)
    if not vhost:
        return jsonify({'error': 'Vhost required'}), 400
    values = os.getenv("MY_VHOSTS", "").split(",")
    print(values)

    if vhost not in values:
        return jsonify({'error': 'Vhost not in valid vhosts'}), 400
    result = run_rabbitmqctl('list_queues', vhost)
    if result.returncode != 0:
        return jsonify({'error': result.stderr.strip()}), 500
    lines = result.stdout.strip().split('\n')
    queues = []
    print("Raw output:", lines)  # Debug line
    for line in lines:
        # Skip empty lines, headers, and timeout messages
        if (line.strip() == "" or 
            line.startswith("Listing") or 
            line.startswith("name") or 
            "Timeout" in line):
            print("Skipping line:", line)  # Debug line
            continue
        parts = line.split()
        print("Processing parts:", parts)  # Debug line
        if len(parts) >= 2:
            try:
                queues.append({'name': parts[0], 'messages': int(parts[1])})
                print("Added queue:", parts[0], "with", parts[1], "messages")  # Debug line
            except ValueError as e:
                print("Error processing line:", line, "Error:", str(e))  # Debug line
                continue
    return jsonify({'queues': queues})

@app.route('/queues/purge', methods=['POST'])
@tokn_required
def purge_queue():
    data = request.get_json()
    vhost = data.get('vhost')
    print("Vhost is ", vhost)
    if not vhost:
        return jsonify({'error': 'Vhost required'}), 400
    values = os.getenv("MY_VHOSTS", "").split(",")
    print(values)
    if vhost not in values:
        return jsonify({'error': 'Vhost not in valid vhosts'}), 400
    queue_name = data.get('queue')
    if not queue_name:
        return jsonify({'error': 'Queue name required'}), 400
    result = run_rabbitmqctl('purge_queue', vhost, queue_name)
    if result.returncode != 0:
        return jsonify({'error': result.stderr.strip()}), 500
    return jsonify({'message': result.stdout.strip()})

@app.route('/vhosts', methods=['GET'])
@tokn_required
def list_vhosts():
    print("Entered Vhosts")
    vhosts, error = get_vhosts()
    if error:
        return jsonify({'error': error}), 500
    return jsonify({'vhosts': vhosts})

if __name__ == '__main__':
    app.run(debug=True)