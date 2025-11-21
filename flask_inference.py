from flask import Flask, render_template, request, session, jsonify, redirect, url_for, Response
import re
import json
import os
import secrets
import threading
import time
from flask_cors import CORS
import cv2
import numpy as np
from ultralytics import YOLO
import cvzone
from sort import *
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from car_parking_coordinate_data import car_park_coordinate

app = Flask(__name__)

CORS(app)
# Generate a secure secret key
app.secret_key = secrets.token_hex(32)

# Admin secret key for admin access
ADMIN_SECRET_KEY = "GALAXY2024ADMIN"

# Configuration
UPLOAD_FOLDER = 'Media'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Create necessary folders
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# JSON file to store user data
USER_DATA_FILE = "users.json"

# Global variables for video streaming and parking data
video_feed_active = False
current_video_path = None
parking_data = {
    'total_spaces': 0,
    'occupied': 0,
    'available': 0,
    'last_updated': None
}
video_lock = threading.Lock()
output_frame = None
video_thread = None

# Helper function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Function to load user data from the JSON file
def load_users():
    try:
        with open(USER_DATA_FILE, "r") as file:
            return json.load(file)
    except FileNotFoundError:
        return {}

# Function to save user data to the JSON file
def save_users(users):
    with open(USER_DATA_FILE, "w") as file:
        json.dump(users, file, indent=4)

# ==================== ROUTES ====================

@app.route("/")
def index():
    """Landing page - Galaxy Geeks intro"""
    return render_template("landing.html")

@app.route("/auth")
def auth():
    """Authentication page with login/register/admin options"""
    return render_template("auth.html")

@app.route("/admin-dashboard")
def admin_dashboard():
    """Admin dashboard with video feed control"""
    if not session.get("admin_logged_in"):
        return redirect(url_for('auth'))
    return render_template("admin_dashboard.html")

@app.route("/user-dashboard")
def user_dashboard():
    """User dashboard showing parking statistics only"""
    if not session.get("Loggedin"):
        return redirect(url_for('auth'))
    return render_template("user_dashboard.html", name=session.get("name", "User"))

@app.route("/logout")
def logout():
    global video_feed_active, parking_data, output_frame, current_video_path
    
    # Stop video feed if active
    video_feed_active = False
    
    # Reset parking data
    with video_lock:
        parking_data['total_spaces'] = 0
        parking_data['occupied'] = 0
        parking_data['available'] = 0
        parking_data['last_updated'] = None
        output_frame = None
    
    # Delete uploaded video file if exists
    if current_video_path and os.path.exists(current_video_path):
        try:
            time.sleep(0.5)
            os.remove(current_video_path)
            print(f"Deleted video file on logout: {current_video_path}")
            current_video_path = None
        except Exception as e:
            print(f"Error deleting video file on logout: {str(e)}")
    
    session.clear()
    return redirect(url_for('index'))

# ==================== AUTHENTICATION ====================

@app.route("/admin-login", methods=["POST"])
def admin_login():
    """Admin login with secret key"""
    secret_key = request.form.get("secret_key", "")
    
    if secret_key == ADMIN_SECRET_KEY:
        session["admin_logged_in"] = True
        session["role"] = "admin"
        return jsonify({"success": True, "redirect": url_for('admin_dashboard')})
    else:
        return jsonify({"success": False, "message": "Invalid admin secret key"})

@app.route("/user-login", methods=["POST"])
def user_login():
    """User login"""
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"})

    # Load user data
    users = load_users()

    # Validate user credentials
    user = users.get(email)
    if user:
        # Check if password is hashed or plain text (for backward compatibility)
        if user["password"].startswith("pbkdf2:sha256:") or user["password"].startswith("scrypt:"):
            password_valid = check_password_hash(user["password"], password)
        else:
            # Legacy plain text password - hash it on successful login
            password_valid = user["password"] == password
            if password_valid:
                users[email]["password"] = generate_password_hash(password)
                save_users(users)
        
        if password_valid:
            session["Loggedin"] = True
            session["id"] = email
            session["email"] = email
            session["name"] = user["name"]
            session["role"] = "user"
            return jsonify({"success": True, "redirect": url_for('user_dashboard')})
    
    return jsonify({"success": False, "message": "Incorrect email or password"})

