import cv2
import numpy as np
from datetime import datetime
import json
import webbrowser
import urllib.parse
import threading
import os

class ExhibitionParkingDetector:
    """
    EXHIBITION VERSION with:
    - Camera selection menu
    - Violation photo capture
    - Touch/Mouse controls for tablet
    - All previous features intact
    """
    def __init__(self):
        self.cap = None
        self.parking_zones = []
        self.violation_log = []
        self.violation_sound_played = False
        self.violation_photos = []
        
        # Create photos directory
        if not os.path.exists('violation_photos'):
            os.makedirs('violation_photos')
        
        # ADJUSTABLE SETTINGS
        self.MIN_OBJECT_SIZE = 3000
        self.MAX_OBJECT_SIZE = 25000
        self.COLOR_SATURATION = 100
        
        self.vehicle_database = {
            "CAR-1": {"owner": "Ali Khan", "phone": "+923480240035"},
            "CAR-2": {"owner": "Sara Ahmed", "phone": "+923480240035"},
            "CAR-3": {"owner": "Hamza Shah", "phone": "+923480240035"}
        }
    
    def select_camera(self):
        """
        NEW: Let user select which camera to use
        """
        print("\n" + "="*60)
        print("📷 CAMERA SELECTION")
        print("="*60)
        print("\nSearching for available cameras...")
        
        available_cameras = []
        
        # Test cameras 0 to 5
        for i in range(6):
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    available_cameras.append(i)
                    print(f"  ✓ Camera {i} - Available")
                cap.release()
            else:
                print(f"  ✗ Camera {i} - Not available")
        
        if not available_cameras:
            print("\n❌ No cameras found!")
            return None
        
        print("\n" + "="*60)
        print(f"Found {len(available_cameras)} camera(s)")
        print("="*60)
        
        if len(available_cameras) == 1:
            selected = available_cameras[0]
            print(f"\n✓ Auto-selecting Camera {selected}")
            return selected
        
        # Multiple cameras - let user choose
        print("\nAvailable cameras:")
        for idx in available_cameras:
            if idx == 0:
                print(f"  {idx} - Built-in/Default camera")
            elif idx == 1:
                print(f"  {idx} - External camera (USB/Webcam)")
            else:
                print(f"  {idx} - Camera {idx}")
        
        while True:
            try:
                choice = input(f"\nSelect camera (0-{max(available_cameras)}): ")
                choice = int(choice)
                if choice in available_cameras:
                    print(f"✓ Selected Camera {choice}")
                    return choice
                else:
                    print("❌ Invalid choice. Try again.")
            except ValueError:
                print("❌ Please enter a number.")
            except KeyboardInterrupt:
                return None
    
    def initialize_camera(self, camera_index):
        """Initialize selected webcam"""
        self.cap = cv2.VideoCapture(camera_index)
        if not self.cap.isOpened():
            print("❌ Error: Could not open webcam")
            return False
        
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        print(f"✓ Camera {camera_index} initialized")
        print(f"✓ Detection settings:")
        print(f"   Min size: {self.MIN_OBJECT_SIZE}")
        print(f"   Max size: {self.MAX_OBJECT_SIZE}")
        print(f"   Color threshold: {self.COLOR_SATURATION}")
        return True
    
    def play_violation_sound(self):
        """Play sound alert in background thread"""
        def beep_in_background():
            try:
                import winsound
                frequency = 1000
                duration = 300
                winsound.Beep(frequency, duration)
            except:
                print('\a')
        
        sound_thread = threading.Thread(target=beep_in_background)
        sound_thread.daemon = True
        sound_thread.start()
    
    def capture_violation_photo(self, frame, violation_info):
        """
        NEW: Capture and save photo of violation
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"violation_photos/violation_{timestamp}.jpg"
        
        # Save the frame
        cv2.imwrite(filename, frame)
        
        print(f"📸 Violation photo saved: {filename}")
        
        self.violation_photos.append({
            "filename": filename,
            "timestamp": violation_info["timestamp"],
            "reason": violation_info["reason"]
        })
        
        return filename
    
    def draw_ui_overlay(self, frame, objects_count, violations_count, min_size):
        """Draw enhanced UI overlay"""
        height, width = frame.shape[:2]
        
        # Status panel at top
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, 120), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        
        # Title
        cv2.putText(frame, "E-CHALLAN PARKING SYSTEM", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        # Status indicators
        y_pos = 60
        
        # Objects detected
        cv2.circle(frame, (20, y_pos), 8, (0, 255, 255), -1)
        cv2.putText(frame, f"Objects: {objects_count}", 
                   (35, y_pos + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Violations
        violation_color = (0, 0, 255) if violations_count > 0 else (0, 255, 0)
        cv2.circle(frame, (170, y_pos), 8, violation_color, -1)
        cv2.putText(frame, f"Violations: {violations_count}", 
                   (185, y_pos + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Sensitivity
        cv2.circle(frame, (340, y_pos), 8, (255, 165, 0), -1)
        cv2.putText(frame, f"Sensitivity: {min_size}", 
                   (355, y_pos + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Controls hint
        y_pos = 95
        cv2.putText(frame, "Touch/Click: Define Zones | [C]hallan | [+/-]Sensitivity | [Q]uit", 
                   (10, y_pos), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)
        
        return frame
    
    def define_parking_zones_live(self):
        """
        Live camera zone definition with TOUCH/MOUSE support
        """
        print("\n" + "="*60)
        print("🅿️ DEFINE PARKING ZONES - TOUCH/MOUSE CONTROLS")
        print("="*60)
        print("Instructions:")
        print("  • TOUCH or CLICK and drag to draw zones")
        print("  • Press 'N' to save current zone")
        print("  • Press 'S' when done (minimum 2 zones)")
        print("  • Press 'R' to reset current zone")
        print("="*60)
        
        parking_zones = []
        current_zone = []
        drawing = False
        start_point = None
        
        def mouse_callback(event, x, y, flags, param):
            nonlocal drawing, start_point, current_zone
            
            if event == cv2.EVENT_LBUTTONDOWN:
                drawing = True
                start_point = (x, y)
                current_zone = []
                
            elif event == cv2.EVENT_MOUSEMOVE and drawing:
                current_zone = [start_point, (x, y)]
                
            elif event == cv2.EVENT_LBUTTONUP:
                drawing = False
                if start_point:
                    current_zone = [start_point, (x, y)]
        
        window_name = "Define Zones - Touch/Click & Drag"
        cv2.namedWindow(window_name)
        cv2.setMouseCallback(window_name, mouse_callback)
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("❌ Can't read from camera")
                break
            
            display = frame.copy()
            height, width = display.shape[:2]
            
            # Instruction overlay
            overlay = display.copy()
            cv2.rectangle(overlay, (0, 0), (width, 80), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.7, display, 0.3, 0, display)
            
            cv2.putText(display, "ZONE DEFINITION - TOUCH/CLICK & DRAG", 
                       (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            cv2.putText(display, f"Zones: {len(parking_zones)} | {'Drawing...' if drawing else 'Touch screen to draw'}", 
                       (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            # Draw saved zones
            for idx, zone in enumerate(parking_zones):
                cv2.rectangle(display, 
                            (zone[0][0]-2, zone[0][1]-2), 
                            (zone[1][0]+2, zone[1][1]+2), 
                            (0, 100, 0), 2)
                cv2.rectangle(display, zone[0], zone[1], (0, 255, 0), 3)
                
                label = f"ZONE {idx + 1}"
                label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
                cv2.rectangle(display, 
                            (zone[0][0], zone[0][1] - 35), 
                            (zone[0][0] + label_size[0] + 10, zone[0][1] - 5), 
                            (0, 255, 0), -1)
                cv2.putText(display, label, 
                           (zone[0][0] + 5, zone[0][1] - 12),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
            
            # Draw current zone
            if len(current_zone) == 2:
                cv2.rectangle(display, current_zone[0], current_zone[1], (0, 255, 255), 3)
                cv2.putText(display, "Press 'N' to Save", 
                           (current_zone[0][0], current_zone[0][1] - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            
            # Bottom instructions
            cv2.rectangle(display, (0, height - 60), (width, height), (0, 0, 0), -1)
            cv2.putText(display, "[N] Save  [R] Reset  [S] Finish (min 2 zones)", 
                       (10, height - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(display, f"Touch/Mouse: {'✓ Ready' if not drawing else '✏️ Drawing'}", 
                       (10, height - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            
            cv2.imshow(window_name, display)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('n') or key == ord('N'):
                if len(current_zone) == 2:
                    parking_zones.append(current_zone[:])
                    print(f"✓ Zone {len(parking_zones)} saved")
                    current_zone = []
                else:
                    print("⚠ Draw a zone first!")
                    
            elif key == ord('r') or key == ord('R'):
                current_zone = []
                print("↻ Current zone cleared")
                
            elif key == ord('s') or key == ord('S'):
                if len(current_zone) == 2:
                    parking_zones.append(current_zone[:])
                    print(f"✓ Zone {len(parking_zones)} saved")
                if len(parking_zones) >= 2:
                    break
                else:
                    print("⚠ Need at least 2 zones!")
        
        cv2.destroyWindow(window_name)
        self.parking_zones = parking_zones
        print(f"\n✓ {len(parking_zones)} zones defined")
        return parking_zones
    
    def detect_objects(self, frame):
        """Improved object detection"""
        objects = []
        
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        lower = np.array([0, self.COLOR_SATURATION, 60])
        upper = np.array([180, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)
        
        kernel = np.ones((9, 9), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.erode(mask, kernel, iterations=1)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            area = cv2.contourArea(contour)
            
            if self.MIN_OBJECT_SIZE < area < self.MAX_OBJECT_SIZE:
                x, y, w, h = cv2.boundingRect(contour)
                aspect_ratio = float(w) / h if h > 0 else 0
                
                hull = cv2.convexHull(contour)
                hull_area = cv2.contourArea(hull)
                solidity = float(area) / hull_area if hull_area > 0 else 0
                
                if 0.4 < aspect_ratio < 3.0 and solidity > 0.5:
                    objects.append((x, y, w, h))
        
        return objects
    
    def is_in_zone(self, obj_center, zone):
        """Check if object is in zone"""
        zx1, zy1 = min(zone[0][0], zone[1][0]), min(zone[0][1], zone[1][1])
        zx2, zy2 = max(zone[0][0], zone[1][0]), max(zone[0][1], zone[1][1])
        
        ox, oy = obj_center
        return zx1 <= ox <= zx2 and zy1 <= oy <= zy2
    
    def check_violations(self, objects):
        """Check for violations"""
        violations = []
        
        for obj in objects:
            ox, oy, ow, oh = obj
            obj_center = (ox + ow//2, oy + oh//2)
            
            in_any_zone = False
            for zone in self.parking_zones:
                if self.is_in_zone(obj_center, zone):
                    in_any_zone = True
                    break
            
            if not in_any_zone:
                violations.append({
                    "position": obj,
                    "center": obj_center,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "reason": "Vehicle parked outside designated area"
                })
        
        return violations
    
    def send_whatsapp_challan(self, vehicle_id, violation_info, photo_path=None):
        """Send WhatsApp challan"""
        if vehicle_id not in self.vehicle_database:
            vehicle_id = "CAR-3"
        
        owner_info = self.vehicle_database[vehicle_id]
        phone = owner_info["phone"]
        owner_name = owner_info["owner"]
        
        message = f"""🚨 E-CHALLAN NOTIFICATION 🚨

