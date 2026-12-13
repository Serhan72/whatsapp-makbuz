import PyInstaller.__main__
import os
import shutil
from PyInstaller.utils.hooks import collect_data_files

# Define name and main file
name = "DaraGiyimOtomasyon"
main_file = "main.py"

# --- 1. Collect customtkinter assets ---
# CustomTkinter needs its json and theme files to be included
print("Collecting customtkinter data files...")
ctk_data = collect_data_files('customtkinter')

# --- 2. Define Assets to include ---
# Format: (source, destination)
# destination is relative to the internal root (sys._MEIPASS)
add_data = [
    ('assets', 'assets'),
    ('sablon.html', '.'),
    ('logo.png', '.'), 
]

# Convert manual assets to PyInstaller format
add_data_args = []
for src, dest in add_data:
    if os.path.exists(src):
        # On Windows, separator is ;
        add_data_args.append(f'--add-data={src};{dest}')
    else:
        print(f"Warning: Asset not found: {src}")

# Add collected customtkinter data to args
for src, dest in ctk_data:
    add_data_args.append(f'--add-data={src};{dest}')

# --- 3. Hidden imports ---
# Explicitly list all imports that PyInstaller might miss
hidden_imports = [
    'PIL',
    'PIL._tkinter_finder',
    'jinja2',
    'pdfkit',
    'sqlite3',
    'customtkinter', 
    'selenium',
    'selenium.webdriver',
    'selenium.webdriver.chrome.service',
    'selenium.webdriver.common.by',
    'selenium.webdriver.common.keys',
    'matplotlib',
    'matplotlib.backends.backend_tkagg',
]
hidden_imports_args = [f'--hidden-import={m}' for m in hidden_imports]

# --- 4. Run PyInstaller ---
args = [
    main_file,
    f'--name={name}',
    '--onefile',
    '--windowed',  # No console window
    '--clean',
    '--noconfirm',
    # Increase recursion limit for complex deps like matplotlib/pandas if needed
    '--additional-hooks-dir=.', 
] + add_data_args + hidden_imports_args

print(f"Running PyInstaller with args: {args}")
PyInstaller.__main__.run(args)

# --- 5. Post-build: Copy external dependencies ---
print("\n--- Post-build steps ---")
dist_dir = os.path.join(os.getcwd(), 'dist')
wkhtmltopdf_src = os.path.join(os.getcwd(), 'wkhtmltopdf')
wkhtmltopdf_dst = os.path.join(dist_dir, 'wkhtmltopdf')

if os.path.exists(wkhtmltopdf_src):
    print(f"Copying wkhtmltopdf from {wkhtmltopdf_src} to {wkhtmltopdf_dst}...")
    if os.path.exists(wkhtmltopdf_dst):
        try:
            shutil.rmtree(wkhtmltopdf_dst)
        except OSError as e:
            print(f"Error removing old directory: {e}")
    try:
        shutil.copytree(wkhtmltopdf_src, wkhtmltopdf_dst)
        print("wkhtmltopdf copied successfully.")
    except OSError as e:
        print(f"Error copying wkhtmltopdf: {e}")
else:
    print(f"Warning: wkhtmltopdf folder not found at {wkhtmltopdf_src}. Please ensure it exists.")

print("Build complete. Executable is in 'dist' folder.")
