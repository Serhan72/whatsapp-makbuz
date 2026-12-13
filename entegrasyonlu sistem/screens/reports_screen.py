# -*- coding: utf-8 -*-
"""
Kar/Zarar ve Raporlama Ekranı - Sadeleştirilmiş
Satış Raporu ve Ürün Bazlı Analiz (Satış + Alış Detayları)
"""

import customtkinter as ctk
from tkinter import messagebox
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Matplotlib Safety
HAS_MATPLOTLIB = False
try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    HAS_MATPLOTLIB = True
except ImportError:
    pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import database as db

BG_DARK = "#F5F5F5"

class ReportsScreen(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        
        self.period_var = ctk.StringVar(value="gunluk")
        self.payment_method_var = ctk.StringVar(value="Toplam")
        self.selected_product_name = None
        self.chart_visible = True  # Grafik görünürlük durumu
        
        # Grafik renkleri
        self.color_sales = "#4ade80"   # Yeşil
        self.color_expense = "#f87171" # Kırmızı
        
        self._build_ui()
        
    def _build_ui(self):
        # --- Üst Bar ---
        top_bar = ctk.CTkFrame(self, fg_color=BG_DARK)
        top_bar.pack(fill="x", padx=20, pady=20)
        
        ctk.CTkLabel(top_bar, text="Finansal Raporlar", font=ctk.CTkFont(size=24, weight="bold")).pack(side="left")
        
        # Controls
        ctrl_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        ctrl_frame.pack(side="right")
        
        ctk.CTkLabel(ctrl_frame, text="Dönem:", font=ctk.CTkFont(size=14)).pack(side="left", padx=(0, 10))
        for text, val in [("Günlük", "gunluk"), ("Haftalık", "haftalik"), ("Aylık", "aylik")]:
            ctk.CTkRadioButton(ctrl_frame, text=text, variable=self.period_var, value=val, command=self._refresh_active_tab, width=70, fg_color="#3B82F6", hover_color="#2563eb").pack(side="left", padx=5)
        
        # Payment Method Filter
        ctk.CTkLabel(ctrl_frame, text="Ödeme:", font=ctk.CTkFont(size=14)).pack(side="left", padx=(20, 10))
        for text, val in [("Toplam", "Toplam"), ("Nakit", "Nakit"), ("Havale", "Havale"), ("Post", "Post"), ("Shopier", "Shopier")]:
            ctk.CTkRadioButton(ctrl_frame, text=text, variable=self.payment_method_var, value=val, command=self._refresh_active_tab, width=70, fg_color="#3B82F6", hover_color="#2563eb").pack(side="left", padx=5)
            
        ctk.CTkButton(ctrl_frame, text="Yenile", width=80, command=self._refresh_active_tab, fg_color="#3b82f6", hover_color="#2563eb", text_color="white").pack(side="left", padx=(15, 0))
        ctk.CTkButton(ctrl_frame, text="📊 Giderler ve Masraflar", width=170, command=self._open_giderler_modal, fg_color="#ef4444", hover_color="#dc2626", text_color="white").pack(side="left", padx=10)

        # Sorting state
        self.sort_col = "kar"  # Default sort by profit
        self.sort_reverse = True


        # --- Tabs: Sadece Satış Raporu ve Ürün Analizi ---
        self.tabview = ctk.CTkTabview(self, fg_color=BG_DARK, segmented_button_selected_color="#3B82F6", segmented_button_selected_hover_color="#2563eb")
        self.tabview.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        self.tab_satis = self.tabview.add("Satış Raporu")
        
        self._build_satis_tab()
        
        self._refresh_active_tab() # Initial load



    def _refresh_active_tab(self):
        # Sadece satış raporunu yenile
        self._refresh_satis()

    def _get_dates(self):
        p = self.period_var.get()
        today = datetime.now()
        today_str = today.strftime("%Y-%m-%d")
        if p == "gunluk":
            return today_str, today_str
        elif p == "haftalik":
            return (today - timedelta(days=6)).strftime("%Y-%m-%d"), today_str
        else:
            return (today - timedelta(days=29)).strftime("%Y-%m-%d"), today_str

    # ==========================
    # TAB 1: SATIŞLAR (Gelir)
    # ==========================
    def _build_satis_tab(self):
        # 1. Özet Kartlar
        self.satis_summary_frame = ctk.CTkFrame(self.tab_satis, fg_color="transparent")
        self.satis_summary_frame.pack(fill="x", pady=10)
        
        # 3 kart yan yana (Maliyet kaldırıldı)
        self.lbl_total_satis = self._create_card(self.satis_summary_frame, "CİRO (Satış Geliri)", self.color_sales)
        self.lbl_total_masraf = self._create_card(self.satis_summary_frame, "Manuel Giderler (Kargo,vb)", self.color_expense)
        self.lbl_total_kar = self._create_card(self.satis_summary_frame, "Satılan Ürün Karı", "#3B82F6")

        # 2. Grafik
        self.chart_satis = ctk.CTkFrame(self.tab_satis, fg_color="#f9fafb", corner_radius=12, height=200)
        self.chart_satis.pack(fill="x", pady=10)

        # 3. Liste Başlığı ve Grafik Göster/Gizle Butonu
        self.list_header_frame = ctk.CTkFrame(self.tab_satis, fg_color="transparent")
        self.list_header_frame.pack(fill="x", pady=(10, 5))
        
        ctk.CTkLabel(self.list_header_frame, text="Satılan Ürünler Detayı", font=ctk.CTkFont(weight="bold")).pack(side="left", anchor="w")
        
        self.chart_toggle_btn = ctk.CTkButton(
            self.list_header_frame,
            text="📊 Grafiği Gizle",
            width=120,
            height=28,
            font=ctk.CTkFont(size=12),
            fg_color="#6b7280",
            hover_color="#4b5563",
            command=self._toggle_chart
        )
        self.chart_toggle_btn.pack(side="right", padx=5)
        
        # 4. Liste
        self.list_satis = ctk.CTkScrollableFrame(self.tab_satis, fg_color="#f9fafb")
        self.list_satis.pack(fill="both", expand=True)

    def _refresh_satis(self):
        start, end = self._get_dates()
        payment_method = self.payment_method_var.get()
        
        # Veri: Satış Detayı
        sales_data = db.kar_detay_periyot(start, end, payment_method)
        
        # Veri: Özet (YENİ FORMATTA)
        ozet_data = db.gunluk_ozet_periyot(start, end, payment_method)
        
        # YENİ KARTLAR
        ciro = ozet_data.get('brut', 0)  # Toplam satış geliri
        satilan_maliyet = ozet_data.get('satilan_urun_maliyeti', 0)  # Sadece satılanların maliyeti
        manuel_gider = ozet_data.get('genel_gider', 0)  # Sadece kargo, elektrik, vb.
        net_kar = ozet_data.get('net', 0)  # Net kar
        
        self.lbl_total_satis.configure(text=f"{ciro:,.2f} ₺")
        self.lbl_total_masraf.configure(text=f"{manuel_gider:,.2f} ₺")
        self.lbl_total_kar.configure(text=f"{net_kar:,.2f} ₺")
        
        # Veri sıralama
        if self.sort_col:
            reverse = self.sort_reverse
            # Key mapping
            key_map = {
                "adet": "satilan_adet",
                "ciro": "ciro",
                "kar": "kar",
                "tarih": "son_satis_tarihi"
            }
            k = key_map.get(self.sort_col, "kar")
            
            def get_sort_val(x):
                val = x.get(k)
                if val is None: return 0 if k != "son_satis_tarihi" else ""
                return val
                
            sales_data.sort(key=get_sort_val, reverse=reverse)

        # Liste
        for w in self.list_satis.winfo_children(): w.destroy()
        
        # Header - Sortable Buttons
        hdr = ctk.CTkFrame(self.list_satis, fg_color="transparent")
        hdr.pack(fill="x")
        
        # Col definitions: (Label, Width, SortKey)
        cols = [
            ("Ürün", 200, None), 
            ("Beden/Renk", 150, None), 
            ("Adet", 80, "adet"), 
            ("Tutar", 100, "ciro"), 
            ("Kar", 100, "kar"),
            ("Son İşlem", 90, "tarih")
        ]
        
        def make_sort_cmd(col_key):
             return lambda: self._toggle_sort(col_key)

        for txt, w, sort_key in cols:
            if sort_key:
                # Add arrow if active
                arrow = ""
                if self.sort_col == sort_key:
                    arrow = " ▼" if self.sort_reverse else " ▲"
                
                btn = ctk.CTkButton(
                    hdr, 
                    text=f"{txt}{arrow}", 
                    width=w, 
                    font=ctk.CTkFont(weight="bold"), 
                    fg_color="transparent", 
                    text_color="black",
                    hover_color="#e5e7eb",
                    anchor="w" if w>100 else "e",
                    command=make_sort_cmd(sort_key)
                )
                btn.pack(side="left", padx=5)
            else:
                ctk.CTkLabel(hdr, text=txt, width=w, font=ctk.CTkFont(weight="bold"), anchor="w" if w>100 else "e").pack(side="left", padx=5)
            
        for i, s in enumerate(sales_data):
            c = ("white", "#f9fafb") if i%2==0 else ("white", "#f3f4f6")
            row = ctk.CTkFrame(self.list_satis, fg_color=c)
            row.pack(fill="x", pady=1)
            
            ctk.CTkLabel(row, text=s['urun_adi'], width=200, anchor="w").pack(side="left", padx=5)
            ctk.CTkLabel(row, text=f"{s.get('beden','')} / {s.get('renk','')}", width=150, anchor="w").pack(side="left", padx=5)
            ctk.CTkLabel(row, text=str(s['satilan_adet']), width=80, anchor="e", text_color="#374151").pack(side="left", padx=5)
            ctk.CTkLabel(row, text=f"{s['ciro']:,.2f}", width=100, anchor="e", text_color=self.color_sales).pack(side="left", padx=5)
            ctk.CTkLabel(row, text=f"{s['kar']:,.2f}", width=100, anchor="e", text_color="#374151").pack(side="left", padx=5)
            
            # Format date
            date_str = s.get('son_satis_tarihi')
            if date_str:
                try:
                    display_date = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S").strftime("%d.%m %H:%M")
                except:
                    display_date = date_str[:16]
            else:
                display_date = "-"
            ctk.CTkLabel(row, text=display_date, width=90, anchor="e", text_color="gray").pack(side="left", padx=5)

        # Grafik - Dinamik başlık
        period_labels = {"gunluk": "Günlük", "haftalik": "Haftalık", "aylik": "Aylık"}
        period_text = period_labels.get(self.period_var.get(), "Günlük")
        chart_title = f"{period_text} Satış Ciro"
        self._draw_line_chart(self.chart_satis, chart_title, db.gunluk_ozet(30), "brut", self.color_sales)

    def _toggle_sort(self, col_key):
        if self.sort_col == col_key:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col_key
            self.sort_reverse = True
        self._refresh_satis()

    # ==========================
    # TAB 2: ÜRÜN ANALİZİ
    # ==========================




    def _toggle_chart(self):
        """Grafik görünürlüğünü değiştir"""
        if self.chart_visible:
            # Grafiği gizle
            self.chart_satis.pack_forget()
            self.chart_toggle_btn.configure(text="📊 Grafiği Göster")
            self.chart_visible = False
        else:
            # Grafiği göster - liste başlığından önce yerleştir
            self.chart_satis.pack(fill="x", pady=10, before=self.list_header_frame)
            self.chart_toggle_btn.configure(text="📊 Grafiği Gizle")
            self.chart_visible = True

    # ==========================
    # HELPERS
    # ==========================
    def _create_card(self, parent, title, color):
        f = ctk.CTkFrame(parent, fg_color="white", corner_radius=10, border_width=1, border_color="#e5e7eb")
        f.pack(side="left", fill="x", expand=True, padx=10)
        ctk.CTkLabel(f, text=title, text_color="gray").pack(anchor="w", padx=15, pady=(15,0))
        lbl = ctk.CTkLabel(f, text="0 ₺", font=ctk.CTkFont(size=22, weight="bold"), text_color=color)
        lbl.pack(anchor="w", padx=15, pady=(5, 15))
        return lbl

    def _draw_line_chart(self, parent, title, data_list, value_key, line_color):
        for w in parent.winfo_children(): w.destroy()
        
        if not HAS_MATPLOTLIB:
            ctk.CTkLabel(parent, text="Grafik kütüphanesi (matplotlib) yüklü değil.").pack(expand=True)
            return

        if not data_list:
            ctk.CTkLabel(parent, text="Grafik verisi yok.").pack(expand=True)
            return
            
        try:
            sorted_data = sorted(data_list, key=lambda x: x['gun'])
        except:
            sorted_data = data_list
            
        dates = [d['gun'] for d in sorted_data]
        values = [d.get(value_key, 0) for d in sorted_data]
        
        x_labels = []
        for d in dates:
            try: x_labels.append(datetime.strptime(d, "%Y-%m-%d").strftime("%d %b"))
            except: x_labels.append(d)

        fig = Figure(figsize=(8, 2.5), dpi=100, facecolor=BG_DARK)
        ax = fig.add_subplot(111)
        ax.set_facecolor(BG_DARK)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_color("#9ca3af")
        ax.spines['left'].set_color("#9ca3af")
        ax.tick_params(colors="#374151", labelsize=8)
        
        # Line Chart (Dotted/Marker Style)
        ax.plot(x_labels, values, marker='o', linestyle='-', color=line_color, linewidth=2, markersize=5)
        
        # Grid
        ax.grid(color='gray', linestyle='--', linewidth=0.5, alpha=0.3)
        
        # Value Labels
        if len(values) < 25:
            for i, val in enumerate(values):
                ax.annotate(f"{int(val)}", (i, val), textcoords="offset points", xytext=(0,8), ha='center', color='#111827', fontsize=7, weight='bold')

        ax.set_title(title, color="#111827", fontsize=10)
        
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=5, pady=5)

    def _open_giderler_modal(self):
        """Giderler ve Masraflar modal popup'ını aç"""
        # Modal pencere oluştur
        modal = ctk.CTkToplevel(self)
        modal.title("Giderler ve Masraflar")
        modal.geometry("900x700")
        modal.transient(self.winfo_toplevel())
        modal.grab_set()  # Modal yapar
        
        # Ana frame
        main_frame = ctk.CTkFrame(modal, fg_color=BG_DARK)
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        # Başlık ve Kapat butonu
        header_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 15))
        
        ctk.CTkLabel(
            header_frame,
            text="GİDERLER (Ek Masraflar)",
            font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        
        ctk.CTkButton(
            header_frame,
            text="✕",
            width=35,
            height=35,
            font=ctk.CTkFont(size=18, weight="bold"),
            fg_color="#ef4444",
            hover_color="#dc2626",
            command=modal.destroy
        ).pack(side="right")
        
        # GİDER İÇERİĞİ
        gider_content = ctk.CTkFrame(main_frame, fg_color="#f9fafb")
        gider_content.pack(fill="both", expand=True)
        
        # Üst kısımda "Ek Gider Ekle" formu
        gider_top = ctk.CTkFrame(gider_content, fg_color="white", corner_radius=10)
        gider_top.pack(fill="x", padx=10, pady=10)
        
        # Form başlığı
        ctk.CTkLabel(
            gider_top,
            text="YENİ GİDER EKLE",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(pady=(15, 10))
        
        # Form alanları - Grid layout
        form_grid = ctk.CTkFrame(gider_top, fg_color="transparent")
        form_grid.pack(fill="x", padx=20, pady=(0, 15))
        
        # Tarih
        ctk.CTkLabel(form_grid, text="Tarih:", font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        tarih_entry = ctk.CTkEntry(form_grid, height=40, width=150)
        tarih_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        tarih_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        
        # Açıklama
        ctk.CTkLabel(form_grid, text="Açıklama:", font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=2, sticky="w", padx=5, pady=5)
        aciklama_entry = ctk.CTkEntry(form_grid, height=40, width=250, placeholder_text="Örn: Kira, Elektrik, vs.")
        aciklama_entry.grid(row=0, column=3, sticky="ew", padx=5, pady=5)
        
        # Tutar - BÜYÜTÜLDÜ
        ctk.CTkLabel(form_grid, text="Tutar (₺):", font=ctk.CTkFont(size=13, weight="bold")).grid(row=1, column=0, sticky="w", padx=5, pady=5)
        tutar_entry = ctk.CTkEntry(form_grid, height=45, width=200, font=ctk.CTkFont(size=16), placeholder_text="0.00")
        tutar_entry.grid(row=1, column=1, sticky="w", padx=5, pady=5)
        
        form_grid.grid_columnconfigure(3, weight=1)
        
        
        def load_gider():
            """Manuel giderleri ve stok alışlarını yükle (STok alışları sadece BİLGİ amaçlı, MASRAF DEĞİL)"""
            for widget in gider_table.winfo_children():
                widget.destroy()
            
            try:
                # Veritabanından giderleri ve stok alışlarını çek
                conn = db.get_connection()
                cur = conn.cursor()
                
                # Genel giderler
                cur.execute("""
                    SELECT tarih, aciklama, tutar, 'Gider' as tip
                    FROM Giderler
                """)
                giderler = cur.fetchall()
                
                # Stok alışları ARTIK YOK - Sadece manuel giderler
                conn.close()
                
                # Sadece manuel giderleri kullan
                tum_giderler = list(giderler)
                tum_giderler.sort(key=lambda x: x[0], reverse=True)  # Tarihe göre azalan sırada
                
                # Sadece son 500 kaydı göster
                tum_giderler = tum_giderler[:500]
                
                if not tum_giderler:
                    ctk.CTkLabel(
                        gider_table,
                        text="Henüz gider kaydı yok",
                        font=ctk.CTkFont(size=14),
                        text_color="#6b7280"
                    ).pack(pady=50)
                    return
                
                toplam_gider = 0
                
                for idx, (tarih, aciklama, tutar, tip) in enumerate(tum_giderler):
                    toplam_gider += tutar
                    
                    # Satır rengi
                    bg_color = "white" if idx % 2 == 0 else "#f3f4f6"
                    row = ctk.CTkFrame(gider_table, fg_color=bg_color, height=35)
                    row.pack(fill="x", pady=1)
                    row.pack_propagate(False)
                    
                    # Tarihi formatla (sadece tarih kısmı)
                    tarih_str = tarih.split()[0] if " " in tarih else tarih
                    
                    ctk.CTkLabel(row, text=tarih_str, width=120, font=ctk.CTkFont(size=12)).pack(side="left", padx=10)
                    ctk.CTkLabel(row, text=aciklama or "-", width=450, anchor="w", font=ctk.CTkFont(size=12)).pack(side="left", padx=10)
                    
                    ctk.CTkLabel(
                        row,
                        text=f"{tutar:.2f} ₺",
                        width=150,
                        anchor="e",
                        font=ctk.CTkFont(size=12, weight="bold"),
                        text_color="#ef4444"
                    ).pack(side="right", padx=10)
                
                # Toplam SADECE MANUEL GİDERLER (Stok alışı dahil değil, bilgi amaçlı gösteriliyor)
                toplam_manuel_gider = sum(tutar for tarih, aciklama, tutar, tip in tum_giderler if tip == 'Gider')
                
                # Bilgi notu kaldırıldı
                
                total_row = ctk.CTkFrame(gider_table, fg_color="#ef4444", height=45)
                total_row.pack(fill="x", pady=(5, 0))
                total_row.pack_propagate(False)
                
                ctk.CTkLabel(
                    total_row,
                    text="TOPLAM MANUEL GİDER:",
                    font=ctk.CTkFont(size=16, weight="bold"),
                    text_color="white"
                ).pack(side="left", padx=20)
                
                ctk.CTkLabel(
                    total_row,
                    text=f"{toplam_manuel_gider:.2f} ₺",
                    font=ctk.CTkFont(size=18, weight="bold"),
                    text_color="white"
                ).pack(side="right", padx=20)
                
            except Exception as e:
                ctk.CTkLabel(
                    gider_table,
                    text=f"Hata: {str(e)}",
                    font=ctk.CTkFont(size=14),
                    text_color="#ef4444"
                ).pack(pady=50)
        
        def save_gider():
            try:
                tarih = tarih_entry.get().strip()
                aciklama = aciklama_entry.get().strip()
                tutar_str = tutar_entry.get().strip().replace(",", ".")
                
                if not tarih or not aciklama or not tutar_str:
                    messagebox.showwarning("Eksik Bilgi", "Lütfen tüm alanları doldurun!")
                    return
                
                tutar = float(tutar_str)
                if tutar <= 0:
                    messagebox.showwarning("Geçersiz Tutar", "Tutar 0'dan büyük olmalıdır!")
                    return
                
                # Veritabanına kaydet
                db.gider_ekle(tarih, tutar, aciklama)
                
                messagebox.showinfo("Başarılı", "Gider başarıyla eklendi!")
                
                # Formu temizle
                aciklama_entry.delete(0, "end")
                tutar_entry.delete(0, "end")
                tarih_entry.delete(0, "end")
                tarih_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
                
                # Tabloyu ve ana ekranı yenile
                load_gider()
                self._refresh_active_tab()
                
            except ValueError:
                messagebox.showerror("Hata", "Geçersiz tutar değeri!")
            except Exception as e:
                messagebox.showerror("Hata", f"Gider eklenirken hata: {str(e)}")
        
        # EKLE butonu - BÜYÜK
        ctk.CTkButton(
            gider_top,
            text="✓ EKLE",
            width=180,
            height=45,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#10b981",
            hover_color="#059669",
            command=save_gider
        ).pack(pady=(0, 15))
        
        # Gider tablosu
        gider_scroll = ctk.CTkScrollableFrame(gider_content, fg_color="white")
        gider_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # Gider tablosu başlıkları
        gider_header = ctk.CTkFrame(gider_scroll, fg_color="#e5e7eb", height=40)
        gider_header.pack(fill="x", pady=(0, 5))
        gider_header.pack_propagate(False)
        
        ctk.CTkLabel(gider_header, text="Tarih", width=120, font=ctk.CTkFont(size=13, weight="bold"), text_color="#374151").pack(side="left", padx=10)
        ctk.CTkLabel(gider_header, text="Açıklama", width=450, font=ctk.CTkFont(size=13, weight="bold"), text_color="#374151", anchor="w").pack(side="left", padx=10)
        ctk.CTkLabel(gider_header, text="Tutar", width=150, font=ctk.CTkFont(size=13, weight="bold"), text_color="#374151", anchor="e").pack(side="right", padx=10)
        
        gider_table = ctk.CTkFrame(gider_scroll, fg_color="transparent")
        gider_table.pack(fill="both", expand=True)
        
        # Giderleri yükle
        load_gider()

