import cv2
import numpy as np
import os
import time
import json
import sys
import winreg

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import pystray
from pystray import MenuItem as item
from PIL import Image, ImageDraw
import tkinter as tk
from tkinter import filedialog

APP_NAME = "AutoCropNoiSoi"

observer = None

# ====== FIX: Lưu config ở AppData ======

APPDATA_PATH = os.path.join(os.getenv("LOCALAPPDATA"), APP_NAME)
os.makedirs(APPDATA_PATH, exist_ok=True)
CONFIG_FILE = os.path.join(APPDATA_PATH, "config.json")


# ================= IMAGE PROCESS =================

def process_image(input_path, output_folder,
                  threshold=12, trim=6,
                  alpha=1.08, beta=8):

    img = cv2.imread(input_path)
    if img is None:
        return

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)

    kernel = np.ones((5, 5), np.uint8)
    mask = cv2.erode(mask, kernel, iterations=1)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return

    largest = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(largest)

    x += trim
    y += trim
    w -= trim * 2
    h -= trim * 2

    cropped = img[y:y+h, x:x+w]

    bright = cv2.convertScaleAbs(cropped, alpha=alpha, beta=beta)

    sharpen_kernel = np.array([[0, -1, 0],
                               [-1, 5, -1],
                               [0, -1, 0]])

    sharp = cv2.filter2D(bright, -1, sharpen_kernel)

    filename = os.path.basename(input_path)
    output_path = os.path.join(output_folder, filename)

    cv2.imwrite(output_path, sharp, [cv2.IMWRITE_JPEG_QUALITY, 100])


# ================= CONFIG =================

def save_config(input_folder, output_folder):
    with open(CONFIG_FILE, "w") as f:
        json.dump({"input": input_folder, "output": output_folder}, f)


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return None


# ================= WATCHER =================

class ImageHandler(FileSystemEventHandler):
    def __init__(self, output_folder):
        self.output_folder = output_folder

    def on_created(self, event):
        if event.is_directory:
            return
        if event.src_path.lower().endswith(('.jpg', '.jpeg', '.png')):
            time.sleep(0.5)
            process_image(event.src_path, self.output_folder)


def scan_existing(input_folder, output_folder):
    for file in os.listdir(input_folder):
        if file.lower().endswith(('.jpg', '.jpeg', '.png')):
            input_path = os.path.join(input_folder, file)
            output_path = os.path.join(output_folder, file)
            if not os.path.exists(output_path):
                process_image(input_path, output_folder)


def start_watch(input_folder, output_folder):
    global observer
    event_handler = ImageHandler(output_folder)
    observer = Observer()
    observer.schedule(event_handler, input_folder, recursive=False)
    observer.start()


# ================= STARTUP =================

def add_to_startup():
    exe_path = sys.executable
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Run",
                         0, winreg.KEY_SET_VALUE)
    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe_path)
    winreg.CloseKey(key)


# ================= TRAY =================

def create_icon():
    image = Image.new('RGB', (64, 64), (0, 120, 215))
    draw = ImageDraw.Draw(image)
    draw.ellipse((16, 16, 48, 48), fill=(255, 255, 255))
    return image


def configure(icon, item):
    root = tk.Tk()
    root.withdraw()

    input_folder = filedialog.askdirectory(title="Chọn thư mục chứa ảnh")
    if not input_folder:
        return
    output_folder = filedialog.askdirectory(title="Chọn thư mục xuất ảnh")
    if not output_folder:
        return

    save_config(input_folder, output_folder)


def quit_app(icon, item):
    global observer
    if observer:
        observer.stop()
        observer.join()
    icon.stop()


def open_output(icon, item):
    config = load_config()
    if config:
        os.startfile(config["output"])


# ================= MAIN =================

def main():
    config = load_config()

    if not config:
        root = tk.Tk()
        root.withdraw()
        input_folder = filedialog.askdirectory(title="Chọn thư mục chứa ảnh")
        output_folder = filedialog.askdirectory(title="Chọn thư mục xuất ảnh")
        if not input_folder or not output_folder:
            return
        save_config(input_folder, output_folder)
    else:
        input_folder = config["input"]
        output_folder = config["output"]

    scan_existing(input_folder, output_folder)
    start_watch(input_folder, output_folder)
    add_to_startup()

    icon = pystray.Icon(
        APP_NAME,
        create_icon(),
        APP_NAME,
        menu=pystray.Menu(
            item("Cấu hình lại", configure),
            item("Mở thư mục Output", open_output),
            pystray.Menu.SEPARATOR,
            item("Trần Sơn - 0973003173",
                 lambda icon, item: None,
                 enabled=False),
            pystray.Menu.SEPARATOR,
            item("Thoát", quit_app)
        )
    )

    icon.run()


if __name__ == "__main__":
    main()