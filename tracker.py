import time
import win32gui
import win32api
from database import log_usage

def get_active_window():
    hwnd = win32gui.GetForegroundWindow()
    return win32gui.GetWindowText(hwnd)

def get_idle_time():
    return (win32api.GetTickCount() - win32api.GetLastInputInfo()) / 1000.0

def start_tracking():
    last_app = None
    start_time = time.time()
    IDLE_THRESHOLD = 300  # 5 minutes

    while True:
        try:
            idle_time = get_idle_time()
            if idle_time > IDLE_THRESHOLD:
                current_app = "Idle"
            else:
                current_app = get_active_window()
        except Exception:
            current_app = "Unknown"

        if current_app != last_app and last_app:
            duration = int(time.time() - start_time)
            if duration > 0:
                log_usage(last_app, duration)
            start_time = time.time()

        last_app = current_app
        time.sleep(1)

