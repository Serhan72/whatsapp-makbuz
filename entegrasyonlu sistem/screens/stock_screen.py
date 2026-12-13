# -*- coding: utf-8 -*-
"""
Ürün Al Ekranı (Toptancıdan ürün çekme)
Ürün listesi gruplu, ürün adına hover ile beden/renk/stok gösterimi.
Manuel ürün ve varyant ekleme, stok güncelleme.
"""

import customtkinter as ctk
from tkinter import messagebox, Toplevel, Label, Frame
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import database as db

BG_DARK = "#F5F5F5"


class HoverTooltip:
    """Ürün adı üzerine gelince beden/renk bilgisini gösteren tooltip."""
    def __init__(self, widget, text_getter):
        self.widget = widget
        self.text_getter = text_getter
        self.tip_window = None
        self.widget.bind("<Enter>", self.show)
        self.widget.bind("<Leave>", self.hide)

    def show(self, event=None):
        if self.tip_window:
            return
        text = self.text_getter()
        if not text:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tip_window = tw = Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        frame = Frame(tw, bg="#333", relief="solid", borderwidth=1)
        frame.pack(padx=1, pady=1)
        lbl = Label(frame, text=text, font=("Segoe UI", 10), justify="left", anchor="w", bg="#333", fg="white", padx=10, pady=8)
        lbl.pack()

    def hide(self, event=None):
        if self.tip_window:
            self.tip_window.destroy()
            self.tip_window = None


