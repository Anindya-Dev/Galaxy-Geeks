# 🚀 Setup Guide - Galaxy Geeks Smart Parking

Complete setup instructions for getting the project running.

---

## Prerequisites

- **Python**: 3.8 or higher
- **pip**: Latest version
- **Git**: For cloning the repository
- **Disk Space**: At least 500MB free

---

## Installation Steps

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/galaxy-geeks-parking.git
cd galaxy-geeks-parking
```

### 2. Create Virtual Environment (Recommended)

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- Flask (Web framework)
- OpenCV (Video processing)
- Ultralytics (YOLOv11)
- cvzone (Visualization)
- filterpy (Kalman filter for SORT)
- And other dependencies

### 4. Verify Installation

```bash
python -c "import flask, cv2, ultralytics; print('All dependencies installed!')"
```

---

## Configuration

### 1. Admin Secret Key

**Important**: Change the admin secret key in production!

Edit `flask_inference.py`:
```python
ADMIN_SECRET_KEY = "GALAXY2024ADMIN"  # Change this!
```

### 2. Create Initial User (Optional)

The system comes with a demo user. To add more users:

1. Run the application
2. Go to http://127.0.0.1:5000
3. Click "Login" → "Register"
4. Create your account

Or manually edit `users.json`:
```json
{
    "your@email.com": {
        "name": "Your Name",
        "password": "hashed_password_here"
    }
}
```

### 3. Add Your Videos

Place your parking lot videos in the `Media/` folder:
- Supported formats: MP4, AVI, MOV, MKV
- Max size: 100MB
- Recommended: 720p or 1080p resolution

---

## Running the Application

### Development Mode

```bash
python flask_inference.py
```

The server will start on:
- Local: http://127.0.0.1:5000
- Network: http://YOUR_IP:5000

### Production Mode (Recommended)

Install Gunicorn:
```bash
pip install gunicorn
```

Run with Gunicorn:
```bash
gunicorn -w 4 -b 0.0.0.0:5000 flask_inference:app
```

---

## First Time Setup

### 1. Access the Application

Open browser: http://127.0.0.1:5000

### 2. Test Admin Access

1. Click "Login"
2. Click "Admin" tab
3. Enter secret key: `GALAXY2024ADMIN`
4. Upload a video from Media folder
5. Select parking lot (Carpark 1 or 2)
6. Click "Start Feed"

### 3. Test User Access

1. Open new tab: http://127.0.0.1:5000
2. Click "Login"
3. Use demo credentials:
   - Email: `anindyaholycross@gmail.com`
   - Password: `Anindya2246L`
4. View real-time statistics

---

## Troubleshooting

### Import Errors

```bash
pip install --upgrade -r requirements.txt
```

### Port Already in Use

Change port in `flask_inference.py`:
```python
app.run(debug=True, host="0.0.0.0", port=5001)  # Changed to 5001
```

### Video Won't Load

- Check video format (MP4/AVI/MOV/MKV)
- Verify file size < 100MB
- Ensure video is not corrupted

### Model Not Found

Download the YOLOv11 model:
```bash
# The model should be included, but if missing:
# Download from Ultralytics or use your own trained model
```

---

## Adding Custom Parking Lots

### 1. Record Video

- Record your parking lot
- Ensure clear view of parking spaces
- Save as MP4 format

### 2. Define Coordinates

Edit `car_parking_coordinate_data.py`:

```python
"your_parking_lot": [
    np.array([[x1, y1], [x2, y2], [x3, y3], [x4, y4]]),  # Space 1
    np.array([[x1, y1], [x2, y2], [x3, y3], [x4, y4]]),  # Space 2
    # Add more spaces...
]
```

### 3. Update Admin Dashboard

Edit `templates/admin_dashboard.html`:

```html
<select id="polygonSelect">
    <option value="carpark_1">Carpark 1</option>
    <option value="carpark_2">Carpark 2</option>
    <option value="your_parking_lot">Your Parking Lot</option>
</select>
```

---

## Environment Variables (Optional)

Create `.env` file:

```env
FLASK_ENV=production
SECRET_KEY=your-secret-key-here
ADMIN_SECRET_KEY=your-admin-key-here
MAX_FILE_SIZE=104857600
```

Update `flask_inference.py` to use environment variables:

```python
import os
from dotenv import load_dotenv

load_dotenv()

app.secret_key = os.getenv('SECRET_KEY', secrets.token_hex(32))
ADMIN_SECRET_KEY = os.getenv('ADMIN_SECRET_KEY', 'GALAXY2024ADMIN')
```

---

## Docker Setup (Optional)

Create `Dockerfile`:

```dockerfile
FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["python", "flask_inference.py"]
```

Build and run:

```bash
docker build -t galaxy-geeks-parking .
docker run -p 5000:5000 galaxy-geeks-parking
```

---

## Next Steps

1. ✅ Change admin secret key
2. ✅ Add your own videos
3. ✅ Create user accounts
4. ✅ Test all features
5. ✅ Deploy to production

---

## Support

For issues or questions:
- Create an issue on GitHub
- Check existing documentation
- Contact: support@galaxygeeks.com

---

**Happy Parking! 🚗**
