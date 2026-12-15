import ctypes
import struct
import time
import cv2
import numpy as np
import win32api
import win32con
import win32gui
import win32process
import math

# --- CONFIGURATION ---
VIDEO_PATH = r"..." # Add video path here
# ---------------------

LVM_FIRST = 0x1000
LVM_GETITEMCOUNT = LVM_FIRST + 4
LVM_SETITEMPOSITION = LVM_FIRST + 15
LVM_GETITEMPOSITION = LVM_FIRST + 16
WM_SETREDRAW = 0x000B

winmm = ctypes.windll.winmm

def mci(command):
  """Sends a native Windows multimedia command to play/sync audio directly from the MP4."""
  buf = ctypes.create_unicode_buffer(255)
  winmm.mciSendStringW(command, buf, 254, 0)
  return buf.value

def get_desktop_listview_hwnd():
  progman = win32gui.FindWindow("Progman", None)
  defview = win32gui.FindWindowEx(progman, 0, "SHELLDLL_DefView", None)
  if not defview:
    shells = []
    win32gui.EnumWindows(
        lambda hwnd, res: (
            res.append(win32gui.FindWindowEx(hwnd, 0, "SHELLDLL_DefView", None))
            if win32gui.FindWindowEx(hwnd, 0, "SHELLDLL_DefView", None)
            else None
        ),
        shells,
    )
    if shells:
      defview = shells[0]
  return win32gui.FindWindowEx(defview, 0, "SysListView32", "FolderView")


def get_icon_positions(hwnd, count):
  _, pid = win32process.GetWindowThreadProcessId(hwnd)
  h_process = win32api.OpenProcess(
      win32con.PROCESS_VM_OPERATION | win32con.PROCESS_VM_READ, False, pid
  )
  remote_mem = ctypes.windll.kernel32.VirtualAllocEx(
      h_process.handle, 0, 8, win32con.MEM_COMMIT, win32con.PAGE_READWRITE
  )
  positions = []
  buf = ctypes.create_string_buffer(8)
  bytes_read = ctypes.c_size_t(0)

  for i in range(count):
    win32api.SendMessage(hwnd, LVM_GETITEMPOSITION, i, remote_mem)
    ctypes.windll.kernel32.ReadProcessMemory(
        h_process.handle, remote_mem, buf, 8, ctypes.byref(bytes_read)
    )
    x, y = struct.unpack("ii", buf.raw)
    positions.append((x, y))

  ctypes.windll.kernel32.VirtualFreeEx(
      h_process.handle, remote_mem, 0, win32con.MEM_RELEASE
  )
  win32api.CloseHandle(h_process)
  return positions


def set_icon_pos(hwnd, index, x, y):
  lparam = ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)
  win32api.SendMessage(hwnd, LVM_SETITEMPOSITION, index, lparam)


def main():
  hwnd = get_desktop_listview_hwnd()
  icon_count = win32api.SendMessage(hwnd, LVM_GETITEMCOUNT, 0, 0)
  print(f"Found {icon_count} icons on Desktop.")

  if icon_count < 200:
    print("Please add ",200 - icon_count , " more icons in your desktop by running dummyfile_cloner.py")
    time.sleep(3)
    return

  original_positions = get_icon_positions(hwnd, icon_count)
  k = math.sqrt((icon_count * 2.5) / 12.0)
  GRID_COLS = max(4, round(4 * k))
  GRID_ROWS = max(3, round(3 * k))
  print(f"Detected {icon_count} icons -> Auto-set grid to {GRID_COLS}x{GRID_ROWS}")
  screen_w = win32api.GetSystemMetrics(0)
  screen_h = win32api.GetSystemMetrics(1)
  cell_w = screen_w / GRID_COLS
  cell_h = screen_h / GRID_ROWS

  cap = cv2.VideoCapture(VIDEO_PATH)
  video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
  total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

  mci(f'open "{VIDEO_PATH}" alias badapple')
  mci("set badapple time format milliseconds")

  print("Starting in 3 seconds... Press ESC anytime to stop!")
  time.sleep(3)

  mci("play badapple")
  fallback_start = time.time()

  try:
    while cap.isOpened():
      if win32api.GetAsyncKeyState(0x1B) & 0x8000:
        break

      pos_str = mci("status badapple position")
      if pos_str.isdigit():
        elapsed_sec = int(pos_str) / 1000.0
      else:
        elapsed_sec = time.time() - fallback_start

      target_frame = int(elapsed_sec * video_fps)
      if target_frame >= total_frames:
        break

      cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
      ret, frame = cap.read()
      if not ret:
        break

      gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
      resized = cv2.resize(
          gray, (GRID_COLS, GRID_ROWS), interpolation=cv2.INTER_AREA
      )

      ys, xs = np.where(resized > 128)
      white_pixels = list(zip(xs, ys))

      win32api.SendMessage(hwnd, WM_SETREDRAW, 0, 0)

      if len(white_pixels) == 0:
        for idx in range(icon_count):
          set_icon_pos(hwnd, idx, -200, -200)
      else:
        indices = np.linspace(0, len(white_pixels) - 1, icon_count, dtype=int)
        for icon_idx, pixel_idx in enumerate(indices):
          gx, gy = white_pixels[pixel_idx]
          set_icon_pos(hwnd, icon_idx, gx * cell_w, gy * cell_h)

      win32api.SendMessage(hwnd, WM_SETREDRAW, 1, 0)
      win32gui.InvalidateRect(hwnd, None, False)

  finally:
    mci("stop badapple")
    mci("close badapple")
    win32api.SendMessage(hwnd, WM_SETREDRAW, 1, 0)
    cap.release()
    for idx, (ox, oy) in enumerate(original_positions):
      set_icon_pos(hwnd, idx, ox, oy)
    win32gui.InvalidateRect(hwnd, None, True)
    print("Done! Audio stopped and original desktop layout restored.")


if __name__ == "__main__":
  main()