class StockScreen(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        # Üst / Alt giyim / Hepsi sekme durumu
        self.kategori_var = ctk.StringVar(value="Hepsi")
        # Arama kutusu
        self.search_var = ctk.StringVar(value="")
        self._build_ui()

    def _build_ui(self):
        top_bar = ctk.CTkFrame(self, fg_color=BG_DARK)
        top_bar.pack(fill="x", padx=20, pady=20)
        ctk.CTkLabel(top_bar, text="Ürün Al (Toptancıdan)", font=ctk.CTkFont(size=24, weight="bold")).pack(side="left")

        # Üst / Alt Giyim / Hepsi seçim butonu
        kategori_switch = ctk.CTkSegmentedButton(
            top_bar,
            values=["Hepsi", "Üst Giyim", "Alt Giyim"],
            variable=self.kategori_var,
            command=lambda _=None: self._load_products(),
            width=300,
            selected_color="#3B82F6",
            selected_hover_color="#2563eb"
        )
        kategori_switch.pack(side="left", padx=20)

        # Arama kutusu
        ctk.CTkLabel(top_bar, text="Stokta ara:", font=ctk.CTkFont(size=13)).pack(side="left", padx=(20, 5))
        search_entry = ctk.CTkEntry(
            top_bar,
            placeholder_text="",
            width=180,
            height=32,
            textvariable=self.search_var
        )
        search_entry.pack(side="left", padx=0)
        # Arama kutusuna her yazıldığında filtreleme yap
        self.search_var.trace_add("write", lambda *args: self._load_products())

        ctk.CTkButton(top_bar, text="Yenile", width=100, command=self._load_products, fg_color="#3b82f6", hover_color="#2563eb", text_color="white").pack(side="right", padx=5)
        ctk.CTkButton(top_bar, text="Yeni Ürün Al", width=140, command=self._open_add_dialog_with_category, fg_color="#10b981", hover_color="#059669", text_color="white").pack(side="right")

        ctk.CTkLabel(self, text="Ürün adının üzerine gelince beden, renk ve stok bilgisi görünür.", font=ctk.CTkFont(size=13), text_color=("gray50", "gray60")).pack(anchor="w", padx=20, pady=(0, 8))

        table_wrap = ctk.CTkScrollableFrame(self, fg_color=BG_DARK)
        table_wrap.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        # Tablo başlıkları: Ürün adı + beden/renk/stok + alış/satış fiyat + işlem
        headers = ["Ürün Adı", "Beden", "Renk", "Stok", "Alış Fiyatı", "Satış Fiyatı", "İşlemler"]
        self.header_frame = ctk.CTkFrame(table_wrap, fg_color="#e5e7eb", height=50)
        self.header_frame.pack(fill="x", pady=(0, 3))
        
        # Başlıkları soldan sağa yerleştir
        ctk.CTkLabel(self.header_frame, text="Ürün Adı", font=ctk.CTkFont(size=14, weight="bold"), width=210, anchor="w", text_color="#374151").pack(side="left", padx=(10, 6), pady=8)
        ctk.CTkLabel(self.header_frame, text="Beden", font=ctk.CTkFont(size=14, weight="bold"), width=82, anchor="center", text_color="#374151").pack(side="left", padx=6, pady=8)
        ctk.CTkLabel(self.header_frame, text="Renk", font=ctk.CTkFont(size=14, weight="bold"), width=112, anchor="center", text_color="#374151").pack(side="left", padx=6, pady=8)
        ctk.CTkLabel(self.header_frame, text="Stok", font=ctk.CTkFont(size=14, weight="bold"), width=72, anchor="center", text_color="#374151").pack(side="left", padx=6, pady=8)
        ctk.CTkLabel(self.header_frame, text="Alış Fiyatı", font=ctk.CTkFont(size=14, weight="bold"), width=102, anchor="w", text_color="#374151").pack(side="left", padx=6, pady=8)
        ctk.CTkLabel(self.header_frame, text="Satış Fiyatı", font=ctk.CTkFont(size=14, weight="bold"), width=102, anchor="w", text_color="#374151").pack(side="left", padx=6, pady=8)
        ctk.CTkLabel(self.header_frame, text="İşlem", font=ctk.CTkFont(size=14, weight="bold"), width=310, anchor="center", text_color="#374151").pack(side="right", padx=(6, 20), pady=8)
        self.rows_frame = ctk.CTkFrame(table_wrap, fg_color=BG_DARK)
        self.rows_frame.pack(fill="both", expand=True)
        self._load_products()

    def _load_products(self):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        try:
            gruplar = db.tum_urunler_grup_varyant()
        except Exception:
            gruplar = []
        secili_kategori = self.kategori_var.get()
        search_query = self.search_var.get().strip().lower()
        row_index = 0  # Zebra striping için satır sayacı
        for g in gruplar:
            urun = g["urun"]
            varyantlar = g["varyantlar"]
            ad = urun["urun_adi"]
            kat = (urun.get("kategori") or "").strip()

            # Arama filtresi - ürün adına göre
            if search_query and search_query not in ad.lower():
                continue

            # Kategori filtresi
            if secili_kategori == "Hepsi":
                pass
            elif secili_kategori == "Alt Giyim":
                if kat != "Alt Giyim":
                    continue
            else:  # Üst Giyim
                if kat == "Alt Giyim":
                    continue

            # Satır ekleme yardımcısı
            def add_row(beden, renk, stok, alis_fiyat=0, satis_fiyat=0, varyant_id=None, idx=0):
                # Zebra striping: Çift satırlar beyaz, tek satırlar açık gri
                bg_color = ("white", "#f9fafb") if idx % 2 == 0 else ("#f9fafb", "#f3f4f6")
                row = ctk.CTkFrame(self.rows_frame, fg_color=bg_color, height=48, corner_radius=8, border_width=1, border_color="#e5e7eb")
                row.pack(fill="x", pady=3, padx=5)
                row.pack_propagate(False)

                # Ürün Adı
                ctk.CTkLabel(
                    row,
                    text=(ad[:28] + "…" if len(ad) > 28 else ad),
                    font=ctk.CTkFont(size=13, weight="bold"),
                    width=200,
                    anchor="w",
                    text_color="#1f2937"
                ).pack(side="left", padx=(10, 6), pady=0)

                # Beden - Basit gösterim
                ctk.CTkLabel(
                    row, text=beden, width=82, anchor="center", font=ctk.CTkFont(size=11), text_color="#4b5563"
                ).pack(side="left", padx=6)

                # Renk - Basit gösterim
                ctk.CTkLabel(
                    row, text=renk, width=112, anchor="center", font=ctk.CTkFont(size=11), text_color="#4b5563"
                ).pack(side="left", padx=6)

                # Stok - Sıfır ise kırmızı renkte göster
                stok_renk = "#ef4444" if stok == 0 else "#4b5563"
                ctk.CTkLabel(
                    row, text=str(stok), width=72, anchor="center", font=ctk.CTkFont(size=11, weight="bold" if stok == 0 else "normal"), text_color=stok_renk
                ).pack(side="left", padx=6)

                # Alış Fiyatı - Daha büyük ve belirgin
                alis_frame = ctk.CTkFrame(row, fg_color="transparent", width=102)
                alis_frame.pack(side="left", padx=6)
                alis_frame.pack_propagate(False)
                ctk.CTkLabel(
                    alis_frame, 
                    text=f"{alis_fiyat:.0f}₺" if alis_fiyat > 0 else "-", 
                    font=ctk.CTkFont(size=13, weight="bold"), 
                    text_color="#dc2626",
                    anchor="w"
                ).pack(expand=True)

                # Satış Fiyatı - Daha büyük ve belirgin
                satis_frame = ctk.CTkFrame(row, fg_color="transparent", width=102)
                satis_frame.pack(side="left", padx=6)
                satis_frame.pack_propagate(False)
                ctk.CTkLabel(
                    satis_frame, 
                    text=f"{satis_fiyat:.0f}₺" if satis_fiyat > 0 else "-", 
                    font=ctk.CTkFont(size=13, weight="bold"), 
                    text_color="#059669",
                    anchor="w"
                ).pack(expand=True)

                # Butonlar - Ortalamak için container frame - SAĞA YASLI
                btn_container = ctk.CTkFrame(row, fg_color="transparent", width=310)
                btn_container.pack(side="right", padx=(6, 10), pady=0)
                btn_container.pack_propagate(False)
                
                btn_frame = ctk.CTkFrame(btn_container, fg_color="transparent")
                btn_frame.place(relx=0.5, rely=0.5, anchor="center")
                
                # Fiyat Güncelle butonu - Sadece varyant varsa göster
                if varyant_id:
                    ctk.CTkButton(btn_frame, text="💰 Fiyat", width=75, height=32, font=ctk.CTkFont(size=11),
                                  fg_color="#8b5cf6", hover_color="#7c3aed", text_color="white",
                                  command=lambda vid=varyant_id, af=alis_fiyat, sf=satis_fiyat: self._open_update_price(vid, af, sf)).pack(side="left", padx=2)
                
                ctk.CTkButton(btn_frame, text="+ Varyant", width=80, height=32, font=ctk.CTkFont(size=11),
                              fg_color="#3b82f6", hover_color="#2563eb", text_color="white",
                              command=lambda uid=urun["id"]: self._open_add_variant_dialog(uid)).pack(side="left", padx=2)
                
                ctk.CTkButton(btn_frame, text="📦 Stok", width=70, height=32, font=ctk.CTkFont(size=11),
                              fg_color="#f59e0b", hover_color="#d97706", text_color="white",
                              command=lambda uid=urun["id"], vlist=varyantlar: self._open_update_stock(uid, vlist)).pack(side="left", padx=2)
                
                if varyant_id:
                    cmd_delete = lambda vid=varyant_id: self._delete_variant(vid)
                else:
                    cmd_delete = lambda uid=urun["id"]: self._delete_product(uid)
                
                ctk.CTkButton(btn_frame, text="🗑", width=50, height=32, font=ctk.CTkFont(size=14),
                              fg_color="#ef4444", hover_color="#dc2626", text_color="white",
                              command=cmd_delete).pack(side="left", padx=2)

            if not varyantlar:
                add_row("-", "-", 0, 0, 0, idx=row_index)
                row_index += 1
            else:
                for v in varyantlar:
                    add_row(
                        v.get("beden", "-"), 
                        v.get("renk", "-"), 
                        v.get("stok_adedi", 0), 
                        v.get("alis_fiyati", 0),
                        v.get("satis_fiyati", 0),
                        v.get("id"), 
                        idx=row_index
                    )
                    row_index += 1

    def _open_add_dialog_with_category(self):
        """Yeni ürün eklemeden önce Üst/Alt giyim seçimi soran küçük pencere."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Kategori Seçin")
        dialog.geometry("320x200")
        dialog.transient(self.winfo_toplevel())

        frame = ctk.CTkFrame(dialog, fg_color=BG_DARK)
        frame.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(
            frame,
            text="Hangi kategoriye ürün ekleyeceksiniz?",
            font=ctk.CTkFont(size=14, weight="bold"),
            wraplength=260,
            justify="center",
        ).pack(pady=(10, 20))

        def sec(kat):
            dialog.destroy()
            self._open_add_dialog(kat)

        btn_row = ctk.CTkFrame(frame, fg_color="transparent")
        btn_row.pack(pady=10)

        ctk.CTkButton(btn_row, text="Üst Giyim", width=110, command=lambda: sec("Üst Giyim"), fg_color="#3b82f6", hover_color="#2563eb").pack(side="left", padx=8)
        ctk.CTkButton(btn_row, text="Alt Giyim", width=110, command=lambda: sec("Alt Giyim"), fg_color="#3b82f6", hover_color="#2563eb").pack(side="left", padx=8)

    def _open_add_dialog(self, kategori_turu=None):
        """Yeni ürün ekleme diyaloğu - Geniş, yan yana düzen."""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Yeni Ürün Al (Toptancıdan)")
        dialog.geometry("1100x800")
        dialog.transient(self.winfo_toplevel())
        
        # Ana taşıyıcı
        f = ctk.CTkScrollableFrame(dialog, fg_color=BG_DARK)
        f.pack(fill="both", expand=True, padx=20, pady=20)

        # --- Üst Bölüm: Ürün Bilgileri (Yatay) ---
        info_frame = ctk.CTkFrame(f, fg_color="transparent")
        info_frame.pack(fill="x", pady=(0, 25))
        
        # Grid ayarları: 3 sütun (Ürün Adı, Alış Fiyatı, Satış Fiyatı)
        info_frame.grid_columnconfigure((0, 1, 2), weight=1)

        # Seçilen kategoriye göre ürün adı placeholder'ı
        secili_kategori = kategori_turu or self.kategori_var.get()
        if secili_kategori == "Alt Giyim":
            urun_placeholder = "Örn: Pantolon"
        else:
            urun_placeholder = "Örn: Tişört"

        # Sütun 0: Ürün Adı
        ctk.CTkLabel(info_frame, text="Ürün Adı *", font=ctk.CTkFont(weight="bold")).grid(row=0, column=0, sticky="w", padx=10)
        e_adi = ctk.CTkEntry(info_frame, height=34, placeholder_text=urun_placeholder)
        e_adi.grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 0))

        # Sütun 1: Alış Fiyatı
        ctk.CTkLabel(info_frame, text="Alış Fiyatı (₺) *", font=ctk.CTkFont(weight="bold")).grid(row=0, column=1, sticky="w", padx=10)
        e_alis = ctk.CTkEntry(info_frame, height=34, placeholder_text="Örn: 50.00")
        e_alis.grid(row=1, column=1, sticky="ew", padx=10, pady=(4, 0))

        # Sütun 2: Satış Fiyatı
        ctk.CTkLabel(info_frame, text="Satış Fiyatı (₺) *", font=ctk.CTkFont(weight="bold")).grid(row=0, column=2, sticky="w", padx=10)
        e_satis = ctk.CTkEntry(info_frame, height=34, placeholder_text="Örn: 100.00")
        e_satis.grid(row=1, column=2, sticky="ew", padx=10, pady=(4, 0))

        # --- Alt Bölüm: Bedenler ve Renkler (Yan Yana) ---
        ctk.CTkLabel(f, text="Beden ve Renk Seçimi", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(0, 15))

        # Üst / Alt giyim beden setleri
        if secili_kategori == "Alt Giyim":
            # Alt giyim: 30'dan 42'ye kadar çift sayılar
            available_sizes = ["30", "32", "34", "36", "38", "40", "42"]
            available_colors = ["Siyah", "Beyaz", "Lacivert", "Gri", "Bej", "Haki", "Mavi", "Füme", "Buzbeyazı"]
        else:
            # Üst giyim: S - 6XL
            available_sizes = ["S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL", "6XL"]
            # Hazır renk seçenekleri (hem üst hem alt giyim için aynı)
            available_colors = ["Siyah", "Beyaz", "Lacivert", "Gri", "Bej", "Haki", "Mavi", "Füme", "Buzbeyazı"]

        def make_spinner(parent, entry, min_val=0):
            def up():
                try:
                    v = int((entry.get() or "0").strip() or "0")
                    entry.delete(0, "end")
                    entry.insert(0, str(v + 1))
                except ValueError:
                    entry.delete(0, "end")
                    entry.insert(0, "0")
            def down():
                try:
                    v = int((entry.get() or "0").strip() or "0")
                    v = max(min_val, v - 1)
                    entry.delete(0, "end")
                    entry.insert(0, str(v))
                except ValueError:
                    entry.delete(0, "end")
                    entry.insert(0, "0")
            btn_up = ctk.CTkButton(parent, text="▲", width=24, height=24, font=ctk.CTkFont(size=9), command=up, fg_color="#e5e7eb", hover_color="#d1d5db", text_color="#374151")
            btn_down = ctk.CTkButton(parent, text="▼", width=24, height=24, font=ctk.CTkFont(size=9), command=down, fg_color="#e5e7eb", hover_color="#d1d5db", text_color="#374151")
            return btn_up, btn_down

        renk_data = {}
        colors_container = ctk.CTkFrame(f, fg_color="transparent")
        colors_container.pack(fill="both", expand=True)

        # Renkler yan yana (5'li satırlar halinde)
        colors_per_row = 5
        for i in range((len(available_colors) + colors_per_row - 1) // colors_per_row):
            colors_container.grid_rowconfigure(i, weight=1)
        for i in range(colors_per_row):
            colors_container.grid_columnconfigure(i, weight=1)

        def toggle_renk_sizes(renk):
            data = renk_data[renk]
            if data["checkbox_var"].get():
                data["beden_frame"].pack(fill="both", expand=True, pady=(10, 0))
            else:
                data["beden_frame"].pack_forget()

        for i, renk in enumerate(available_colors):
            row = i // colors_per_row
            col = i % colors_per_row
            
            # Ana kolon frame'i
            col_frame = ctk.CTkFrame(colors_container, fg_color="#f3f4f6", corner_radius=10, border_width=1, border_color="#e5e7eb")
            col_frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=5)
            
            # Başlık kısmı (Renk Checkbox)
            header_frame = ctk.CTkFrame(col_frame, fg_color="transparent", height=40)
            header_frame.pack(fill="x", padx=10, pady=10)
            
            checkbox_var = ctk.BooleanVar(value=False)
            checkbox = ctk.CTkCheckBox(
                header_frame, 
                text=renk, 
                variable=checkbox_var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda r=renk: toggle_renk_sizes(r)
            )
            checkbox.pack(anchor="center")
            
            # Resim yükleme butonu (her renk için ayrı)
            image_path_var = ctk.StringVar(value="")
            
            def select_image_for_color(renk_name=renk, img_var=image_path_var, btn_frame_ref=None, btn_ref=None, remove_btn_ref=None):
                from tkinter import filedialog
                file_path = filedialog.askopenfilename(
                    title=f"{renk_name} Rengi İçin Fotoğraf Seç",
                    filetypes=[
                        ("Resim Dosyaları", "*.png *.jpg *.jpeg *.gif *.bmp"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                if file_path and btn_ref and btn_frame_ref:
                    img_var.set(file_path)
                    try:
                        from PIL import Image
                        # Resmi yükle ve thumbnail yap
                        img = Image.open(file_path)
                        # CTkImage oluştur
                        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(120, 120))
                        # Butonu güncelle - resmi göster
                        btn_ref[0].configure(image=ctk_img, text="", width=120, height=120)
                        # Silme butonunu göster
                        if remove_btn_ref:
                            remove_btn_ref[0].pack(side="bottom", pady=2)
                    except Exception as e:
                        print(f"Resim yükleme hatası: {e}")
                        from pathlib import Path
                        file_name = Path(file_path).name
                        btn_ref[0].configure(text=f"✓ {file_name[:10]}...", width=120, height=28)
                        if remove_btn_ref:
                            remove_btn_ref[0].pack(side="bottom", pady=2)
            
            def remove_image(img_var=image_path_var, btn_ref=None, remove_btn_ref=None):
                img_var.set("")
                if btn_ref:
                    btn_ref[0].configure(image=None, text="Fotoğraf Ekle", width=120, height=28)
                if remove_btn_ref:
                    remove_btn_ref[0].pack_forget()
            
            img_btn_frame = ctk.CTkFrame(col_frame, fg_color="transparent", width=140, height=150)
            img_btn_frame.pack_propagate(False) # Boyutu sabitle
            img_btn_frame.pack(fill="x", padx=8, pady=(0, 8))
            
            img_upload_btn = ctk.CTkButton(
                img_btn_frame,
                text="Fotoğraf Ekle",
                width=120,
                height=28,
                font=ctk.CTkFont(size=10),
                fg_color="#e5e7eb",
                hover_color="#d1d5db",
                text_color="#374151"
            )
            img_upload_btn.pack(anchor="center", pady=(5, 0))
            
            # Silme butonu (başlangıçta gizli)
            img_remove_btn = ctk.CTkButton(
                img_btn_frame,
                text="🗑 Sil",
                width=60,
                height=24,
                font=ctk.CTkFont(size=9),
                fg_color="#ef4444",
                hover_color="#dc2626"
            )
            # Başlangıçta gizli, resim eklenince görünür olacak
            
            # Command'leri ayarla (closure sorununu önlemek için)
            img_upload_btn.configure(
                command=lambda r=renk, v=image_path_var, f=img_btn_frame, b=img_upload_btn, rb=img_remove_btn: 
                    select_image_for_color(r, v, [f], [b], [rb])
            )
            img_remove_btn.configure(
                command=lambda v=image_path_var, b=img_upload_btn, rb=img_remove_btn:
                    remove_image(v, [b], [rb])
            )
            
            # Dinamik Beden Alanı (Seçilince açılır)
            beden_frame = ctk.CTkFrame(col_frame, fg_color="transparent")
            # pack ile col_frame içine eklenecek (toggle fonksiyonunda)
            
            beden_entries = {}
            
            # Bedenleri bu beden_frame içine doldur
            beden_list_container = ctk.CTkFrame(beden_frame, fg_color="transparent")
            beden_list_container.pack(fill="both", expand=True)
            
            for beden in available_sizes:
                b_row = ctk.CTkFrame(beden_list_container, fg_color="transparent")
                b_row.pack(fill="x", pady=2)
                
                ctk.CTkLabel(b_row, text=beden, width=40, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
                
                e_adet = ctk.CTkEntry(b_row, width=50, height=26, placeholder_text="0")
                e_adet.insert(0, "0")
                e_adet.pack(side="left", padx=2)
                
                bu, bd = make_spinner(b_row, e_adet)
                bu.pack(side="left", padx=1)
                bd.pack(side="left", padx=1)
                
                beden_entries[beden] = e_adet

            renk_data[renk] = {
                "checkbox_var": checkbox_var,
                "beden_frame": beden_frame,
                "beden_entries": beden_entries,
                "image_path": image_path_var
            }
        
        # Özel renk ekleme alanı (en altta, tüm satırın genişliğinde)
        ozel_renk_frame = ctk.CTkFrame(f, fg_color="#f3f4f6", corner_radius=10, border_width=1, border_color="#e5e7eb")
        ozel_renk_frame.pack(fill="x", pady=(10, 0))
        
        ozel_inner = ctk.CTkFrame(ozel_renk_frame, fg_color="transparent")
        ozel_inner.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(ozel_inner, text="Özel Renk Ekle:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=5)
        e_ozel_renk = ctk.CTkEntry(ozel_inner, width=150, height=30, placeholder_text="Renk adı girin")
        e_ozel_renk.pack(side="left", padx=5)
        
        def add_custom_color():
            r_adi = (e_ozel_renk.get() or "").strip()
            if not r_adi or r_adi in renk_data:
                messagebox.showwarning("Uyarı", "Geçersiz veya var olan renk adı.")
                return
            
            # Yeni renk için frame oluştur
            row = len(renk_data) // colors_per_row
            col = len(renk_data) % colors_per_row
            
            col_frame = ctk.CTkFrame(colors_container, fg_color=("gray95", "gray20"), corner_radius=10)
            col_frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=5)
            
            header_frame = ctk.CTkFrame(col_frame, fg_color="transparent", height=40)
            header_frame.pack(fill="x", padx=10, pady=10)
            
            # Checkbox frame (sol tarafta checkbox, sağ tarafta silme butonu)
            checkbox_container = ctk.CTkFrame(header_frame, fg_color="transparent")
            checkbox_container.pack(expand=True)
            
            checkbox_var = ctk.BooleanVar(value=False)
            checkbox = ctk.CTkCheckBox(
                checkbox_container, 
                text=r_adi[:10], 
                variable=checkbox_var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda r=r_adi: toggle_renk_sizes(r)
            )
            checkbox.pack(side="left", padx=5)
            
            # Silme butonu (özel renkler için)
            def remove_custom_color(renk_adi=r_adi, frame_to_remove=col_frame):
                if messagebox.askyesno("Onay", f"{renk_adi} rengini kaldırmak istediğinize emin misiniz?"):
                    # Frame'i grid'den kaldır
                    frame_to_remove.destroy()
                    # renk_data'dan kaldır
                    if renk_adi in renk_data:
                        del renk_data[renk_adi]
            
            remove_btn = ctk.CTkButton(
                checkbox_container,
                text="✕",
                width=24,
                height=24,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="#ef4444",
                hover_color="#dc2626",
                command=lambda: remove_custom_color(r_adi, col_frame)
            )
            remove_btn.pack(side="left", padx=2)
            
            # Resim yükleme butonu (özel renk için)
            custom_image_path_var = ctk.StringVar(value="")
            
            def select_custom_image(renk_name=r_adi, img_var=custom_image_path_var, btn_ref=None):
                from tkinter import filedialog
                file_path = filedialog.askopenfilename(
                    title=f"{renk_name} Rengi İçin Fotoğraf Seç",
                    filetypes=[
                        ("Resim Dosyaları", "*.png *.jpg *.jpeg *.gif *.bmp"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                if file_path:
                    img_var.set(file_path)
                    from pathlib import Path
                    file_name = Path(file_path).name
                    if btn_ref:
                        btn_ref[0].configure(text=f"✓ {file_name[:12]}..." if len(file_name) > 12 else f"✓ {file_name}")
            
            custom_img_btn_frame = ctk.CTkFrame(col_frame, fg_color="transparent")
            custom_img_btn_frame.pack(fill="x", padx=8, pady=(0, 8))
            
            custom_img_upload_btn = ctk.CTkButton(
                custom_img_btn_frame,
                text="Fotoğraf Ekle",
                width=140,
                height=28,
                font=ctk.CTkFont(size=10),
                fg_color="#e5e7eb",
                hover_color="#d1d5db",
                text_color="#374151",
                command=lambda: select_custom_image(r_adi, custom_image_path_var, [custom_img_upload_btn])
            )
            custom_img_upload_btn.pack()
            
            beden_frame = ctk.CTkFrame(col_frame, fg_color="transparent")
            beden_list_container = ctk.CTkFrame(beden_frame, fg_color="transparent")
            beden_list_container.pack(fill="both", expand=True)
            
            beden_entries = {}
            for beden in available_sizes:
                b_row = ctk.CTkFrame(beden_list_container, fg_color="transparent")
                b_row.pack(fill="x", pady=2)
                
                ctk.CTkLabel(b_row, text=beden, width=40, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
                
                e_adet = ctk.CTkEntry(b_row, width=50, height=26, placeholder_text="0")
                e_adet.insert(0, "0")
                e_adet.pack(side="left", padx=2)
                
                bu, bd = make_spinner(b_row, e_adet)
                bu.pack(side="left", padx=1)
                bd.pack(side="left", padx=1)
                
                beden_entries[beden] = e_adet
            
            renk_data[r_adi] = {
                "checkbox_var": checkbox_var,
                "beden_frame": beden_frame,
                "beden_entries": beden_entries,
                "image_path": custom_image_path_var
            }
            
            e_ozel_renk.delete(0, "end")
        
        ctk.CTkButton(ozel_inner, text="Renk Ekle", width=100, height=30, command=add_custom_color).pack(side="left", padx=5)

        def save():
            try:
                urun_adi = (e_adi.get() or "").strip()
                if not urun_adi:
                    messagebox.showwarning("Eksik", "Ürün adı zorunludur.")
                    return
                
                alis_str = (e_alis.get() or "").strip().replace(",", ".")
                alis = float(alis_str) if alis_str else 0
                
                if alis <= 0:
                    messagebox.showwarning("Uyarı", "Alış fiyatı 0 veya negatif olamaz.")
                    return
                
                # Satış fiyatı girişi
                satis_str = (e_satis.get() or "").strip().replace(",", ".")
                satis = float(satis_str) if satis_str else 0
                
                if satis <= 0:
                    messagebox.showwarning("Uyarı", "Satış fiyatı 0 veya negatif olamaz.")
                    return
                
                if alis > satis:
                    if not messagebox.askyesno("⚠️ Dikkat", f"Alış fiyatı ({alis:.2f}₺) satış fiyatından ({satis:.2f}₺) yüksek!\nBu durumda zarar edersiniz.\n\nDevam etmek istiyor musunuz?"):
                        return

                varyantlar = []
                for renk, data in renk_data.items():
                    if data["checkbox_var"].get():
                        # Resim yolunu al ve kaydet
                        raw_img_path = data["image_path"].get()
                        saved_img_path = self._save_image(raw_img_path)
                        
                        for beden, entry in data["beden_entries"].items():
                            try:
                                adet = int((entry.get() or "0").strip() or "0")
                                if adet > 0:
                                    # Varyant listesine resim yolunu da ekle
                                    varyantlar.append((beden, renk, adet, saved_img_path))
                            except ValueError: pass
                
                if not varyantlar:
                    messagebox.showwarning("Eksik", "En az bir renk ve beden seçip stok giriniz.")
                    return

                # Kategori alanı kullanıcıdan alınmıyor; seçim ekranı / sekmeye göre otomatik atanıyor
                secili_kategori = kategori_turu or self.kategori_var.get()
                kategori_deger = "Alt Giyim" if secili_kategori == "Alt Giyim" else "Üst Giyim"

                uid = db.urun_ekle_ana(urun_adi, kategori_deger)
                if uid is None:
                    messagebox.showerror("Hata", "Ürün eklenemedi.")
                    return
                
                for b, r, a, img_path in varyantlar:
                    # db.varyant_ekle artık resim_yolu alıyor
                    db.varyant_ekle(uid, b, r, alis, satis, a, resim_yolu=img_path)
                
                messagebox.showinfo("Başarılı", f"Ürün ve {len(varyantlar)} varyant eklendi.")
                dialog.destroy()
                self._load_products()
            except ValueError:
                messagebox.showerror("Hata", "Geçersiz değerler.")
            except Exception as ex:
                messagebox.showerror("Hata", str(ex))

        # Alt Buton
        ctk.CTkButton(
            f,
            text="Varyantları Kaydet",
            height=45,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#10b981",
            hover_color="#059669",
            command=save,
        ).pack(fill="x", pady=(20, 10))

    def _open_add_variant_dialog(self, urun_id: int):
        """Mevcut ürüne yeni beden/renk varyantı ekleme - Geniş Layout."""
        gruplar = db.tum_urunler_grup_varyant()
        urun_adi = ""
        urun_kategori = ""
        for g in gruplar:
            if g["urun"]["id"] == urun_id:
                urun_adi = g["urun"]["urun_adi"]
                urun_kategori = (g["urun"].get("kategori") or "").strip()
                break
        
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Varyant Ekle: {urun_adi}")
        dialog.geometry("1100x800")
        dialog.transient(self.winfo_toplevel())
        
        f = ctk.CTkScrollableFrame(dialog, fg_color=BG_DARK)
        f.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Üst Panel (Ürün Adı ve Fiyat)
        top_frame = ctk.CTkFrame(f, fg_color="transparent")
        top_frame.pack(fill="x", pady=(0, 20))

        # Sol: Ürün Adı
        ctk.CTkLabel(top_frame, text=f"Ürün: {urun_adi}", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left", padx=10)
        
        # Sağ: Fiyat Alanları
        price_frame = ctk.CTkFrame(top_frame, fg_color="transparent")
        price_frame.pack(side="right", padx=10)
        
        ctk.CTkLabel(price_frame, text="Alış Fiyatı (₺):", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=5)
        e_alis = ctk.CTkEntry(price_frame, width=100, height=32, placeholder_text="50.00")
        e_alis.pack(side="left", padx=(0, 15))
        
        ctk.CTkLabel(price_frame, text="Satış Fiyatı (₺):", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=5)
        e_satis = ctk.CTkEntry(price_frame, width=100, height=32, placeholder_text="100.00")
        e_satis.pack(side="left")

        # --- Bedenler ve Renkler (Yan Yana) ---
        ctk.CTkLabel(f, text="Beden ve Renk Seçimi", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", pady=(0, 15))

        # Üst / Alt giyim beden setleri
        if urun_kategori == "Alt Giyim":
            # Alt giyim: 30'dan 42'ye kadar çift sayılar
            available_sizes = ["30", "32", "34", "36", "38", "40", "42"]
            available_colors = ["Siyah", "Beyaz", "Lacivert", "Gri", "Bej", "Haki", "Mavi", "Füme", "Buzbeyazı"]
        else:
            # Üst giyim: S - 6XL
            available_sizes = ["S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL", "6XL"]
            # Hazır renk seçenekleri (hem üst hem alt giyim için aynı)
            available_colors = ["Siyah", "Beyaz", "Lacivert", "Gri", "Bej", "Haki", "Mavi", "Füme", "Buzbeyazı"]
        
        def make_spinner(parent, entry, min_val=0):
            def up():
                try:
                    v = int((entry.get() or "0").strip() or "0")
                    entry.delete(0, "end")
                    entry.insert(0, str(v + 1))
                except ValueError:
                    entry.delete(0, "end")
                    entry.insert(0, "0")
            def down():
                try:
                    v = int((entry.get() or "0").strip() or "0")
                    v = max(min_val, v - 1)
                    entry.delete(0, "end")
                    entry.insert(0, str(v))
                except ValueError:
                    entry.delete(0, "end")
                    entry.insert(0, "0")
            btn_up = ctk.CTkButton(parent, text="▲", width=24, height=24, font=ctk.CTkFont(size=9), command=up, fg_color="#e5e7eb", hover_color="#d1d5db", text_color="#374151")
            btn_down = ctk.CTkButton(parent, text="▼", width=24, height=24, font=ctk.CTkFont(size=9), command=down, fg_color="#e5e7eb", hover_color="#d1d5db", text_color="#374151")
            return btn_up, btn_down
        
        renk_data = {}
        colors_container = ctk.CTkFrame(f, fg_color="transparent")
        colors_container.pack(fill="both", expand=True)

        # Renkler yan yana (5'li satırlar halinde)
        colors_per_row = 5
        for i in range((len(available_colors) + colors_per_row - 1) // colors_per_row):
            colors_container.grid_rowconfigure(i, weight=1)
        for i in range(colors_per_row):
            colors_container.grid_columnconfigure(i, weight=1)

        def toggle_renk_sizes(renk):
            data = renk_data[renk]
            if data["checkbox_var"].get():
                data["beden_frame"].pack(fill="both", expand=True, pady=(10, 0))
            else:
                data["beden_frame"].pack_forget()

        for i, renk in enumerate(available_colors):
            row = i // colors_per_row
            col = i % colors_per_row
            
            # Kolon
            col_frame = ctk.CTkFrame(colors_container, fg_color="#f3f4f6", corner_radius=10, border_width=1, border_color="#e5e7eb")
            col_frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=5)
            
            # Başlık
            header_frame = ctk.CTkFrame(col_frame, fg_color="transparent", height=40)
            header_frame.pack(fill="x", padx=10, pady=10)
            
            checkbox_var = ctk.BooleanVar(value=False)
            checkbox = ctk.CTkCheckBox(
                header_frame, text=renk, variable=checkbox_var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda r=renk: toggle_renk_sizes(r)
            )
            checkbox.pack(anchor="center")
            
            # Resim yükleme butonu (her renk için ayrı)
            image_path_var = ctk.StringVar(value="")
            
            def select_image_for_color_v(renk_name=renk, img_var=image_path_var, btn_ref=None, remove_btn_ref=None):
                from tkinter import filedialog
                file_path = filedialog.askopenfilename(
                    title=f"{renk_name} Rengi İçin Fotoğraf Seç",
                    filetypes=[
                        ("Resim Dosyaları", "*.png *.jpg *.jpeg *.gif *.bmp"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                if file_path and btn_ref:
                    img_var.set(file_path)
                    try:
                        from PIL import Image
                        img = Image.open(file_path)
                        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(120, 120))
                        btn_ref[0].configure(image=ctk_img, text="", width=120, height=120)
                        if remove_btn_ref:
                            remove_btn_ref[0].pack(side="bottom", pady=2)
                    except Exception:
                        from pathlib import Path
                        file_name = Path(file_path).name
                        btn_ref[0].configure(text=f"✓ {file_name[:10]}...", width=120, height=28)
                        if remove_btn_ref:
                            remove_btn_ref[0].pack(side="bottom", pady=2)
            
            def remove_image_v(img_var=image_path_var, btn_ref=None, remove_btn_ref=None):
                img_var.set("")
                if btn_ref:
                    btn_ref[0].configure(image=None, text="Fotoğraf Ekle", width=120, height=28)
                if remove_btn_ref:
                    remove_btn_ref[0].pack_forget()
            
            img_btn_frame = ctk.CTkFrame(col_frame, fg_color="transparent", width=140, height=150)
            img_btn_frame.pack_propagate(False)
            img_btn_frame.pack(fill="x", padx=8, pady=(0, 8))
            
            img_upload_btn = ctk.CTkButton(
                img_btn_frame,
                text="Fotoğraf Ekle",
                width=120,
                height=28,
                font=ctk.CTkFont(size=10),
                fg_color="#e5e7eb",
                hover_color="#d1d5db",
                text_color="#374151"
            )
            img_upload_btn.pack(anchor="center", pady=(5, 0))
            
            img_remove_btn_v = ctk.CTkButton(
                img_btn_frame,
                text="🗑 Sil",
                width=60,
                height=24,
                font=ctk.CTkFont(size=9),
                fg_color="#ef4444",
                hover_color="#dc2626"
            )
            
            img_upload_btn.configure(
                command=lambda r=renk, v=image_path_var, b=img_upload_btn, rb=img_remove_btn_v:
                    select_image_for_color_v(r, v, [b], [rb])
            )
            img_remove_btn_v.configure(
                command=lambda v=image_path_var, b=img_upload_btn, rb=img_remove_btn_v:
                    remove_image_v(v, [b], [rb])
            )
            
            # Beden Frame
            beden_frame = ctk.CTkFrame(col_frame, fg_color="transparent")
            
            # Beden container - bedenlerin ekleneceği alan
            beden_list_container = ctk.CTkFrame(beden_frame, fg_color="transparent")
            beden_list_container.pack(fill="both", expand=True)
            
            beden_entries = {}
            for beden in available_sizes:
                b_row = ctk.CTkFrame(beden_list_container, fg_color="transparent")
                b_row.pack(fill="x", pady=2)
                ctk.CTkLabel(b_row, text=beden, width=40, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
                e_adet = ctk.CTkEntry(b_row, width=50, height=26, placeholder_text="0")
                e_adet.insert(0, "0")
                e_adet.pack(side="left", padx=2)
                b1, b2 = make_spinner(b_row, e_adet)
                b1.pack(side="left", padx=1)
                b2.pack(side="left", padx=1)
                beden_entries[beden] = e_adet
            
            renk_data[renk] = {"checkbox_var": checkbox_var, "beden_frame": beden_frame, "beden_entries": beden_entries, "image_path": image_path_var}
        
        # Özel Renk Ekleme Alanı (en altta, tüm satırın genişliğinde)
        ozel_renk_frame = ctk.CTkFrame(f, fg_color=("gray95", "gray20"), corner_radius=10)
        ozel_renk_frame.pack(fill="x", pady=(10, 0))
        
        ozel_inner = ctk.CTkFrame(ozel_renk_frame, fg_color="transparent")
        ozel_inner.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(ozel_inner, text="Özel Renk Ekle:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=5)
        e_ozel_renk = ctk.CTkEntry(ozel_inner, width=150, height=30, placeholder_text="Renk adı girin")
        e_ozel_renk.pack(side="left", padx=5)
        
        def add_custom_color():
            r_adi = (e_ozel_renk.get() or "").strip()
            if not r_adi or r_adi in renk_data:
                messagebox.showwarning("Uyarı", "Geçersiz veya var olan renk adı.")
                return
            
            # Yeni renk için frame oluştur
            row = len(renk_data) // colors_per_row
            col = len(renk_data) % colors_per_row
            
            col_frame = ctk.CTkFrame(colors_container, fg_color=("gray95", "gray20"), corner_radius=10)
            col_frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=5)
            
            header_frame = ctk.CTkFrame(col_frame, fg_color="transparent", height=40)
            header_frame.pack(fill="x", padx=10, pady=10)
            
            # Checkbox frame (sol tarafta checkbox, sağ tarafta silme butonu)
            checkbox_container_v = ctk.CTkFrame(header_frame, fg_color="transparent")
            checkbox_container_v.pack(expand=True)
            
            checkbox_var = ctk.BooleanVar(value=False)
            checkbox = ctk.CTkCheckBox(
                checkbox_container_v, 
                text=r_adi[:10], 
                variable=checkbox_var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda r=r_adi: toggle_renk_sizes(r)
            )
            checkbox.pack(side="left", padx=5)
            
            # Silme butonu (özel renkler için)
            def remove_custom_color_v(renk_adi=r_adi, frame_to_remove=col_frame):
                if messagebox.askyesno("Onay", f"{renk_adi} rengini kaldırmak istediğinize emin misiniz?"):
                    # Frame'i grid'den kaldır
                    frame_to_remove.destroy()
                    # renk_data'dan kaldır
                    if renk_adi in renk_data:
                        del renk_data[renk_adi]
            
            remove_btn_v = ctk.CTkButton(
                checkbox_container_v,
                text="✕",
                width=24,
                height=24,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="#ef4444",
                hover_color="#dc2626",
                command=lambda: remove_custom_color_v(r_adi, col_frame)
            )
            remove_btn_v.pack(side="left", padx=2)
            
            # Resim yükleme butonu (özel renk için)
            custom_image_path_var = ctk.StringVar(value="")
            
            def select_custom_image(renk_name=r_adi, img_var=custom_image_path_var, btn_ref=None):
                from tkinter import filedialog
                file_path = filedialog.askopenfilename(
                    title=f"{renk_name} Rengi İçin Fotoğraf Seç",
                    filetypes=[
                        ("Resim Dosyaları", "*.png *.jpg *.jpeg *.gif *.bmp"),
                        ("Tüm Dosyalar", "*.*")
                    ]
                )
                if file_path:
                    img_var.set(file_path)
                    if btn_ref:
                        try:
                            from PIL import Image
                            img = Image.open(file_path)
                            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(120, 120))
                            btn_ref[0].configure(image=ctk_img, text="", width=120, height=120)
                        except Exception:
                            from pathlib import Path
                            file_name = Path(file_path).name
                            btn_ref[0].configure(text=f"✓ {file_name[:10]}...", width=140, height=28)
            
            custom_img_btn_frame = ctk.CTkFrame(col_frame, fg_color="transparent", width=140, height=140)
            custom_img_btn_frame.pack_propagate(False)
            custom_img_btn_frame.pack(fill="both", padx=8, pady=(0, 8))
            
            custom_img_upload_btn = ctk.CTkButton(
                custom_img_btn_frame,
                text="Fotoğraf Ekle",
                width=140,
                height=28,
                font=ctk.CTkFont(size=10),
                fg_color="#e5e7eb",
                hover_color="#d1d5db",
                text_color="#374151",
                command=lambda r=r_adi, v=custom_image_path_var: select_custom_image(r, v, [custom_img_upload_btn])
            )
            custom_img_upload_btn.pack(expand=True)
            
            # Beden Frame (özel renk için)
            beden_frame = ctk.CTkFrame(col_frame, fg_color="transparent")
            beden_list_container = ctk.CTkFrame(beden_frame, fg_color="transparent")
            beden_list_container.pack(fill="both", expand=True)
            
            beden_entries = {}
            for beden in available_sizes:
                b_row = ctk.CTkFrame(beden_list_container, fg_color="transparent")
                b_row.pack(fill="x", pady=2)
                
                ctk.CTkLabel(b_row, text=beden, width=40, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
                
                e_adet = ctk.CTkEntry(b_row, width=50, height=26, placeholder_text="0")
                e_adet.insert(0, "0")
                e_adet.pack(side="left", padx=2)
                
                bu, bd = make_spinner(b_row, e_adet)
                bu.pack(side="left", padx=1)
                bd.pack(side="left", padx=1)
                
                beden_entries[beden] = e_adet
            
            renk_data[r_adi] = {
                "checkbox_var": checkbox_var,
                "beden_frame": beden_frame,
                "beden_entries": beden_entries,
                "image_path": custom_image_path_var
            }
            
            e_ozel_renk.delete(0, "end")
        
        ctk.CTkButton(ozel_inner, text="Renk Ekle", width=100, height=30, command=add_custom_color).pack(side="left", padx=5)

        # Kaydet fonksiyonu - Varyantları veritabanına kaydet
        def save():
            try:
                alis_str = (e_alis.get() or "").strip().replace(",", ".")
                alis = float(alis_str) if alis_str else 0

                if alis <= 0:
                    messagebox.showwarning("Uyarı", "Alış fiyatı 0 veya negatif olamaz.")
                    return
                
                # Satış fiyatı girişi
                satis_str = (e_satis.get() or "").strip().replace(",", ".")
                satis = float(satis_str) if satis_str else 0
                
                if satis <= 0:
                    messagebox.showwarning("Uyarı", "Satış fiyatı 0 veya negatif olamaz.")
                    return
                
                if alis > satis:
                    if not messagebox.askyesno("⚠️ Dikkat", f"Alış fiyatı ({alis:.2f}₺) satış fiyatından ({satis:.2f}₺) yüksek!\nBu durumda zarar edersiniz.\n\nDevam etmek istiyor musunuz?"):
                        return
                
                varyantlar = []
                for renk, data in renk_data.items():
                    if data["checkbox_var"].get():
                        # Resim yolunu al ve kaydet
                        raw_img_path = data["image_path"].get()
                        saved_img_path = self._save_image(raw_img_path)

                        for beden, entry in data["beden_entries"].items():
                            try:
                                adet = int((entry.get() or "0").strip() or "0")
                                if adet > 0:
                                    varyantlar.append((beden, renk, adet, saved_img_path))
                            except ValueError: 
                                pass
                
                if not varyantlar:
                    messagebox.showwarning("Eksik", "En az bir renk/beden ve adet girmelisiniz.")
                    return
                
                for b, r, a, img_path in varyantlar:
                    db.varyant_ekle(urun_id, b, r, alis, satis, a, resim_yolu=img_path)
                
                messagebox.showinfo("Başarılı", f"{len(varyantlar)} varyant eklendi.")
                dialog.destroy()
                self._load_products()
            except ValueError:
                messagebox.showerror("Hata", "Fiyat geçersiz.")
            except Exception as ex:
                messagebox.showerror("Hata", str(ex))
        
        # Kaydet Butonu
        ctk.CTkButton(
            f, 
            text="VARYANTLARI KAYDET", 
            height=45, 
            font=ctk.CTkFont(size=15, weight="bold"), 
            fg_color=("green", "#16a34a"), 
            command=save
        ).pack(fill="x", pady=(20, 10))

    def _save_image(self, source_path):
        if not source_path:
            return None
        try:
            import shutil
            import time
            from pathlib import Path
            
            import utils
            
            root = utils.get_app_data_path()
            images_dir = root / "images"
            images_dir.mkdir(exist_ok=True)
            
            src = Path(source_path)
            # Benzersiz isim: timestamp_filename
            new_name = f"{int(time.time())}_{src.name}"
            dest = images_dir / new_name
            
            shutil.copy2(src, dest)
            return "images/" + new_name
        except Exception as e:
            print(f"Resim kopyalama hatası: {e}")
            return None

    def _open_update_stock(self, urun_id: int, varyantlar: list):
        if not varyantlar:
            messagebox.showinfo("Bilgi", "Güncellenecek varyant yok.")
            return
        dialog = ctk.CTkToplevel(self)
        dialog.title("Stok Güncelle")
        dialog.geometry("380x280")
        dialog.transient(self.winfo_toplevel())
        f = ctk.CTkFrame(dialog, fg_color=BG_DARK)
        f.pack(fill="both", expand=True, padx=20, pady=20)
        ctk.CTkLabel(f, text="Hangi varyantın stokunu güncelleyeceksiniz?").pack(anchor="w")
        opts = [f"{v['beden']} - {v['renk']} (Mevcut: {v['stok_adedi']})" for v in varyantlar]
        var_combo = ctk.CTkComboBox(f, values=opts, width=320, height=36)
        var_combo.pack(fill="x", pady=(8, 16))
        ctk.CTkLabel(f, text="Yeni stok adedi:").pack(anchor="w")
        e_stok = ctk.CTkEntry(f, width=200, height=36)
        e_stok.pack(fill="x", pady=(0, 16))
        idx = 0
        if opts:
            var_combo.set(opts[0])
            e_stok.insert(0, str(varyantlar[0]["stok_adedi"]))

        def save():
            try:
                idx = opts.index(var_combo.get()) if var_combo.get() in opts else 0
                v = varyantlar[idx]
                val = int((e_stok.get() or "0").strip() or "0")
                if val < 0:
                    messagebox.showwarning("Hata", "Stok 0'dan küçük olamaz.")
                    return
                if db.varyant_stok_guncelle(v["id"], val):
                    messagebox.showinfo("Başarılı", "Stok güncellendi.")
                    dialog.destroy()
                    self._load_products()
                else:
                    messagebox.showerror("Hata", "Güncelleme yapılamadı.")
            except ValueError:
                messagebox.showerror("Hata", "Geçerli bir sayı girin.")
        ctk.CTkButton(f, text="Güncelle", command=save, fg_color="#10b981", hover_color="#059669", text_color="white").pack(pady=(8, 0))

    def _delete_product(self, urun_id: int):
        if not messagebox.askyesno("Onay", "Bu ürünü ve tüm varyantlarını silmek istediğinize emin misiniz?"):
            return
        db.urun_ana_sil(urun_id)
        self._load_products()
        messagebox.showinfo("Bilgi", "Ürün silindi.")

    def _delete_variant(self, varyant_id: int):
        if not messagebox.askyesno("Onay", "Sadece bu varyantı silmek istediğinize emin misiniz?"):
            return
        db.varyant_sil(varyant_id)
        self._load_products()
        messagebox.showinfo("Bilgi", "Varyant silindi.")

    def _open_update_price(self, varyant_id: int, current_alis: float, current_satis: float):
        """Varyant fiyatlarını güncelleme diyaloğu"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Fiyat Güncelle")
        dialog.geometry("450x350")
        dialog.transient(self.winfo_toplevel())
        
        f = ctk.CTkFrame(dialog, fg_color=BG_DARK)
        f.pack(fill="both", expand=True, padx=25, pady=25)
        
        # Başlık
        ctk.CTkLabel(
            f, 
            text="💰 Fiyat Güncelleme", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=(0, 20))
        
        # Alış Fiyatı
        alis_frame = ctk.CTkFrame(f, fg_color="transparent")
        alis_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(
            alis_frame, 
            text="Alış Fiyatı (₺):", 
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#dc2626"
        ).pack(anchor="w", pady=(0, 5))
        
        e_alis = ctk.CTkEntry(
            alis_frame, 
            width=350, 
            height=40, 
            font=ctk.CTkFont(size=16),
            placeholder_text="Örn: 50.00"
        )
        e_alis.pack(fill="x")
        e_alis.insert(0, str(current_alis))
        
        # Satış Fiyatı
        satis_frame = ctk.CTkFrame(f, fg_color="transparent")
        satis_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(
            satis_frame, 
            text="Satış Fiyatı (₺):", 
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#059669"
        ).pack(anchor="w", pady=(0, 5))
        
        e_satis = ctk.CTkEntry(
            satis_frame, 
            width=350, 
            height=40, 
            font=ctk.CTkFont(size=16),
            placeholder_text="Örn: 100.00"
        )
        e_satis.pack(fill="x")
        e_satis.insert(0, str(current_satis))
        
        # Kar Marjı Bilgisi
        kar_frame = ctk.CTkFrame(f, fg_color="#f3f4f6", corner_radius=10)
        kar_frame.pack(fill="x", pady=(15, 10))
        
        kar_label = ctk.CTkLabel(
            kar_frame,
            text="",
            font=ctk.CTkFont(size=13),
            text_color="#6b7280"
        )
        kar_label.pack(pady=10)
        
        def update_kar_info(*args):
            try:
                alis = float(e_alis.get() or "0")
                satis = float(e_satis.get() or "0")
                if alis > 0 and satis > 0:
                    kar = satis - alis
                    kar_yuzde = (kar / alis) * 100
                    kar_label.configure(
                        text=f"Kar: {kar:.2f}₺ ({kar_yuzde:.1f}%)",
                        text_color="#059669" if kar > 0 else "#dc2626"
                    )
                else:
                    kar_label.configure(text="Fiyat bilgilerini girin", text_color="#6b7280")
            except:
                kar_label.configure(text="Geçersiz fiyat", text_color="#dc2626")
        
        e_alis.bind("<KeyRelease>", update_kar_info)
        e_satis.bind("<KeyRelease>", update_kar_info)
        update_kar_info()
        
        # Kaydet fonksiyonu
        def save():
            try:
                alis_str = (e_alis.get() or "").strip().replace(",", ".")
                satis_str = (e_satis.get() or "").strip().replace(",", ".")
                
                alis = float(alis_str) if alis_str else 0
                satis = float(satis_str) if satis_str else 0
                
                if alis <= 0:
                    messagebox.showwarning("Uyarı", "Alış fiyatı 0 veya negatif olamaz.")
                    return
                
                if satis <= 0:
                    messagebox.showwarning("Uyarı", "Satış fiyatı 0 veya negatif olamaz.")
                    return
                
                if alis > satis:
                    if not messagebox.askyesno("⚠️ Dikkat", f"Alış fiyatı ({alis:.2f}₺) satış fiyatından ({satis:.2f}₺) yüksek!\nBu durumda zarar edersiniz.\n\nDevam etmek istiyor musunuz?"):
                        return
                
                if db.varyant_fiyat_guncelle(varyant_id, alis, satis):
                    messagebox.showinfo("Başarılı", "Fiyatlar güncellendi.")
                    dialog.destroy()
                    self._load_products()
                else:
                    messagebox.showerror("Hata", "Güncelleme yapılamadı.")
            except ValueError:
                messagebox.showerror("Hata", "Geçerli bir fiyat girin.")
        
        # Butonlar
        btn_frame = ctk.CTkFrame(f, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(15, 0))
        
        ctk.CTkButton(
            btn_frame, 
            text="İptal", 
            width=150, 
            height=40,
            fg_color="#9ca3af",
            hover_color="#6b7280",
            command=dialog.destroy
        ).pack(side="left", expand=True, padx=5)
        
        ctk.CTkButton(
            btn_frame, 
            text="Kaydet", 
            width=150, 
            height=40,
            fg_color="#10b981",
            hover_color="#059669",
            command=save
        ).pack(side="right", expand=True, padx=5)

