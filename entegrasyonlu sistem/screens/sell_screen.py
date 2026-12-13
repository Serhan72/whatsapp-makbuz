# -*- coding: utf-8 -*-
"""
Ürün Sat Ekranı - POS (Point of Sale) Tarzı
Sağda ürünler resimleriyle grid şeklinde gösterilir.
"""

import customtkinter as ctk
from tkinter import messagebox
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import database as db
import utils

BG_DARK = "#F5F5F5"
BEDEN_SIRA = ("S", "M", "L", "XL", "XXL", "3XL", "4XL", "5XL", "6XL", "30", "32", "34", "36", "38", "40", "42")


class SellScreen(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.sepet = []  # Satış sepeti: [{"varyant_id", "urun_adi", "beden", "renk", "adet", "fiyat", "toplam"}]
        self._build_ui()

    def _build_ui(self):
        # Ana düzen: Sol taraf (Sepet + Ödeme), Sağ taraf (Ürün Grid)
        
        # SOL TARAF - Sepet ve Ödeme
        left_panel = ctk.CTkFrame(self, fg_color=BG_DARK, width=550)
        left_panel.pack(side="left", fill="both", expand=False, padx=10, pady=10)
        left_panel.pack_propagate(False)
        
        # 1. Başlık (Top)
        ctk.CTkLabel(
            left_panel, 
            text="SATIŞ SEPETİ", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="top", pady=(10, 5))
        
        # 2. Arama çubuğu (Top)
        search_frame = ctk.CTkFrame(left_panel, fg_color="transparent")
        search_frame.pack(side="top", fill="x", padx=10, pady=5)
        
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *args: self._filter_products())
        
        ctk.CTkEntry(
            search_frame,
            textvariable=self.search_var,
            placeholder_text="🔍 Ürün Ara...",
            height=35,
            font=ctk.CTkFont(size=13)
        ).pack(fill="x", padx=5)

        # 3. Ödeme Bilgileri (Bottom) - Önce bunu paketle ki altta kalsın
        payment_frame = ctk.CTkFrame(left_panel, fg_color="#f3f4f6")
        payment_frame.pack(side="bottom", fill="x", padx=10, pady=(0, 10))
        
        # ... Ödeme Frame İçeriği (Toplam, KDV, İndirim, Butonlar) ...
        # Toplam Tutar
        total_frame = ctk.CTkFrame(payment_frame, fg_color="transparent")
        total_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(total_frame, text="Toplam:", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")
        self.total_label = ctk.CTkLabel(
            total_frame, 
            text="0.00 ₺", 
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=("green", "#22c55e")
        )
        self.total_label.pack(side="right")
        
        # KDV ve İndirim
        details_frame = ctk.CTkFrame(payment_frame, fg_color="transparent")
        details_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        # KDV
        kdv_row = ctk.CTkFrame(details_frame, fg_color="transparent")
        kdv_row.pack(fill="x", pady=2)
        ctk.CTkLabel(kdv_row, text="KDV (%):", width=80, anchor="w").pack(side="left")
        self.kdv_entry = ctk.CTkEntry(kdv_row, width=80, height=30)
        self.kdv_entry.insert(0, "0")
        self.kdv_entry.pack(side="left", padx=5)
        self.kdv_entry.bind("<KeyRelease>", lambda e: self._update_totals())
        
        # İndirim
        indirim_row = ctk.CTkFrame(details_frame, fg_color="transparent")
        indirim_row.pack(fill="x", pady=2)
        
        self.indirim_tipi = ctk.StringVar(value="TL")
        
        self.indirim_label = ctk.CTkLabel(indirim_row, text="İndirim (₺):", width=80, anchor="w")
        self.indirim_label.pack(side="left")
        
        self.indirim_entry = ctk.CTkEntry(indirim_row, width=60, height=30)
        self.indirim_entry.insert(0, "0")
        self.indirim_entry.pack(side="left", padx=5)
        self.indirim_entry.bind("<KeyRelease>", lambda e: self._update_totals())
        
        def indirim_tipi_degisti():
            if self.indirim_tipi.get() == "TL":
                self.indirim_label.configure(text="İndirim (₺):")
            else:
                self.indirim_label.configure(text="İndirim (%):")
            self._update_totals()
        
        ctk.CTkRadioButton(indirim_row, text="₺", variable=self.indirim_tipi, value="TL", width=40, command=indirim_tipi_degisti).pack(side="left", padx=2)
        ctk.CTkRadioButton(indirim_row, text="%", variable=self.indirim_tipi, value="YUZDE", width=40, command=indirim_tipi_degisti).pack(side="left", padx=2)
        
        # Son Fiyat
        final_frame = ctk.CTkFrame(payment_frame, fg_color="#e5e7eb")
        final_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkLabel(final_frame, text="SON FİYAT:", font=ctk.CTkFont(size=18, weight="bold")).pack(side="left", padx=10)
        self.final_label = ctk.CTkLabel(
            final_frame, 
            text="0.00 ₺", 
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=("red", "#ef4444")
        )
        self.final_label.pack(side="right", padx=10)
        
        # Ödeme Yöntemi
        payment_method_frame = ctk.CTkFrame(payment_frame, fg_color="transparent")
        payment_method_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        ctk.CTkLabel(payment_method_frame, text="Ödeme:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=5)
        
        self.payment_var = ctk.StringVar(value="Nakit")
        
        payment_options = ctk.CTkFrame(payment_method_frame, fg_color="transparent")
        payment_options.pack(fill="x")
        
        ctk.CTkRadioButton(payment_options, text="Nakit", variable=self.payment_var, value="Nakit").pack(side="left", padx=10)
        ctk.CTkRadioButton(payment_options, text="Havale", variable=self.payment_var, value="Havale").pack(side="left", padx=10)
        ctk.CTkRadioButton(payment_options, text="Post", variable=self.payment_var, value="Post").pack(side="left", padx=10)
        ctk.CTkRadioButton(payment_options, text="Shopier", variable=self.payment_var, value="Shopier").pack(side="left", padx=10)
        
        # Butonlar
        button_frame = ctk.CTkFrame(payment_frame, fg_color="transparent")
        button_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        ctk.CTkButton(
            button_frame,
            text="❌ İPTAL",
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#ef4444",
            hover_color="#dc2626",
            command=self._clear_sepet
        ).pack(side="left", fill="x", expand=True, padx=5)
        
        ctk.CTkButton(
            button_frame,
            text="✓ SATIŞI TAMAMLA",
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#10b981",
            hover_color="#059669",
            command=self._complete_sale
        ).pack(side="left", fill="x", expand=True, padx=5)
        
        # 4. Sepet Listesi (Fill Remaining) - En son paketle ki kalan yeri doldursun
        # height=300 kısıtlamasını kaldırıp esnek yapıyoruz
        self.sepet_frame = ctk.CTkScrollableFrame(
            left_panel, 
            fg_color="#f9fafb"
        )
        self.sepet_frame.pack(side="top", fill="both", expand=True, padx=10, pady=10)
        
        # Sepet başlıkları
        header = ctk.CTkFrame(self.sepet_frame, fg_color="#e5e7eb", height=30)
        header.pack(fill="x", pady=(0, 5))
        
        ctk.CTkLabel(header, text="", width=50, font=ctk.CTkFont(size=11, weight="bold")).pack(side="left", padx=2)  # Resim
        ctk.CTkLabel(header, text="Ürün", width=100, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        ctk.CTkLabel(header, text="B/R", width=45, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        ctk.CTkLabel(header, text="Adet", width=35, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        ctk.CTkLabel(header, text="Fiyat", width=60, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        ctk.CTkLabel(header, text="Toplam", width=60, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        ctk.CTkLabel(header, text="İşlem", width=40, font=ctk.CTkFont(size=11, weight="bold"), text_color="#374151").pack(side="left", padx=2)
        
        self.sepet_items_frame = ctk.CTkFrame(self.sepet_frame, fg_color="transparent")
        self.sepet_items_frame.pack(fill="both", expand=True)
        
        # SAĞ TARAF - Ürün Grid
        right_panel = ctk.CTkFrame(self, fg_color=BG_DARK)
        right_panel.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        # Başlık
        ctk.CTkLabel(
            right_panel, 
            text="ÜRÜNLER", 
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(pady=(10, 5))
        
        # Kategori filtresi
        category_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        category_frame.pack(fill="x", padx=10, pady=5)
        
        self.kategori_var = ctk.StringVar(value="Hepsi")
        
        ctk.CTkSegmentedButton(
            category_frame,
            values=["Hepsi", "Üst Giyim", "Alt Giyim"],
            variable=self.kategori_var,
            command=lambda v: self._load_products()
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            category_frame, 
            text="Yenile", 
            width=80, 
            height=30,
            fg_color="#3b82f6", 
            hover_color="#2563eb",
            text_color="white",
            command=self._load_products
        ).pack(side="left")
        

        
        # Ürün Grid
        self.product_grid = ctk.CTkScrollableFrame(right_panel, fg_color="#f9fafb")
        self.product_grid.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Ürünleri yükle
        self._load_products()
    
    def _load_products(self):
        """Ürünleri grid şeklinde yükle (Renk bazlı ayrıştırılmış)"""
        for widget in self.product_grid.winfo_children():
            widget.destroy()
        
        try:
            gruplar = db.tum_urunler_grup_varyant()
        except Exception:
            gruplar = []
        
        # Kategori filtresi
        secili_kategori = self.kategori_var.get()
        
        # Grid ayarları
        cols = 3  # Her satırda 3 ürün
        row = 0
        col = 0
        
        for grup in gruplar:
            urun = grup["urun"]
            varyantlar = grup["varyantlar"]
            
            if not varyantlar:
                continue
            
            # Kategori kontrolü
            kat = (urun.get("kategori") or "").strip()
            if secili_kategori == "Alt Giyim" and kat != "Alt Giyim":
                continue
            elif secili_kategori == "Üst Giyim" and kat == "Alt Giyim":
                continue
            
            # Arama filtresi
            search_text = self.search_var.get().lower()
            if search_text and search_text not in urun["urun_adi"].lower():
                continue

            # --- RENK AYRIŞTIRMA ---
            # Mevcut varyantların renklerini bul
            mevcut_renkler = sorted(list(set(v.get("renk", "") for v in varyantlar)))

            for r_adi in mevcut_renkler:
                if not r_adi: continue

                # Bu renge ait varyantları süz
                renk_varyantlari = [v for v in varyantlar if v.get("renk") == r_adi]
                if not renk_varyantlari: continue

                # Kart oluştur
                self._create_product_card(urun, renk_varyantlari, row, col, r_adi)
                
                col += 1
                if col >= cols:
                    col = 0
                    row += 1
    
    def _create_product_card(self, urun, varyantlar, row, col, renk_adi):
        """Tek bir ürün kartı oluştur (Belirli bir renk için)"""
        card = ctk.CTkFrame(
            self.product_grid, 
            fg_color="white",
            corner_radius=10,
            border_width=1,
            border_color="#e5e7eb",
            width=180,
            height=250
        )
        card.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        card.grid_propagate(False)
        
        # Resim alanı
        img_frame = ctk.CTkFrame(card, fg_color=("gray90", "gray30"), height=140)
        img_frame.pack(fill="x", padx=5, pady=5)
        img_frame.pack_propagate(False)
        
        # İlk varyantın resmini göster (varsa)
        resim_yolu = None
        for v in varyantlar:
            if v.get("resim_yolu"):
                resim_yolu = v["resim_yolu"]
                break
        
        if resim_yolu:
            try:
                from PIL import Image
                img_path = utils.get_app_data_path() / resim_yolu
                if img_path.exists():
                    img = Image.open(img_path)
                    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(170, 130))
                    ctk.CTkLabel(img_frame, image=ctk_img, text="").pack(expand=True)
                else:
                    ctk.CTkLabel(img_frame, text="📷", font=ctk.CTkFont(size=50)).pack(expand=True)
            except Exception as e:
                print(f"Resim yükleme hatası: {e}")
                ctk.CTkLabel(img_frame, text="📷", font=ctk.CTkFont(size=50)).pack(expand=True)
        else:
            ctk.CTkLabel(img_frame, text="📷", font=ctk.CTkFont(size=50)).pack(expand=True)
        
        # Ürün adı + Renk
        display_name = f"{urun['urun_adi']} ({renk_adi})"
        
        name_label = ctk.CTkLabel(
            card, 
            text=display_name[:25] + "..." if len(display_name) > 25 else display_name,
            font=ctk.CTkFont(size=13, weight="bold"),
            wraplength=160
        )
        name_label.pack(pady=(5, 2))
        
        # Fiyat (ilk varyantın satış fiyatı)
        ilk_varyant = varyantlar[0]
        satis_fiyati = ilk_varyant.get("satis_fiyati", 0)
        
        price_label = ctk.CTkLabel(
            card,
            text=f"{satis_fiyati:.2f} ₺",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("green", "#22c55e")
        )
        price_label.pack(pady=2)
        
        # Stok bilgisi
        toplam_stok = sum(v.get("stok_adedi", 0) for v in varyantlar)
        stok_label = ctk.CTkLabel(
            card,
            text=f"Stok: {toplam_stok}",
            font=ctk.CTkFont(size=11),
            text_color="#6b7280"
        )
        stok_label.pack(pady=2)
        
        # Ekle butonu
        add_btn = ctk.CTkButton(
            card,
            text="EKLE",
            height=30,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#3b82f6",
            hover_color="#2563eb",
            command=lambda: self._open_variant_selection(urun, varyantlar, renk_adi)
        )
        add_btn.pack(pady=5, padx=10, fill="x")
    
    def _open_variant_selection(self, urun, varyantlar, selected_renk):
        """Çoklu beden seçimi için dialog aç (Renk önceden seçili)"""
        dialog = ctk.CTkToplevel(self)
        dialog.title(f"Satış: {urun['urun_adi']} ({selected_renk})")
        dialog.geometry("550x600")
        dialog.transient(self.winfo_toplevel())
        
        main_frame = ctk.CTkFrame(dialog, fg_color=BG_DARK)
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        # Başlık ve Fiyat Bilgisi
        header_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(
            header_frame,
            text=f"{urun['urun_adi']} - {selected_renk}",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w"
        ).pack(fill="x")
        
        # Varsayılan satış fiyatını bul (ilk varyanttan)
        def_fiyat = 0
        if varyantlar:
             def_fiyat = varyantlar[0].get("satis_fiyati", 0)

        # Fiyat Gösterimi (Düzenlenemez - Sadece Bilgi)
        price_frame = ctk.CTkFrame(main_frame, fg_color="#e5e7eb", corner_radius=10)
        price_frame.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(
            price_frame, 
            text=f"SATIŞ FİYATI: {def_fiyat:.2f} ₺", 
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#059669"
        ).pack(pady=10)
        
        ctk.CTkLabel(
            price_frame,
            text="(Fiyat değiştirilemez - Stok ekranından belirlenmiştir)",
            font=ctk.CTkFont(size=10),
            text_color="#6b7280"
        ).pack(pady=(0, 10))

        # Beden Listesi ve Adet Girişleri
        ctk.CTkLabel(
            main_frame,
            text="BEDEN VE ADET SEÇİMİ",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(pady=(10, 5), anchor="w")
        
        # Benzersiz bedenleri sırala
        bedenler = sorted(list(set(v["beden"] for v in varyantlar)), 
                         key=lambda x: BEDEN_SIRA.index(x) if x in BEDEN_SIRA else 999)
        
        if not bedenler:
            ctk.CTkLabel(main_frame, text="Stokta ürün yok!", text_color="red").pack(pady=20)
            return

        scroll_frame = ctk.CTkScrollableFrame(main_frame, fg_color=("gray90", "gray20"), height=300)
        scroll_frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Grid başlıkları
        headers_frame = ctk.CTkFrame(scroll_frame, fg_color="transparent")
        headers_frame.pack(fill="x", pady=(0, 5))
        ctk.CTkLabel(headers_frame, text="Beden (Stok)", font=ctk.CTkFont(weight="bold"), width=150, anchor="w").pack(side="left", padx=5)
        ctk.CTkLabel(headers_frame, text="Adet Giriniz", font=ctk.CTkFont(weight="bold"), width=100, anchor="w").pack(side="right", padx=5)

        # Her beden için satır oluştur
        self.size_entries = {}  # {beden: (entry_widget, stok_adedi, varyant_datasi)}
        
        first_entry = None

        for idx, beden in enumerate(bedenler):
            # Bu bedene ait varyantı bul
            varyant = next((v for v in varyantlar if v["beden"] == beden), None)
            if not varyant: continue
            
            stok = varyant.get("stok_adedi", 0)
            
            # Zebra striping: Çift satırlar açık gri, tek satırlar daha açık gri
            bg_color = ("gray85", "gray25") if idx % 2 == 0 else ("gray90", "gray30")
            row = ctk.CTkFrame(scroll_frame, fg_color=bg_color, height=40)
            row.pack(fill="x", pady=2)
            
            # Beden Label
            ctk.CTkLabel(
                row, 
                text=f"{beden} ({stok} Stok)", 
                font=ctk.CTkFont(size=14),
                anchor="w",
                width=150
            ).pack(side="left", padx=10)
            
            # Adet Entry
            ent = ctk.CTkEntry(row, width=80, height=30, justify="center")
            ent.pack(side="right", padx=10, pady=5)
            
            # 0'dan büyük stok varsa girişe izin ver, yoksa disable et
            if stok <= 0:
                ent.configure(state="disabled", placeholder_text="0")
            
            self.size_entries[beden] = (ent, stok, varyant)
            
            if stok > 0 and first_entry is None:
                first_entry = ent

        if first_entry:
            first_entry.focus_set()

        # SEPETE EKLE butonu
        def add_to_cart():
            try:
                # Satış fiyatını veritabanından al (artık kullanıcı giremiyor)
                satis_fiyat = def_fiyat
                
                if satis_fiyat <= 0:
                    messagebox.showwarning("Uyarı", "Ürünün satış fiyatı tanımlanmamış! Lütfen stok ekranından fiyat belirleyin.")
                    return

                items_added = 0
                
                # Tüm girdileri kontrol et
                for beden, (ent, stok, varyant) in self.size_entries.items():
                    val = ent.get().strip()
                    if not val: continue
                    
                    try:
                        adet = int(val)
                    except ValueError:
                        continue # Sayı değilse geç
                        
                    if adet <= 0:
                        continue
                        
                    if stok < adet:
                        messagebox.showwarning("Stok Yetersiz", f"{beden} bedeni için stok yetersiz! (Stok: {stok})")
                        return # İşlemi durdur
                    
                    # Sepete ekle
                    self.sepet.append({
                        "varyant_id": varyant["id"],
                        "urun_adi": urun["urun_adi"],
                        "beden": beden,
                        "renk": selected_renk,
                        "adet": adet,
                        "fiyat": satis_fiyat,
                        "toplam": adet * satis_fiyat,
                        "resim_yolu": varyant.get("resim_yolu", None)
                    })
                    items_added += 1
                
                if items_added > 0:
                    self._update_sepet_display()
                    self._update_totals()
                    dialog.destroy()
                    messagebox.showinfo("Başarılı", f"{items_added} farklı varyant sepete eklendi!")
                else:
                    messagebox.showwarning("Uyarı", "Lütfen en az bir ürün için adet giriniz.")
                
            except ValueError:
                messagebox.showerror("Hata", "Geçersiz giriş!")
        
        ctk.CTkButton(
            main_frame,
            text="SEPETE EKLE",
            height=45,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#10b981",
            command=add_to_cart
        ).pack(fill="x", pady=(15, 0))
    
    def _update_sepet_display(self):
        """Sepet görünümünü güncelle"""
        for widget in self.sepet_items_frame.winfo_children():
            widget.destroy()
        
        for i, item in enumerate(self.sepet):
            # Zebra striping: Çift satırlar beyaz, tek satırlar açık gri
            bg_color = "white" if i % 2 == 0 else "#f3f4f6"
            item_row = ctk.CTkFrame(self.sepet_items_frame, fg_color=bg_color, border_width=1, border_color="#e5e7eb", height=55)
            item_row.pack(fill="x", pady=2)
            item_row.pack_propagate(False)
            
            # Ürün resmi (küçük thumbnail)
            img_container = ctk.CTkFrame(item_row, fg_color=("gray90", "gray30"), width=45, height=45)
            img_container.pack(side="left", padx=5, pady=5)
            img_container.pack_propagate(False)
            
            resim_yolu = item.get("resim_yolu")
            if resim_yolu:
                try:
                    from PIL import Image
                    img_path = utils.get_app_data_path() / resim_yolu
                    if img_path.exists():
                        img = Image.open(img_path)
                        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(40, 40))
                        ctk.CTkLabel(img_container, image=ctk_img, text="").pack(expand=True)
                    else:
                        ctk.CTkLabel(img_container, text="📷", font=ctk.CTkFont(size=16)).pack(expand=True)
                except Exception:
                    ctk.CTkLabel(img_container, text="📷", font=ctk.CTkFont(size=16)).pack(expand=True)
            else:
                ctk.CTkLabel(img_container, text="📷", font=ctk.CTkFont(size=16)).pack(expand=True)
            
            # Ürün adı
            ctk.CTkLabel(
                item_row, 
                text=item["urun_adi"][:12] + "..." if len(item["urun_adi"]) > 12 else item["urun_adi"],
                width=100,
                anchor="w",
                font=ctk.CTkFont(size=10)
            ).pack(side="left", padx=2)
            
            # Beden/Renk
            ctk.CTkLabel(
                item_row,
                text=f"{item['beden']}/{item['renk'][:3]}",
                width=45,
                font=ctk.CTkFont(size=10)
            ).pack(side="left", padx=2)
            
            # Adet
            ctk.CTkLabel(
                item_row,
                text=str(item["adet"]),
                width=35,
                font=ctk.CTkFont(size=11)
            ).pack(side="left", padx=2)
            
            # Fiyat (düzenlenebilir)
            fiyat_frame = ctk.CTkFrame(item_row, fg_color="transparent", width=60)
            fiyat_frame.pack(side="left", padx=2)
            fiyat_frame.pack_propagate(False)
            
            ctk.CTkLabel(
                fiyat_frame,
                text=f"{item['fiyat']:.1f}₺",
                font=ctk.CTkFont(size=10),
                width=60
            ).pack()
            
            # Toplam
            ctk.CTkLabel(
                item_row,
                text=f"{item['toplam']:.1f}₺",
                width=60,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=("green", "#22c55e")
            ).pack(side="left", padx=2)
            
            # Butonlar konteyner (fiyat düzenle ve sil butonları)
            btn_container = ctk.CTkFrame(item_row, fg_color="transparent", width=75)
            btn_container.pack(side="left", padx=2)
            btn_container.pack_propagate(False)
            
            # Fiyat düzenle butonu
            ctk.CTkButton(
                btn_container,
                text="💰",
                width=30,
                height=25,
                fg_color="#8b5cf6",
                hover_color="#7c3aed",
                command=lambda idx=i: self._edit_price(idx)
            ).pack(side="left", padx=1)
            
            # Sil butonu
            ctk.CTkButton(
                btn_container,
                text="🗑",
                width=30,
                height=25,
                fg_color="#ef4444",
                hover_color="#dc2626",
                command=lambda idx=i: self._remove_from_cart(idx)
            ).pack(side="left", padx=1)
    
    def _edit_price(self, index):
        """Sepetteki ürünün fiyatını düzenle"""
        if not (0 <= index < len(self.sepet)):
            return
        
        item = self.sepet[index]
        
        # Fiyat düzenleme diyaloğu
        dialog = ctk.CTkToplevel(self)
        dialog.title("Fiyat Düzenle")
        dialog.geometry("350x250")
        dialog.transient(self.winfo_toplevel())
        
        main_frame = ctk.CTkFrame(dialog, fg_color="#F5F5F5")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Ürün bilgisi
        ctk.CTkLabel(
            main_frame,
            text=f"{item['urun_adi']} ({item['beden']}/{item['renk']})",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(pady=(0, 15))
        
        # Mevcut fiyat
        ctk.CTkLabel(
            main_frame,
            text=f"Mevcut Fiyat: {item['fiyat']:.2f}₺",
            font=ctk.CTkFont(size=12),
            text_color="#6b7280"
        ).pack(pady=(0, 10))
        
        # Yeni fiyat girişi
        price_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        price_frame.pack(fill="x", pady=10)
        
        ctk.CTkLabel(
            price_frame,
            text="Yeni Fiyat (₺):",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", pady=(0, 5))
        
        price_entry = ctk.CTkEntry(
            price_frame,
            width=250,
            height=40,
            font=ctk.CTkFont(size=16),
            placeholder_text="Örn: 100.00"
        )
        price_entry.pack(fill="x")
        price_entry.insert(0, str(item['fiyat']))
        price_entry.select_range(0, 'end')
        price_entry.focus()
        
        def save_price():
            try:
                yeni_fiyat_str = price_entry.get().strip().replace(",", ".")
                yeni_fiyat = float(yeni_fiyat_str)
                
                if yeni_fiyat <= 0:
                    messagebox.showwarning("Uyarı", "Fiyat 0'dan büyük olmalıdır.")
                    return
                
                # Sepetteki ürünün fiyatını güncelle
                self.sepet[index]['fiyat'] = yeni_fiyat
                self.sepet[index]['toplam'] = yeni_fiyat * item['adet']
                
                self._update_sepet_display()
                self._update_totals()
                dialog.destroy()
                
            except ValueError:
                messagebox.showerror("Hata", "Geçerli bir fiyat girin.")
        
        # Butonlar
        btn_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_frame.pack(fill="x", pady=(15, 0))
        
        ctk.CTkButton(
            btn_frame,
            text="İptal",
            width=100,
            height=35,
            fg_color="#9ca3af",
            hover_color="#6b7280",
            command=dialog.destroy
        ).pack(side="left", expand=True, padx=5)
        
        ctk.CTkButton(
            btn_frame,
            text="Kaydet",
            width=100,
            height=35,
            fg_color="#10b981",
            hover_color="#059669",
            command=save_price
        ).pack(side="right", expand=True, padx=5)
        
        # Enter tuşu ile kaydet
        price_entry.bind("<Return>", lambda e: save_price())
    
    
    def _remove_from_cart(self, index):
        """Sepetten ürün çıkar"""
        if 0 <= index < len(self.sepet):
            self.sepet.pop(index)
            self._update_sepet_display()
            self._update_totals()
    
    def _update_totals(self):
        """Toplam ve son fiyatı güncelle"""
        # Ara toplam
        ara_toplam = sum(item["toplam"] for item in self.sepet)
        
        # KDV hesapla
        try:
            kdv_oran = float(self.kdv_entry.get() or "0")
            kdv_tutari = ara_toplam * (kdv_oran / 100)
        except:
            kdv_tutari = 0
        
        # İndirim (TL veya % olabilir)
        try:
            indirim_deger = float(self.indirim_entry.get() or "0")
            
            if self.indirim_tipi.get() == "YUZDE":
                # Yüzde indirim - ara toplam üzerinden hesapla
                indirim_tutari = ara_toplam * (indirim_deger / 100)
            else:
                # TL indirim - direkt kullan
                indirim_tutari = indirim_deger
        except:
            indirim_tutari = 0
        
        # Son fiyat
        son_fiyat = ara_toplam + kdv_tutari - indirim_tutari
        
        self.total_label.configure(text=f"{ara_toplam:.2f} ₺")
        self.final_label.configure(text=f"{son_fiyat:.2f} ₺")
    
    def _clear_sepet(self):
        """Sepeti temizle"""
        if not self.sepet:
            return
        
        if messagebox.askyesno("Onay", "Sepeti temizlemek istediğinize emin misiniz?"):
            self.sepet = []
            self._update_sepet_display()
            self._update_totals()
    
    def _complete_sale(self):
        """Satışı tamamla"""
        if not self.sepet:
            messagebox.showwarning("Uyarı", "Sepet boş!")
            return
        
        try:
            # KDV, indirim ve ödeme yöntemi
            kdv_oran = float(self.kdv_entry.get() or "0")
            indirim_deger = float(self.indirim_entry.get() or "0")
            odeme_yontemi = self.payment_var.get()
            
            ara_toplam = sum(item["toplam"] for item in self.sepet)
            kdv_tutari = ara_toplam * (kdv_oran / 100)
            
            # İndirim hesaplama (TL veya %)
            if self.indirim_tipi.get() == "YUZDE":
                indirim_tutari = ara_toplam * (indirim_deger / 100)
            else:
                indirim_tutari = indirim_deger
            
            son_fiyat = ara_toplam + kdv_tutari - indirim_tutari
            
            # Her ürünü sat
            for item in self.sepet:
                # Bu ürünün toplam tutar içindeki payını hesapla (Ağırlıklı dağıtım)
                if ara_toplam > 0:
                    oran = item["toplam"] / ara_toplam
                else:
                    oran = 0
                
                # Son fiyatın bu ürüne düşen kısmı (İndirim ve KDV dahil)
                item_son_fiyat = son_fiyat * oran
                
                db.satis_ekle(
                    varyant_id=item["varyant_id"],
                    miktar=item["adet"],
                    birim_fiyat=item["fiyat"],
                    toplam_tutar=item_son_fiyat,
                    odeme_yontemi=odeme_yontemi
                )
            
            messagebox.showinfo(
                "Başarılı", 
                f"Satış tamamlandı!\n\n"
                f"Toplam: {ara_toplam:.2f} ₺\n"
                f"KDV: {kdv_tutari:.2f} ₺\n"
                f"İndirim: {indirim_tutari:.2f} ₺\n"
                f"Son Fiyat: {son_fiyat:.2f} ₺\n"
                f"Ödeme: {odeme_yontemi}"
            )
            
            # Sepeti temizle
            self.sepet = []
            self._update_sepet_display()
            self._update_totals()
            
            # Ürünleri yeniden yükle (stok güncellemeleri için)
            self._load_products()
            
        except Exception as e:
            messagebox.showerror("Hata", f"Satış sırasında hata oluştu: {str(e)}")
    
    def _filter_products(self):
        """Ürünleri filtrele"""
        self._load_products()
    