Dear {owner_name},

Your vehicle {vehicle_id} has a parking violation.

Violation Details:
- Type: {violation_info['reason']}
- Time: {violation_info['timestamp']}
- Location: School Parking Area
- Photo: {photo_path if photo_path else 'Captured'}

Fine Amount: Rs. 500

Please park in designated zones only.

- School Parking Management System"""
        
        whatsapp_phone = phone.replace("+", "").replace(" ", "")
        encoded_message = urllib.parse.quote(message)
        whatsapp_link = f"https://wa.me/{whatsapp_phone}?text={encoded_message}"
        
        print("\n" + "="*60)
        print("📱 WHATSAPP E-CHALLAN")
        print("="*60)
        print(f"To: {owner_name} ({phone})")
        print(f"Vehicle: {vehicle_id}")
        if photo_path:
            print(f"Photo: {photo_path}")
        print("\n✓ WhatsApp opening...")
        print("="*60 + "\n")
        
        def open_browser():
            try:
                webbrowser.open(whatsapp_link)
            except Exception as e:
                print(f"⚠ Error: {e}")
        
        browser_thread = threading.Thread(target=open_browser)
        browser_thread.daemon = True
        browser_thread.start()
        
        self.violation_log.append({
            "vehicle": vehicle_id,
            "owner": owner_name,
            "phone": phone,
            "violation": violation_info,
            "photo": photo_path,
            "notification_sent": True,
            "whatsapp_link": whatsapp_link
        })
    
    def run(self):
        """Main detection loop"""
        if not self.cap:
            print("❌ Camera not initialized")
            return
        
        # Define zones
        self.define_parking_zones_live()
        
        print("\n" + "="*60)
        print("🚗 DETECTION ACTIVE - EXHIBITION VERSION")
        print("="*60)
        print("Features:")
        print("  • 📸 Violation photo capture")
        print("  • 🔊 Sound alerts")
        print("  • 📱 WhatsApp auto-open")
        print("  • 👆 Touch/Mouse controls")
        print("\nControls:")
        print("  'C' - Send challan (with photo)")
        print("  '+/-' - Adjust sensitivity")
        print("  'Q' - Quit")
        print("="*60 + "\n")
        
        violation_counter = 0
        photo_taken = False
        current_violation_photo = None
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            
            display = frame.copy()
            
            # Detect
            objects = self.detect_objects(frame)
            violations = self.check_violations(objects)
            
            # Draw zones
            for idx, zone in enumerate(self.parking_zones):
                zx1, zy1 = min(zone[0][0], zone[1][0]), min(zone[0][1], zone[1][1])
                zx2, zy2 = max(zone[0][0], zone[1][0]), max(zone[0][1], zone[1][1])
                
                cv2.rectangle(display, (zx1-2, zy1-2), (zx2+2, zy2+2), (0, 150, 0), 2)
                cv2.rectangle(display, (zx1, zy1), (zx2, zy2), (0, 255, 0), 3)
                
                label = f"ZONE {idx + 1}"
                label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
                cv2.rectangle(display, (zx1, zy1 - 30), (zx1 + label_size[0] + 10, zy1), (0, 255, 0), -1)
                cv2.putText(display, label, (zx1 + 5, zy1 - 8),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
            
            # Sound + Photo for violations
            if violations:
                if not self.violation_sound_played:
                    self.play_violation_sound()
                    self.violation_sound_played = True
                    print("🔊 BEEP! Violation detected!")
                
                # Take photo once
                if not photo_taken:
                    current_violation_photo = self.capture_violation_photo(display, violations[0])
                    photo_taken = True
            else:
                self.violation_sound_played = False
                photo_taken = False
                current_violation_photo = None
            
            # Draw objects
            for obj in objects:
                ox, oy, ow, oh = obj
                obj_center = (ox + ow//2, oy + oh//2)
                
                is_violation = any(
                    abs(v["center"][0] - obj_center[0]) < 10 and 
                    abs(v["center"][1] - obj_center[1]) < 10 
                    for v in violations
                )
                
                if is_violation:
                    import time
                    thickness = 5 if int(time.time() * 3) % 2 else 4
                    cv2.rectangle(display, (ox, oy), (ox + ow, oy + oh), (0, 0, 255), thickness)
                    
                    cv2.rectangle(display, (ox, oy - 35), (ox + 150, oy), (0, 0, 255), -1)
                    cv2.putText(display, "VIOLATION!", (ox + 5, oy - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    
                    # Photo indicator
                    if photo_taken:
                        cv2.putText(display, "📸 PHOTO", (ox + 5, oy + oh + 20),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
                else:
                    cv2.rectangle(display, (ox, oy), (ox + ow, oy + oh), (255, 165, 0), 3)
                    cv2.putText(display, "OK", (ox + 5, oy - 10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 165, 0), 2)
            
            # UI overlay
            display = self.draw_ui_overlay(display, len(objects), len(violations), self.MIN_OBJECT_SIZE)
            
            # Violation banner
            if violations:
                height = display.shape[0]
                import time
                if int(time.time() * 2) % 2:
                    cv2.rectangle(display, (0, height - 50), (display.shape[1], height), (0, 0, 255), -1)
                    cv2.putText(display, f"⚠️ {len(violations)} VIOLATION - 📸 Photo Saved - Press 'C' to Send", 
                               (10, height - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
            cv2.imshow("E-Challan Exhibition System", display)
            
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q') or key == ord('Q'):
                break
            elif (key == ord('c') or key == ord('C')) and violations:
                violation_counter += 1
                vehicle_id = f"CAR-{violation_counter}"
                for v in violations:
                    self.send_whatsapp_challan(vehicle_id, v, current_violation_photo)
            elif key == ord('+') or key == ord('='):
                self.MIN_OBJECT_SIZE = max(500, self.MIN_OBJECT_SIZE - 500)
                print(f"↑ Sensitivity: {self.MIN_OBJECT_SIZE}")
            elif key == ord('-') or key == ord('_'):
                self.MIN_OBJECT_SIZE += 500
                print(f"↓ Sensitivity: {self.MIN_OBJECT_SIZE}")
        
        self.cleanup()
    
    def cleanup(self):
        """Cleanup"""
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        
        if self.violation_log:
            with open('violation_log.json', 'w') as f:
                json.dump(self.violation_log, f, indent=2)
            print("\n✓ Log saved")
        
        print(f"✓ Total violations: {len(self.violation_log)}")
        print(f"✓ Photos captured: {len(self.violation_photos)}\n")


def main():
    print("\n" + "="*60)
    print("   E-CHALLAN SYSTEM - EXHIBITION VERSION")
    print("="*60)
    print("\n✨ NEW FEATURES:")
    print("  • 📷 Camera selection menu")
    print("  • 📸 Violation photo capture")
    print("  • 👆 Touch/Mouse controls (tablet ready)")
    print("  • 🔊 Sound alerts")
    print("  • 📱 WhatsApp integration")
    print("\n📋 Phone: +923480240035")
    print("📁 Photos saved to: violation_photos/")
    print("="*60 + "\n")
    
    detector = ExhibitionParkingDetector()
    
    # Camera selection
    camera_index = detector.select_camera()
    if camera_index is None:
        print("❌ No camera selected")
        return
    
    if detector.initialize_camera(camera_index):
        detector.run()
    else:
        print("❌ Camera failed")


if __name__ == "__main__":
    main()