@app.route("/user-register", methods=["POST"])
def user_register():
    """User registration"""
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    # Validation
    if not name or not email or not password:
        return jsonify({"success": False, "message": "All fields are required"})

    # Load user data
    users = load_users()

    # Check if the user already exists
    if email in users:
        return jsonify({"success": False, "message": "Email already registered. Please login."})
    elif not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        return jsonify({"success": False, "message": "Invalid email address"})
    elif len(password) < 6:
        return jsonify({"success": False, "message": "Password must be at least 6 characters"})
    else:
        # Add new user with hashed password
        users[email] = {
            "name": name, 
            "password": generate_password_hash(password)
        }
        save_users(users)
        return jsonify({"success": True, "message": "Account created successfully! Please login."})

# ==================== VIDEO PROCESSING ====================

def process_video_feed(video_path, polygon_option):
    """Process video feed and update parking data"""
    global video_feed_active, output_frame, parking_data
    
    try:
        # Get parking polygons
        parking_polygons = car_park_coordinate(polygon_option)
        
        # Open video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print("Error: Could not open video")
            return
        
        # Generate first frame quickly for immediate display
        ret, first_frame = cap.read()
        if ret:
            # Draw parking spaces on first frame
            for idx, polygon in enumerate(parking_polygons):
                cv2.polylines(first_frame, [polygon], isClosed=True, color=(0, 255, 0), thickness=2)
            
            # Add initial text
            cvzone.putTextRect(first_frame, 'Initializing...', [20, 40], thickness=2, scale=1.5, border=2)
            
            # Encode and set as output frame immediately
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
            ret, buffer = cv2.imencode('.jpg', first_frame, encode_param)
            if ret:
                with video_lock:
                    output_frame = buffer.tobytes()
            
            # Reset video to beginning
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        
        # Initialize SORT tracker
        tracker = Sort(max_age=30)
        
        # Load class names
        with open('classes.txt', 'r') as f:
            classnames = f.read().splitlines()
        
        # Load YOLO model
        model = YOLO('yolov11n_visdrone_model.pt')
        
        def is_parking_space_occupied(box_mid, parking_polygons):
            """Check if a detected vehicle overlaps with any parking space polygon."""
            for idx, polygon in enumerate(parking_polygons):
                if cv2.pointPolygonTest(polygon, box_mid, False) >= 0:
                    return idx
            return None
        
        occupied_spaces = set()
        
        # Process video in loop
        while video_feed_active:
            ret, frame = cap.read()
            if not ret:
                # Loop video
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            
            detections = np.empty((0, 5))
            results = model(frame, stream=True, verbose=False)
            
            # Extract bounding boxes for cars
            for info in results:
                boxes = info.boxes
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0]
                    conf = box.conf[0]
                    classindex = int(box.cls[0].item())
                    
                    if classindex < len(classnames):
                        object_detected = classnames[classindex]
                        
                        if object_detected == 'car' and conf > 0.3:
                            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                            new_detections = np.array([x1, y1, x2, y2, conf])
                            detections = np.vstack((detections, new_detections))
            
            # Update tracker
            track_result = tracker.update(detections)
            
            # Reset occupied spaces for this frame
            occupied_spaces.clear()
            
            # Process each tracked object
            for result in track_result:
                x1, y1, x2, y2, obj_id = map(int, result)
                
                # Calculate mid-point of the bounding box
                box_mid = ((x1 + x2) // 2, (y1 + y2) // 2)
                
                # Check if vehicle overlaps with parking space
                occupied_space_idx = is_parking_space_occupied(box_mid, parking_polygons)
                if occupied_space_idx is not None:
                    occupied_spaces.add(occupied_space_idx)
                
                # Draw bounding box and ID
                cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
                cvzone.putTextRect(frame, f'ID: {obj_id}', [x1 + 5, y1 - 10], 
                                 thickness=1, scale=1.2)
            
            # Draw parking spaces
            for idx, polygon in enumerate(parking_polygons):
                color = (0, 255, 0) if idx not in occupied_spaces else (0, 0, 255)
                cv2.polylines(frame, [polygon], isClosed=True, color=color, thickness=2)
            
            # Update parking data
            total_spaces = len(parking_polygons)
            occupied_count = len(occupied_spaces)
            available_count = total_spaces - occupied_count
            
            with video_lock:
                parking_data['total_spaces'] = total_spaces
                parking_data['occupied'] = occupied_count
                parking_data['available'] = available_count
                parking_data['last_updated'] = time.time()
            
            # Display statistics
            cvzone.putTextRect(frame, f'Total Spaces = {total_spaces}', 
                             [20, 40], thickness=2, scale=1.5, border=2)
            cvzone.putTextRect(frame, f'Occupied = {occupied_count}', 
                             [20, 80], thickness=2, scale=1.5, border=2)
            cvzone.putTextRect(frame, f'Available = {available_count}', 
                             [20, 120], thickness=2, scale=1.5, border=2)
            
            # Encode frame for streaming with optimized quality
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]  # Faster encoding
            ret, buffer = cv2.imencode('.jpg', frame, encode_param)
            if ret:
                with video_lock:
                    output_frame = buffer.tobytes()
            
            time.sleep(0.02)  # ~50 FPS for smoother streaming
        
        cap.release()
        print("Video processing stopped")
        
    except Exception as e:
        print(f"Error in video processing: {str(e)}")
        video_feed_active = False

