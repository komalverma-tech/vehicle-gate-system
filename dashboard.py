from flask import Flask, render_template, jsonify, request
import pandas as pd
from datetime import datetime

app = Flask(__name__)

# Load your exact CSV datasheet
CSV_FILE = 'intelligate_data.csv'

# Dynamic memory to hold current live hardware telemetry
hardware_telemetry = {
    "distance": "—",
    "gate_position": "Closed",
    "green_led": "Off",
    "red_led_buzzer": "Off",
    "camera_status": "Live stream active"
}

# Dynamic storage for the current processed vehicle result
current_vehicle_display = {
    "plate": "Waiting...",
    "owner": "—",
    "status": "No Vehicle",
    "badge_class": "denied"
}

# Simulated log file structure mimicking your screenshot
access_logs = [
    {"time": "18:30:12", "plate": "UP65AB1234", "owner": "Rahul Sharma", "status": "Allowed", "gate": "Opened"},
    {"time": "18:15:45", "plate": "DL01CD5678", "owner": "Aman Verma", "status": "Denied", "gate": "Closed"}
]

def verify_vehicle(plate_number):
    """Processes your datasheet columns to determine if gate access should be granted"""
    try:
        df = pd.read_csv(CSV_FILE)
    except Exception as e:
        return {"status": "Error", "owner": "DB Read Failed"}
    
    # Clean up column spaces if any exist
    df.columns = df.columns.str.strip()
    
    # Filter row based on recognized plate text
    match = df[df['Plate Number'].str.strip() == plate_number.strip()]
    
    if match.empty:
        return {"status": "Denied", "owner": "Unregistered Vehicle"}
    
    row = match.iloc[0]
    owner_name = row['Owner Name']
    
    # 1. Critical Security Checks
    if str(row['Blacklisted Vehicle']).strip().lower() == 'yes':
        return {"status": "Denied (Blacklisted)", "owner": owner_name}
    
    if str(row['Stolen Vehicle Status']).strip().lower() == 'yes':
        return {"status": "Denied (STOLEN VEHICLE)", "owner": owner_name}
    
    # 2. Document Validity Checks
    today = datetime.now()
    date_formats = ['%d-%b-%y', '%d-%b-%Y'] # Matches "1-Aug-28" or "10-May-28"
    
    date_columns = ['Driving License Expiry', 'Registration Certificate (RC) Expiry', 'Insurance Expiry']
    for col in date_columns:
        if pd.notna(row[col]):
            date_str = str(row[col]).strip()
            parsed_date = None
            for fmt in date_formats:
                try:
                    parsed_date = datetime.strptime(date_str, fmt)
                    break
                except ValueError:
                    continue
            
            if parsed_date and parsed_date < today:
                return {"status": f"Denied (Expired {col.split(' ')[0]})", "owner": owner_name}
                
    return {"status": "Allowed", "owner": owner_name}


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/telemetry', methods=['GET'])
def get_telemetry():
    """Dashboard continually updates system status from this endpoint"""
    return jsonify({
        "hardware": hardware_telemetry,
        "current_vehicle": current_vehicle_display,
        "logs": access_logs
    })

@app.route('/api/update_sensor', methods=['POST'])
def update_sensor():
    """Your ESP32-CAM/Hardware updates distance readings here"""
    data = request.json
    if 'distance' in data:
        hardware_telemetry['distance'] = f"{data['distance']} cm"
    return jsonify({"status": "success"})

# PASTE THIS NEW BLOCK IN ITS PLACE:
@app.route('/api/process_plate', methods=['POST'])
def process_plate():
    global current_vehicle_display
    
    # 1. Check if the ESP32-CAM actually sent an image file
    if 'image' not in request.files:
        return jsonify({"status": "Error", "message": "No image uploaded"}), 400
        
    file = request.files['image']
    
    # Create the folder if it doesn't exist
    import os
    if not os.path.exists('captured_plates'):
        os.makedirs('captured_plates')
        
    image_path = os.path.join('captured_plates', 'latest_capture.jpg')
    file.save(image_path)
    print(f"Image successfully saved to {image_path}")

    # 2. Simulated OCR extraction 
    # (Change this string to test different plates from your spreadsheet!)
    detected_plate = "UP65AB1234"  
    
    # 3. Verify against your CSV spreadsheet columns
    result = verify_vehicle(detected_plate)
    current_time = datetime.now().strftime("%H:%M:%S")
    
    # 4. Update live dashboard display memory
    current_vehicle_display = {
        "plate": detected_plate,
        "owner": result['owner'],
        "status": result['status'],
        "badge_class": "allowed" if result['status'] == "Allowed" else "denied"
    }
    
    # Control virtual hardware pins based on spreadsheet outcome
    if result['status'] == "Allowed":
        hardware_telemetry['gate_position'] = "Opened"
        hardware_telemetry['green_led'] = "On"
        hardware_telemetry['red_led_buzzer'] = "Off"
        gate_action = "Opened"
    else:
        hardware_telemetry['gate_position'] = "Closed"
        hardware_telemetry['green_led'] = "Off"
        hardware_telemetry['red_led_buzzer'] = "On"
        gate_action = "Closed"
        
    # Append transaction directly to dashboard historical table log array
    access_logs.insert(0, {
        "time": current_time,
        "plate": detected_plate,
        "owner": result['owner'],
        "status": "Allowed" if result['status'] == "Allowed" else "Denied",
        "gate": gate_action
    })
    
    # Send instructions back to ESP32-CAM hardware
    return jsonify({
        "access": "Granted" if result['status'] == "Allowed" else "Denied",
        "owner": result['owner']
    })
    current_time = datetime.now().strftime("%H:%M:%S")
    
    # Update current system status memory
    current_vehicle_display = {
        "plate": plate,
        "owner": result['owner'],
        "status": result['status'],
        "badge_class": "allowed" if result['status'] == "Allowed" else "denied"
    }
    
    # Actuate virtual hardware flags based on logical outcome
    if result['status'] == "Allowed":
        hardware_telemetry['gate_position'] = "Opened"
        hardware_telemetry['green_led'] = "On"
        hardware_telemetry['red_led_buzzer'] = "Off"
        gate_action = "Opened"
    else:
        hardware_telemetry['gate_position'] = "Closed"
        hardware_telemetry['green_led'] = "Off"
        hardware_telemetry['red_led_buzzer'] = "On"
        gate_action = "Closed"
        
    # Append transaction to historical access logs array
    access_logs.insert(0, {
        "time": current_time,
        "plate": plate,
        "owner": result['owner'],
        "status": "Allowed" if result['status'] == "Allowed" else "Denied",
        "gate": gate_action
    })
    
    return jsonify(current_vehicle_display)

if __name__ == '__main__':
    # Listens publicly on port 5000 so external microcontrollers can connect
    app.run(host='0.0.0.0', port=5000, debug=True)