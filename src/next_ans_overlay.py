import ctypes
import win32gui
import win32con
import win32api
import time
import webview
import threading
import sys
from ctypes import wintypes

# Flag to track if the processes should continue running
keep_running = True

html = """
<!DOCTYPE html>
<html>
<body>
    <button id="toggleBtn">Toggle Always on Top</button>
    <span id="status"></span>
    <script>
        document.getElementById('toggleBtn').onclick = async function() {
            let result = await window.pywebview.api.toggle_always_on_top();
            document.getElementById('status').innerText = result ? "ON" : "OFF";
        }
    </script>
</body>
</html>
"""
title = "Manager"
class Api:
    def __init__(self):
        self.always_on_top = True

    def toggle_always_on_top(self):
        hwnd = ProtectWindowsApi.find_window_by_title("Manager")
        if hwnd:
            self.always_on_top = not self.always_on_top
            win32gui.SetWindowPos(
                hwnd,
                win32con.HWND_TOPMOST if self.always_on_top else win32con.HWND_NOTOPMOST,
                0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
            )
            return self.always_on_top
        return None

class ProtectWindowsApi:
    """Helper class to protect windows using Windows API"""
    @staticmethod
    def protect_window_from_capture(hwnd):
        """Apply screen capture protection to a window handle"""
        user32 = ctypes.windll.user32
        WDA_EXCLUDEFROMCAPTURE = 0x11  # Only works on Win 10 2004+ and later
        
        success = user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)
        return success

    @staticmethod
    def make_window_transparent(hwnd, opacity=120):
        """Make a window transparent (opacity: 0-255)"""
        # Set window style to include layered attribute
        current_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, 
                              current_style | win32con.WS_EX_LAYERED)
        
        # Set transparency (128 is 50% transparency)
        win32gui.SetLayeredWindowAttributes(hwnd, 0, opacity, win32con.LWA_ALPHA)

    @staticmethod
    def find_window_by_title(title):
        """Find a window by its title"""
        return win32gui.FindWindow(None, title)
    
    @staticmethod
    def get_window_title(hwnd):
        """Get the title of a window"""
        return win32gui.GetWindowText(hwnd)
    
    @staticmethod
    def enum_windows(callback, param=None):
        """Enumerate all top-level windows"""
        return win32gui.EnumWindows(callback, param)

def process_webview_window():
    """Find, protect, and make transparent the webview window"""
    webview_processed = False
    webview_found = False
    
    # Wait for webview window to appear
    for _ in range(10):  # Try for 10 seconds
        # This function will be called for each top-level window
        def enum_window_callback(hwnd, results):
            nonlocal webview_processed, webview_found
            title = ProtectWindowsApi.get_window_title(hwnd)
            
            # Look for our webview window
            # ...inside enum_window_callback in process_webview_window...
            if "Protected Webview" in title:
                webview_found = True
                print(f"Found webview window: '{title}' (handle: {hwnd})")

                # Make window always on top
                win32gui.SetWindowPos(
                    hwnd,
                    win32con.HWND_TOPMOST,
                    0, 0, 0, 0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
                )
                print("✅ Webview window set to always on top.")

                # Apply protection
                if ProtectWindowsApi.protect_window_from_capture(hwnd):
                    print("✅ Webview window protected from screen capture.")
                else:
                    print("❌ Failed to protect webview window from screen capture.")

                # Make it transparent (50%)
                try:
                    ProtectWindowsApi.make_window_transparent(hwnd)
                    print("✅ Made webview 50% transparent.")
                    webview_processed = True
                except Exception as e:
                    print(f"❌ Failed to make webview transparent: {e}")

                # Don't need to continue enumeration
                return False
            # ...existing code...
        
        # Enumerate all windows
        ProtectWindowsApi.enum_windows(enum_window_callback)
        
        if webview_found:
            break
            
        print("Waiting for webview window to appear...")
        time.sleep(1)
    
    if not webview_found:
        print("❌ Could not find webview window after 10 seconds.")
    
    return webview_processed

