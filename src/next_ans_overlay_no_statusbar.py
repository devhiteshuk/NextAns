import ctypes
import win32gui
import win32con
import win32api
import time
import webview
import threading
import sys
from ctypes import wintypes

keep_running = True  # Global flag to control background threads

class ProtectWindowsApi:
    """Helper class to protect windows using Windows API"""

    @staticmethod
    def protect_window_from_capture(hwnd):
        user32 = ctypes.windll.user32
        WDA_EXCLUDEFROMCAPTURE = 0x11
        return user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)

    @staticmethod
    def make_window_transparent(hwnd, opacity=200):
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style | win32con.WS_EX_LAYERED)
        win32gui.SetLayeredWindowAttributes(hwnd, 0, opacity, win32con.LWA_ALPHA)

    @staticmethod
    def get_window_title(hwnd):
        return win32gui.GetWindowText(hwnd)

    @staticmethod
    def enum_windows(callback, param=None):
        return win32gui.EnumWindows(callback, param)
    
    @staticmethod
    def hide_from_taskbar(hwnd):
        """Hide window from taskbar by modifying window styles"""
        ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        
        # Remove WS_EX_APPWINDOW and add WS_EX_TOOLWINDOW
        ex_style = ex_style & ~win32con.WS_EX_APPWINDOW
        ex_style = ex_style | win32con.WS_EX_TOOLWINDOW
        
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
        
        # Force re-show to apply style changes
        win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
        win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

def protect_all_child_windows(hwnd):
    def enum_child_callback(child_hwnd, _):
        ProtectWindowsApi.protect_window_from_capture(child_hwnd)
        return True

    ProtectWindowsApi.protect_window_from_capture(hwnd)
    win32gui.EnumChildWindows(hwnd, enum_child_callback, None)
    print("✅ Applied protection to all child windows.")

def process_webview_window():
    webview_processed = False
    webview_found = False

    for _ in range(10):  # Try for 10 seconds
        def enum_window_callback(hwnd, results):
            nonlocal webview_processed, webview_found
            title = ProtectWindowsApi.get_window_title(hwnd)
            if "Protected Webview" in title:
                webview_found = True
                print(f"Found window: {title} (handle: {hwnd})")
                try:
                    protect_all_child_windows(hwnd)
                    ProtectWindowsApi.make_window_transparent(hwnd, 200)
                    ProtectWindowsApi.hide_from_taskbar(hwnd)
                    print("✅ Protected, transparent, and hidden from taskbar.")
                    webview_processed = True
                except Exception as e:
                    print(f"❌ Error applying window modifications: {e}")
                return False
            return True

        ProtectWindowsApi.enum_windows(enum_window_callback)

        if webview_found:
            break
        print("Waiting for webview window...")
        time.sleep(1)

    if not webview_found:
        print("❌ Webview window not found.")

    return webview_processed

def check_webview_status():
    global keep_running
    while keep_running:
        if not webview.windows or not webview.windows[0].visible:
            keep_running = False
            print("Webview closed.")
            break
        time.sleep(0.5)

def create_protected_webview():
    url = "https://docs.google.com/document/d/1-gkzJr6U6543GkCcACJokQJI2ekUHCrdaaSREhdr3Vs/edit?tab=t.0"
    window = webview.create_window("Protected Webview", url, width=800, height=600, frameless=False)

    threading.Thread(target=process_webview_window, daemon=True).start()
    threading.Thread(target=check_webview_status, daemon=True).start()

    webview.start()
    global keep_running
    keep_running = False

def main():
    try:
        create_protected_webview()
    except Exception as e:
        print(f"Error: {e}")
        global keep_running
        keep_running = False
        sys.exit(1)

if __name__ == "__main__":
    main()