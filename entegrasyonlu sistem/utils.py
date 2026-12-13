import sys
import os
from pathlib import Path

def get_base_path():
    """
    Returns the base path for the application.
    If frozen (bundled), returns the temp path (sys._MEIPASS).
    If not frozen, returns the project root directory.
    Use this for bundled assets like icons, templates, static images.
    """
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    else:
        return Path(__file__).parent

def get_app_data_path():
    """
    Returns the path for persistent data.
    If frozen, returns the directory containing the executable.
    If not frozen, returns the project root.
    Use this for database, uploaded images, configuration files.
    """
    if getattr(sys, 'frozen', False):
        return Path(os.path.dirname(sys.executable))
    else:
        return Path(__file__).parent