def create_protected_window_in_thread():
    """Create a protected Win32 window in a separate thread"""
    global keep_running
    
    hInstance = win32api.GetModuleHandle(None)
    className = 'ProtectedWindowClass'

    # Unregister the class if it's already registered
    try:
        win32gui.UnregisterClass(className, hInstance)
    except Exception:
        pass  # Class may not be registered yet

    # Register the window class
    wndClass = win32gui.WNDCLASS()
    wndClass.lpfnWndProc = win32gui.DefWindowProc
    wndClass.hInstance = hInstance
    wndClass.lpszClassName = className
    win32gui.RegisterClass(wndClass)

    # Window styles
    exStyle = win32con.WS_EX_TOPMOST | win32con.WS_EX_LAYERED
    style = win32con.WS_OVERLAPPEDWINDOW

    # Create the window
    hwnd = win32gui.CreateWindowEx(
        exStyle,
        className,
        'Protected Window',
        style,
        100, 100, 300, 200,  # Smaller window size
        0, 0, hInstance, None
    )

    print("✅ Protection window created. Now setting transparency...")

    # Set semi-transparency
    win32gui.SetLayeredWindowAttributes(hwnd, 0, 100, win32con.LWA_ALPHA)

    # Show the window
    win32gui.ShowWindow(hwnd, win32con.SW_SHOWNORMAL)
    win32gui.UpdateWindow(hwnd)

    # Apply screen capture protection
    success = ProtectWindowsApi.protect_window_from_capture(hwnd)
    if success:
        print("✅ Protection window protected from screen capture.")
    else:
        print("❌ Failed to protect window from screen capture (unsupported OS version?).")

    # Message loop
    msg = wintypes.MSG()
    start_time = time.time()
    
    while keep_running and ctypes.windll.user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) != 0:
        ctypes.windll.user32.TranslateMessage(ctypes.byref(msg))
        ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))

        # Auto-close after 110 seconds
        if time.time() - start_time > 110:
            print("⏳ 110 seconds passed, closing window.")
            break

    # Clean up
    win32gui.DestroyWindow(hwnd)
    time.sleep(1)
    
    try:
        win32gui.UnregisterClass(className, hInstance)
        print("✅ Window class unregistered successfully.")
    except Exception as e:
        print(f"Failed to unregister class: {e}")

def check_webview_status():
    """Check if webview is still open, and handle closure"""
    global keep_running
    while keep_running:
        # If there are no windows or the window is not visible
        if not webview.windows or not webview.windows[0].visible:
            keep_running = False
            print("Webview closed, shutting down protection window...")
            break
        time.sleep(0.5)

def create_protected_webview():
    
    """Create a webview and protect it once created"""
    # URL to load in the webview
    # url = "https://next-big-idea.vercel.app/facilitate/BigData/b105010b-63b2-4412-b0aa-699c82cf32be/fe"  # Change this to any website you want
    url = "https://nextim-vert.vercel.app/facilitate/session"
    # url = "https://docs.google.com/document/d/1-gkzJr6U6543GkCcACJokQJI2ekUHCrdaaSREhdr3Vs/edit?tab=t.0"
    # Create the webview window
    window = webview.create_window("Protected Webview", url, width=800, height=600)
    
    # Start a thread to protect and make the webview transparent
    webview_process_thread = threading.Thread(target=process_webview_window)
    webview_process_thread.daemon = True
    webview_process_thread.start()
    
    # Start a thread to monitor webview status
    window_check_thread = threading.Thread(target=check_webview_status)
    window_check_thread.daemon = True
    window_check_thread.start()
    
    # Start webview
    webview.start()
    
    # Signal the protection window to close
    global keep_running
    keep_running = False

def main():
    try:
        # Start the protected indicator window in a separate thread
        # protection_thread = threading.Thread(target=create_protected_window_in_thread)
        # protection_thread.daemon = True
        # protection_thread.start()
        
        # Create the webview in the main thread and protect it
        create_protected_webview()
        
    except Exception as e:
        print(f"Error: {e}")
        global keep_running
        keep_running = False
        sys.exit(1)

if __name__ == "__main__":
    main()