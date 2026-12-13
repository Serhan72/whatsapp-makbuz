# -*- coding: utf-8 -*-
"""
Dara Giyim - Satış ve Yönetim Sistemi
Başlangıç: Ortada 3 renkli kutucuk (Ürün Ekle | Ürün Sat | Yönetici). Tıklayınca ilgili ekrana geçiş.
"""

from otomasyon import MakbuzSistemi
import customtkinter as ctk
import sys
from pathlib import Path
from PIL import Image


import utils

ROOT = utils.get_base_path()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import database as db
from screens import StockScreen, SellScreen, ReportsScreen


# Koyu tema arka plan rengi (Python 3.12 + CustomTkinter uyumlu)
BG_DARK = "#233C72"
BG_LIGHT = "#F5F5F5"

# Kutucuk renkleri (mavi tema uyumlu - gradient efektli)
CARD_URUN_AL = ("#00B694", "#00B694")    # sol - ürün al (yeşil/teal)
CARD_URUN_SAT = ("#A56CB9", "#A56CB9")   # orta - ürün sat (mor)
CARD_KAR_ZARAR = ("#FF9505", "#FF9505")  # sağ - kar/zarar (turuncu)


def main():
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")

    try:
        db.init_db()
    except Exception as e:
        ctk.CTkMessageBox(title="Veritabanı Hatası", message=f"Veritabanı başlatılamadı: {e}", icon="cancel")
        return

    app = ctk.CTk()
    app.title("Dara Giyim - Satış ve Yönetim Sistemi")
    
    # Ekran boyutunu al ve pencereyi ekrana göre oranla (ekranın %90'ı)
    screen_width = app.winfo_screenwidth()
    screen_height = app.winfo_screenheight()
    
    # Pencere boyutunu ekranın %90'ı olarak ayarla
    window_width = int(screen_width * 0.9)
    window_height = int(screen_height * 0.9)
    
    # Pencereyi ortala
    x_position = (screen_width - window_width) // 2
    y_position = (screen_height - window_height) // 2
    
    app.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
    app.minsize(1000, 700)  # Minimum boyut biraz artırıldı
    
    # Pencereyi maksimize et (isteğe bağlı - yorumu kaldırırsanız tam ekran açılır)
    # app.state('zoomed')  # Windows için


    # Sayfa geçişleri için referanslar (widget'lar oluşturulduktan sonra doldurulacak)
    nav = {}

    def go_to(name: str):
        nav["home_frame"].pack_forget()
        nav["content"].pack(fill="both", expand=True)
        for fr in nav["frames"].values():
            fr.pack_forget()
        nav["frames"][name].pack(fill="both", expand=True)
        
        # Ekran yenileme (Veri güncelliği için)
        if name == "sales":
            nav["frames"]["sales"]._load_products()
        elif name == "stock":
            nav["frames"]["stock"]._load_products()
        elif name == "reports":
            nav["frames"]["reports"]._refresh_active_tab()

    def go_home():
        nav["content"].pack_forget()
        for fr in nav["frames"].values():
            fr.pack_forget()
        nav["home_frame"].pack(fill="both", expand=True)

    # Ana konteyner: ya 3 kutucuk ya da seçilen ekran
    container = ctk.CTkFrame(app, fg_color=BG_DARK)
    container.pack(fill="both", expand=True, padx=20, pady=20)

    # ----- Ana sayfa: 3 kutucuk (ortada) -----
    home_frame = ctk.CTkFrame(container, fg_color=BG_DARK)
    home_frame.pack(fill="both", expand=True)

    # Logo
    try:
        logo_path = ROOT / "assets" / "logo.jpg"
        logo_img = ctk.CTkImage(light_image=Image.open(logo_path), dark_image=Image.open(logo_path), size=(200, 200))
        logo_label = ctk.CTkLabel(home_frame, image=logo_img, text="")
        logo_label.pack(pady=(30, 20))
    except:
        title = ctk.CTkLabel(home_frame, text="dara", font=ctk.CTkFont(size=48, weight="bold"))
        title.pack(pady=(30, 20))
    

    cards_frame = ctk.CTkFrame(home_frame, fg_color=BG_DARK)
    cards_frame.pack(expand=True, pady=(0, 50))

    card_width = 260
    card_height = 200
    pad = 24

    # --- WHATSAPP BUTONU (Kartların Altına Eklenecek) ---

    def whatsapp_panelini_ac():
        try:
            # app değişkenini gönderiyoruz
            MakbuzSistemi(app, db_adi=str(db.DB_PATH))
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Hata", f"Otomasyon başlatılamadı:\n{str(e)}")

    btn_whatsapp = ctk.CTkButton(home_frame,
                                 text="✆ WhatsApp Sipariş Çek",
                                 fg_color="#25D366",  # WhatsApp Yeşili
                                 hover_color="#128C7E",
                                 height=50,
                                 width=300,
                                 font=("Arial", 16, "bold"),
                                 corner_radius=25,
                                 command=whatsapp_panelini_ac)

    # Butonu sayfaya yerleştir
    btn_whatsapp.pack(pady=(20, 50))
    # ----------------------------------------------------

    # Sol: Ürün Al
    card_ekle = ctk.CTkFrame(cards_frame, width=card_width, height=card_height, corner_radius=16, fg_color=CARD_URUN_AL[1], border_width=0)
    card_ekle.pack(side="left", padx=pad)
    card_ekle.pack_propagate(False)
    ctk.CTkLabel(card_ekle, text="Ürün Al", font=ctk.CTkFont(size=22, weight="bold"), text_color="white").pack(pady=(24, 8), padx=20, anchor="w")
    ctk.CTkLabel(card_ekle, text="Toptancıdan ürün alma,\nstok güncelleme, varyant ekleme", font=ctk.CTkFont(size=13), text_color="#e5e5e5", justify="left").pack(pady=(0, 20), padx=20, anchor="w")
    btn_ekle = ctk.CTkButton(card_ekle, text="Ürün Al Ekranına Git", width=180, height=40, fg_color="white", text_color=CARD_URUN_AL[1], command=lambda: go_to("stock"))
    btn_ekle.pack(side="bottom", pady=20)

    # Orta: Ürün Sat
    card_sat = ctk.CTkFrame(cards_frame, width=card_width, height=card_height, corner_radius=16, fg_color=CARD_URUN_SAT[1], border_width=0)
    card_sat.pack(side="left", padx=pad)
    card_sat.pack_propagate(False)
    ctk.CTkLabel(card_sat, text="Ürün Sat", font=ctk.CTkFont(size=22, weight="bold"), text_color="white").pack(pady=(24, 8), padx=20, anchor="w")
    ctk.CTkLabel(card_sat, text="Stoktaki ürünler, arama,\nadet girip satış tamamlama", font=ctk.CTkFont(size=13), text_color="#e5e5e5", justify="left").pack(pady=(0, 20), padx=20, anchor="w")
    btn_sat = ctk.CTkButton(card_sat, text="Ürün Sat Ekranına Git", width=180, height=40, fg_color="white", text_color=CARD_URUN_SAT[1], command=lambda: go_to("sales"))
    btn_sat.pack(side="bottom", pady=20)

    # Sağ: Kar/Zarar
    card_yonetici = ctk.CTkFrame(cards_frame, width=card_width, height=card_height, corner_radius=16, fg_color=CARD_KAR_ZARAR[1], border_width=0)
    card_yonetici.pack(side="left", padx=pad)
    card_yonetici.pack_propagate(False)
    ctk.CTkLabel(card_yonetici, text="Kar / Zarar", font=ctk.CTkFont(size=22, weight="bold"), text_color="white").pack(pady=(24, 8), padx=20, anchor="w")
    ctk.CTkLabel(card_yonetici, text="Ürün ve beden bazlı kar,\ngünlük/haftalık/aylık toplam", font=ctk.CTkFont(size=13), text_color="#e5e5e5", justify="left").pack(pady=(0, 20), padx=20, anchor="w")
    btn_yonetici = ctk.CTkButton(card_yonetici, text="Kar/Zarar Ekranına Git", width=180, height=40, fg_color="white", text_color=CARD_KAR_ZARAR[1], command=lambda: go_to("reports"))
    btn_yonetici.pack(side="bottom", pady=20)

    # Kart çerçevesine tıklanınca da ilgili ekrana git
    for card, name in [(card_ekle, "stock"), (card_sat, "sales"), (card_yonetici, "reports")]:
        card.bind("<Button-1>", lambda e, n=name: go_to(n))

    # ----- Ekranlar (başta gizli) -----
    content = ctk.CTkFrame(container, fg_color=BG_LIGHT)

    header = ctk.CTkFrame(content, fg_color=BG_LIGHT, height=50)
    header.pack(fill="x", pady=(0, 10))
    header.pack_propagate(False)
    btn_home = ctk.CTkButton(header, text="← Ana Sayfa", width=120, height=36, fg_color=BG_DARK, anchor="w", command=go_home)
    btn_home.pack(side="left")

    frames = {}
    frames["sales"] = SellScreen(content, fg_color=BG_LIGHT)
    frames["stock"] = StockScreen(content, fg_color=BG_LIGHT)
    frames["reports"] = ReportsScreen(content, fg_color=BG_LIGHT)

    for f in frames.values():
        f.pack(fill="both", expand=True)

    # Geçiş fonksiyonlarının kullandığı referansları doldur
    nav["home_frame"] = home_frame
    nav["content"] = content
    nav["frames"] = frames

    app.mainloop()


if __name__ == "__main__":
    main()
