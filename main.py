import threading
from tracker import start_tracking
import ui

if __name__ == "__main__":
    t = threading.Thread(target=start_tracking, daemon=True)
    t.start()

    ui.main()