@app.route("/start-video-feed", methods=["POST"])
def start_video_feed():
    """Start video feed processing (Admin only)"""
    global video_feed_active, video_thread, current_video_path
    
    if not session.get("admin_logged_in"):
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    
    if video_feed_active:
        return jsonify({"success": False, "message": "Video feed already active"})
    
    # Get video file and polygon option
    if 'video_file' not in request.files:
        return jsonify({"success": False, "message": "No video file provided"}), 400
    
    video_file = request.files['video_file']
    polygon_option = request.form.get('polygon_option')
    
    if video_file.filename == '':
        return jsonify({"success": False, "message": "No file selected"}), 400
    
    if not allowed_file(video_file.filename):
        return jsonify({"success": False, "message": "Invalid file type"}), 400
    
    if not polygon_option:
        return jsonify({"success": False, "message": "Polygon option required"}), 400
    
    try:
        # Save video file
        filename = secure_filename(video_file.filename)
        timestamp = secrets.token_hex(8)
        unique_filename = f"{timestamp}_{filename}"
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        video_file.save(video_path)
        
        current_video_path = video_path
        video_feed_active = True
        
        # Start video processing in background thread
        video_thread = threading.Thread(target=process_video_feed, args=(video_path, polygon_option))
        video_thread.daemon = True
        video_thread.start()
        
        return jsonify({"success": True, "message": "Video feed started"})
        
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

@app.route("/stop-video-feed", methods=["POST"])
def stop_video_feed():
    """Stop video feed processing (Admin only)"""
    global video_feed_active, parking_data, output_frame, current_video_path
    
    if not session.get("admin_logged_in"):
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    
    video_feed_active = False
    
    # Reset parking data to zero
    with video_lock:
        parking_data['total_spaces'] = 0
        parking_data['occupied'] = 0
        parking_data['available'] = 0
        parking_data['last_updated'] = None
        output_frame = None
    
    # Delete the uploaded video file to save space
    if current_video_path and os.path.exists(current_video_path):
        try:
            time.sleep(0.5)  # Wait for video processing to fully stop
            os.remove(current_video_path)
            print(f"Deleted video file: {current_video_path}")
            current_video_path = None
        except Exception as e:
            print(f"Error deleting video file: {str(e)}")
    
    return jsonify({"success": True, "message": "Video feed stopped"})

@app.route("/video-stream")
def video_stream():
    """Stream video frames (Admin only)"""
    if not session.get("admin_logged_in"):
        return "Unauthorized", 401
    
    def generate():
        global output_frame, video_lock
        while True:
            with video_lock:
                if output_frame is None:
                    continue
                frame = output_frame
            
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            time.sleep(0.03)
    
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/parking-data")
def get_parking_data():
    """Get current parking data (User and Admin)"""
    if not (session.get("Loggedin") or session.get("admin_logged_in")):
        return jsonify({"error": "Unauthorized"}), 401
    
    with video_lock:
        data = parking_data.copy()
    
    return jsonify(data)

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
