import sys

# Dosyayı oku
with open(r'c:\Yeni klasör\Giyim\screens\stock_screen.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Hatalı escape karakterlerini düzelt
content = content.replace('\\"', '"')

# Dosyayı yaz
with open(r'c:\Yeni klasör\Giyim\screens\stock_screen.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed!")
